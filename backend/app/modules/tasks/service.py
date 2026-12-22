"""Vazifalar biznes logikasi: kim nimani ko'radi va o'zgartiradi, bildirishnomalar."""

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from sqlalchemy import ColumnElement, func, or_, select, true
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.core.database import utcnow
from app.core.exceptions import BadRequest, Forbidden, NotFound
from app.core.permissions import Perm
from app.modules.notifications import service as notifications
from app.modules.notifications.models import Notification
from app.modules.organization.models import Department
from app.modules.organization.tree import department_subtree
from app.modules.tasks.models import (
    ChecklistItem,
    Project,
    Recurrence,
    Task,
    TaskComment,
    TaskPriority,
    TaskStatus,
    project_members,
    task_watchers,
)
from app.modules.tasks.schemas import (
    ChecklistRead,
    CommentRead,
    TaskCreate,
    TaskDetail,
    TaskMove,
    TaskRead,
    TaskUpdate,
)
from app.modules.users.models import User

LOAD = (
    joinedload(Task.creator),
    joinedload(Task.assignee),
    joinedload(Task.department),
    joinedload(Task.project),
    selectinload(Task.watchers),
)
MAX_CHECKLIST = 100
MAX_BOARD_ITEMS = 500

Scope = Literal["all", "assigned", "created", "watching"]


# ── Ruxsatlar ──


@dataclass(frozen=True)
class TaskViewer:
    """Vazifalarni kim ko'rayotgani.

    Ko'radi: o'zi yaratgan, o'ziga berilgan yoki kuzatayotgan vazifalar; loyiha a'zosi —
    loyiha vazifalari; bo'lim rahbari — o'z bo'limi (va ichki bo'limlari) vazifalari;
    `tasks.manage_all` — hammasi. Loyiha egasi undagi vazifalarni tahrirlaydi ham.
    """

    user_id: int
    manage_all: bool
    department_ids: frozenset[int]
    project_ids: frozenset[int]  # a'zo yoki egasi
    owned_project_ids: frozenset[int]

    @classmethod
    async def of(cls, session: AsyncSession, user: User) -> "TaskViewer":
        departments: frozenset[int] = frozenset()
        employee = user.employee
        if user.can(Perm.EMPLOYEES_READ_DEPARTMENT) and employee and employee.department_id:
            departments = frozenset(await department_subtree(session, employee.department_id))
        member = await session.scalars(
            select(project_members.c.project_id).where(project_members.c.user_id == user.id)
        )
        owned = frozenset(
            await session.scalars(select(Project.id).where(Project.owner_id == user.id))
        )
        return cls(
            user.id, user.can(Perm.TASKS_MANAGE_ALL), departments, owned | frozenset(member), owned
        )

    def visible(self) -> ColumnElement[bool]:
        if self.manage_all:
            return true()
        conditions = [
            Task.creator_id == self.user_id,
            Task.assignee_id == self.user_id,
            self.watching(),
        ]
        if self.project_ids:
            conditions.append(Task.project_id.in_(self.project_ids))
        if self.department_ids:
            conditions.append(Task.department_id.in_(self.department_ids))
        return or_(*conditions)

    def watching(self) -> ColumnElement[bool]:
        return Task.id.in_(
            select(task_watchers.c.task_id).where(task_watchers.c.user_id == self.user_id)
        )

    def can_view(self, task: Task) -> bool:
        return (
            self.can_move(task)
            or task.project_id in self.project_ids
            or any(w.id == self.user_id for w in task.watchers)
        )

    def can_edit(self, task: Task) -> bool:
        """Barcha maydonlarni tahrirlash va o'chirish."""
        return (
            self.manage_all
            or task.creator_id == self.user_id
            or task.department_id in self.department_ids
            or task.project_id in self.owned_project_ids
        )

    def can_move(self, task: Task) -> bool:
        """Holatini o'zgartirish (ijrochi ham qila oladi)."""
        return self.can_edit(task) or task.assignee_id == self.user_id


def serialize(
    task: Task,
    viewer: TaskViewer,
    comments_count: int = 0,
    checklist_total: int = 0,
    checklist_done: int = 0,
) -> TaskRead:
    data = TaskRead.model_validate(task)
    data.comments_count = comments_count
    data.checklist_total = checklist_total
    data.checklist_done = checklist_done
    data.can_edit = viewer.can_edit(task)
    data.can_move = viewer.can_move(task)
    return data


# ── O'qish ──


def _count_of(model: type[TaskComment] | type[ChecklistItem], *conditions):
    return (
        select(func.count(model.id))
        .where(model.task_id == Task.id, *conditions)
        .correlate_except(model)
        .scalar_subquery()
    )


@dataclass
class TaskFilters:
    scope: Scope = "all"
    q: str | None = None
    assignee_id: int | None = None
    department_id: int | None = None
    project_id: int | None = None
    priority: TaskPriority | None = None
    done_days: int = 30  # «Bajarildi» ustunida necha kunlik vazifalar ko'rsatiladi


async def list_tasks(session: AsyncSession, viewer: TaskViewer, f: TaskFilters) -> list[TaskRead]:
    stmt = (
        select(
            Task,
            _count_of(TaskComment),
            _count_of(ChecklistItem),
            _count_of(ChecklistItem, ChecklistItem.is_done),
        )
        .options(*LOAD)
        .where(viewer.visible())
    )
    if f.scope == "assigned":
        stmt = stmt.where(Task.assignee_id == viewer.user_id)
    elif f.scope == "created":
        stmt = stmt.where(Task.creator_id == viewer.user_id)
    elif f.scope == "watching":
        stmt = stmt.where(viewer.watching())
    for word in (f.q or "").split()[:5]:
        stmt = stmt.where(or_(Task.title.ilike(f"%{word}%"), Task.description.ilike(f"%{word}%")))
    if f.assignee_id:
        stmt = stmt.where(Task.assignee_id == f.assignee_id)
    if f.department_id:
        stmt = stmt.where(
            Task.department_id.in_(await department_subtree(session, f.department_id))
        )
    if f.project_id:
        stmt = stmt.where(Task.project_id == f.project_id)
    if f.priority:
        stmt = stmt.where(Task.priority == f.priority)
    since = utcnow() - timedelta(days=f.done_days)
    stmt = stmt.where(or_(Task.status != TaskStatus.DONE, Task.completed_at >= since))
    rows = await session.execute(
        stmt.order_by(Task.sort_order, Task.id.desc()).limit(MAX_BOARD_ITEMS)
    )
    return [serialize(task, viewer, *counts) for task, *counts in rows.all()]


async def get_task(
    session: AsyncSession, viewer: TaskViewer, task_id: int, lock: bool = False
) -> Task:
    if lock:
        # Ikki kishi bir vaqtda «Bajarildi»ga ko'chirsa, takroriy vazifa ikki marta yaratilmasin
        await session.execute(select(Task.id).where(Task.id == task_id).with_for_update())
    task = await session.scalar(
        select(Task)
        .options(*LOAD)
        .where(Task.id == task_id)
        .execution_options(populate_existing=True)
    )
    if task is None or not viewer.can_view(task):
        raise NotFound()
    return task


async def task_detail(session: AsyncSession, viewer: TaskViewer, task_id: int) -> TaskDetail:
    task = await get_task(session, viewer, task_id)
    comments = (
        await session.scalars(
            select(TaskComment)
            .options(joinedload(TaskComment.author))
            .where(TaskComment.task_id == task_id)
            .order_by(TaskComment.created_at, TaskComment.id)
        )
    ).all()
    items = await _checklist(session, task_id)
    done = sum(i.is_done for i in items)
    data = TaskDetail(
        **serialize(task, viewer, len(comments), len(items), done).model_dump(),
        checklist=[ChecklistRead.model_validate(i) for i in items],
    )
    data.comments = [CommentRead.model_validate(c) for c in comments]
    return data


# ── Yozish ──


async def _active_user(session: AsyncSession, user_id: int | None) -> User | None:
    if user_id is None:
        return None
    user = await session.get(User, user_id)
    if user is None or not user.is_active:
        raise BadRequest("task.invalid_assignee")
    return user


async def _checklist(session: AsyncSession, task_id: int) -> list[ChecklistItem]:
    return list(
        await session.scalars(
            select(ChecklistItem).where(ChecklistItem.task_id == task_id).order_by(ChecklistItem.id)
        )
    )


async def _check_project(session: AsyncSession, viewer: TaskViewer, project_id: int | None) -> None:
    """Vazifani faqat o'zi a'zo bo'lgan, arxivlanmagan loyihaga qo'shish mumkin."""
    if project_id is None:
        return
    project = await session.get(Project, project_id)
    allowed = viewer.manage_all or project_id in viewer.project_ids
    if project is None or project.is_archived or not allowed:
        raise BadRequest("common.invalid_reference", field="project_id")


async def _active_users(
    session: AsyncSession, ids: list[int], keep: set[int] | frozenset[int] = frozenset()
) -> list[User]:
    """`keep` — avvaldan tanlanganlar: hisobi yopilgan bo'lsa ham saqlashga xalaqit bermaydi."""
    users = await _users(session, set(ids))
    if len(users) != len(set(ids)) or not all(u.is_active or u.id in keep for u in users):
        raise BadRequest("task.invalid_user")
    return users


async def _top_of_column(session: AsyncSession, status: TaskStatus) -> float:
    lowest = await session.scalar(select(func.min(Task.sort_order)).where(Task.status == status))
    return (lowest or 0) - 1


def _set_status(task: Task, status: TaskStatus) -> None:
    task.status = status
    task.completed_at = utcnow() if status == TaskStatus.DONE else None


async def create_task(
    session: AsyncSession, actor: User, data: TaskCreate
) -> tuple[Task, list[Notification]]:
    assignee = await _active_user(session, data.assignee_id)
    await _check_project(session, await TaskViewer.of(session, actor), data.project_id)
    watchers = await _active_users(session, data.watcher_ids or [])
    if data.recurrence and data.due_date is None:
        raise BadRequest("task.recurrence_needs_due")
    department_id = data.department_id
    if department_id is not None and await session.get(Department, department_id) is None:
        raise BadRequest("common.invalid_reference", field="department_id")
    if department_id is None:
        # Bo'lim ko'rsatilmasa — ijrochining (yoki yaratuvchining) bo'limi
        owner = assignee or actor
        department_id = owner.employee.department_id if owner.employee else None

    task = Task(
        title=data.title,
        description=data.description,
        priority=data.priority,
        due_date=data.due_date,
        creator_id=actor.id,
        assignee_id=assignee.id if assignee else None,
        department_id=department_id,
        project_id=data.project_id,
        recurrence=data.recurrence,
        recurrence_day=data.due_date.day if data.recurrence and data.due_date else None,
        watchers=watchers,
        sort_order=await _top_of_column(session, data.status),
    )
    _set_status(task, data.status)
    session.add(task)
    await session.flush()
    session.add_all(ChecklistItem(task_id=task.id, text=text) for text in data.checklist)

    sent: list[Notification] = []
    if assignee and assignee.id != actor.id:
        sent = await _notify_assigned(session, task, actor, assignee)
    sent += await _notify_watching(session, task, actor, watchers)
    return task, sent


async def update_task(
    session: AsyncSession, viewer: TaskViewer, actor: User, task_id: int, data: TaskUpdate
) -> list[Notification]:
    task = await get_task(session, viewer, task_id, lock=True)
    if not viewer.can_edit(task):
        raise Forbidden()
    changes = data.model_dump(exclude_unset=True)
    if "title" in changes and not changes["title"]:
        raise BadRequest("common.field_required", field="title")

    sent: list[Notification] = []
    if "assignee_id" in changes and changes["assignee_id"] != task.assignee_id:
        assignee = await _active_user(session, changes["assignee_id"])
        task.assignee_id = assignee.id if assignee else None
        if assignee and assignee.id != actor.id:
            sent += await _notify_assigned(session, task, actor, assignee)
    if "department_id" in changes:
        department_id = changes["department_id"]
        if department_id is not None and await session.get(Department, department_id) is None:
            raise BadRequest("common.invalid_reference", field="department_id")
        task.department_id = department_id
    if "project_id" in changes and changes["project_id"] != task.project_id:
        await _check_project(session, viewer, changes["project_id"])
        task.project_id = changes["project_id"]
    if changes.get("watcher_ids") is not None:
        before = {w.id for w in task.watchers}
        task.watchers = await _active_users(session, changes["watcher_ids"], before)
        added = [w for w in task.watchers if w.id not in before]
        sent += await _notify_watching(session, task, actor, added)
    for field in ("title", "description", "priority", "due_date"):
        if field in changes:
            if field == "priority" and changes[field] is None:
                continue
            setattr(task, field, changes[field])
    if "recurrence" in changes or "due_date" in changes:
        if "recurrence" in changes:
            task.recurrence = changes["recurrence"]
        if task.recurrence and task.due_date is None:
            raise BadRequest("task.recurrence_needs_due")
        task.recurrence_day = task.due_date.day if task.recurrence and task.due_date else None
    # Oxirida: takroriy vazifaning keyingisi yangilangan maydonlardan nusxa oladi
    if changes.get("status") and changes["status"] != task.status:
        sent += await _change_status(session, task, actor, changes["status"])
    return sent


async def move_task(
    session: AsyncSession, viewer: TaskViewer, actor: User, task_id: int, data: TaskMove
) -> list[Notification]:
    task = await get_task(session, viewer, task_id, lock=True)
    if not viewer.can_move(task):
        raise Forbidden()
    task.sort_order = data.sort_order
    if data.status != task.status:
        return await _change_status(session, task, actor, data.status)
    return []


async def delete_task(session: AsyncSession, viewer: TaskViewer, task_id: int) -> None:
    task = await get_task(session, viewer, task_id)
    if not viewer.can_edit(task):
        raise Forbidden()
    await session.delete(task)


# ── Checklist ──


async def _task_for_checklist(session: AsyncSession, viewer: TaskViewer, task_id: int) -> Task:
    task = await get_task(session, viewer, task_id, lock=True)
    if not viewer.can_move(task):  # ijrochi ham ishini qadamlarga bo'la oladi
        raise Forbidden()
    return task


async def add_checklist_item(
    session: AsyncSession, viewer: TaskViewer, task_id: int, text: str
) -> None:
    await _task_for_checklist(session, viewer, task_id)
    if len(await _checklist(session, task_id)) >= MAX_CHECKLIST:
        raise BadRequest("task.checklist_too_long", max=MAX_CHECKLIST)
    session.add(ChecklistItem(task_id=task_id, text=text))


async def _checklist_item(
    session: AsyncSession, viewer: TaskViewer, task_id: int, item_id: int
) -> ChecklistItem:
    await _task_for_checklist(session, viewer, task_id)
    item = await session.get(ChecklistItem, item_id)
    if item is None or item.task_id != task_id:
        raise NotFound()
    return item


async def update_checklist_item(
    session: AsyncSession,
    viewer: TaskViewer,
    task_id: int,
    item_id: int,
    text: str | None,
    is_done: bool | None,
) -> None:
    item = await _checklist_item(session, viewer, task_id, item_id)
    if text:
        item.text = text
    if is_done is not None:
        item.is_done = is_done


async def delete_checklist_item(
    session: AsyncSession, viewer: TaskViewer, task_id: int, item_id: int
) -> None:
    await session.delete(await _checklist_item(session, viewer, task_id, item_id))


async def unwatch(session: AsyncSession, viewer: TaskViewer, task_id: int) -> None:
    """Kuzatuvchi o'zini ro'yxatdan chiqaradi."""
    task = await get_task(session, viewer, task_id)
    task.watchers = [w for w in task.watchers if w.id != viewer.user_id]


async def add_comment(
    session: AsyncSession, viewer: TaskViewer, actor: User, task_id: int, body: str
) -> tuple[TaskComment, list[Notification]]:
    task = await get_task(session, viewer, task_id)
    comment = TaskComment(task_id=task.id, author_id=actor.id, body=body)
    session.add(comment)
    await session.flush()
    everyone = {task.creator_id, task.assignee_id, *(w.id for w in task.watchers)}
    recipients = await _users(session, everyone - {actor.id})
    sent = await notifications.notify(
        session,
        recipients,
        "task_comment",
        link=f"/tasks?open={task.id}",
        title=task.title,
        actor=actor.full_name,
        text=body[:200],
    )
    return comment, sent


async def delete_comment(
    session: AsyncSession, viewer: TaskViewer, task_id: int, comment_id: int
) -> None:
    await get_task(session, viewer, task_id)
    comment = await session.get(TaskComment, comment_id)
    if comment is None or comment.task_id != task_id:
        raise NotFound()
    if comment.author_id != viewer.user_id and not viewer.manage_all:
        raise Forbidden()
    await session.delete(comment)


# ── Bildirishnomalar ──


async def _users(session: AsyncSession, ids: set[int | None]) -> list[User]:
    clean = [i for i in ids if i is not None]
    if not clean:
        return []
    return list(await session.scalars(select(User).where(User.id.in_(clean))))


def _due(task: Task) -> str:
    return task.due_date.strftime("%d.%m.%Y") if task.due_date else "—"


async def _notify_assigned(
    session: AsyncSession, task: Task, actor: User, assignee: User
) -> list[Notification]:
    return await notifications.notify(
        session,
        [assignee],
        "task_assigned",
        link=f"/tasks?open={task.id}",
        title=task.title,
        actor=actor.full_name,
        due=_due(task),
    )


async def _notify_watching(
    session: AsyncSession, task: Task, actor: User, watchers: list[User]
) -> list[Notification]:
    return await notifications.notify(
        session,
        [w for w in watchers if w.id not in (actor.id, task.assignee_id)],
        "task_watching",
        link=f"/tasks?open={task.id}",
        title=task.title,
        actor=actor.full_name,
    )


def next_due(due: date, recurrence: Recurrence, day: int | None, today: date) -> date:
    """Keyingi muddat — bugundan keyingi birinchi takror (o'tkazib yuborilganlari yig'ilmaydi)."""
    if recurrence == Recurrence.MONTHLY:
        year, month = due.year, due.month
        while True:
            year, month = (year + 1, 1) if month == 12 else (year, month + 1)
            last = calendar.monthrange(year, month)[1]
            result = date(year, month, min(day or due.day, last))
            if result > today:
                return result
    step = 1 if recurrence == Recurrence.DAILY else 7
    skipped = max((today - due).days, 0) // step
    return due + timedelta(days=step * (skipped + 1))


async def _spawn_next(session: AsyncSession, task: Task, actor: User) -> list[Notification]:
    """Takroriy vazifa bajarildi: keyingisini yaratadi. Takrorlanish yangisiga o'tadi, shuning
    uchun eski vazifani qayta ochib-yopish yana nusxa yaratmaydi."""
    if task.recurrence is None or task.due_date is None:
        return []
    assignee = await session.get(User, task.assignee_id) if task.assignee_id else None
    if assignee is not None and not assignee.is_active:
        assignee = None  # ishdan ketgan ijrochiga berilmaydi
    following = Task(
        title=task.title,
        description=task.description,
        status=TaskStatus.TODO,
        priority=task.priority,
        due_date=next_due(task.due_date, task.recurrence, task.recurrence_day, date.today()),
        creator_id=task.creator_id,
        assignee_id=assignee.id if assignee else None,
        department_id=task.department_id,
        project_id=task.project_id,
        recurrence=task.recurrence,
        recurrence_day=task.recurrence_day,
        watchers=[w for w in task.watchers if w.is_active],
        sort_order=await _top_of_column(session, TaskStatus.TODO),
    )
    session.add(following)
    await session.flush()
    session.add_all(
        ChecklistItem(task_id=following.id, text=item.text)
        for item in await _checklist(session, task.id)
    )
    task.recurrence = None
    task.recurrence_day = None
    if assignee is None or assignee.id == actor.id:
        return []
    return await _notify_assigned(session, following, actor, assignee)


async def _change_status(
    session: AsyncSession, task: Task, actor: User, status: TaskStatus
) -> list[Notification]:
    """Holatni o'zgartiradi. Tekshiruvga yuborilganda va bajarilganda yaratuvchi va
    kuzatuvchilarga xabar boradi."""
    _set_status(task, status)
    if status not in (TaskStatus.REVIEW, TaskStatus.DONE):
        return []
    sent = await _spawn_next(session, task, actor) if status == TaskStatus.DONE else []
    recipients = {task.creator_id, *(w.id for w in task.watchers)} - {actor.id}
    return sent + await notifications.notify(
        session,
        await _users(session, recipients),
        f"task_{status.value}",
        link=f"/tasks?open={task.id}",
        title=task.title,
        actor=actor.full_name,
    )


def is_overdue(task: Task, today: date | None = None) -> bool:
    today = today or date.today()
    return task.status != TaskStatus.DONE and task.due_date is not None and task.due_date < today
