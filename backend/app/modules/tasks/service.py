"""Vazifalar biznes logikasi: kim nimani ko'radi va o'zgartiradi, bildirishnomalar."""

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from sqlalchemy import ColumnElement, func, or_, select, true
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.database import utcnow
from app.core.exceptions import BadRequest, Forbidden, NotFound
from app.core.permissions import Perm
from app.modules.notifications import service as notifications
from app.modules.notifications.models import Notification
from app.modules.organization.models import Department
from app.modules.organization.tree import department_subtree
from app.modules.tasks.models import Task, TaskComment, TaskPriority, TaskStatus
from app.modules.tasks.schemas import (
    CommentRead,
    TaskCreate,
    TaskDetail,
    TaskMove,
    TaskRead,
    TaskUpdate,
)
from app.modules.users.models import User

LOAD = (joinedload(Task.creator), joinedload(Task.assignee), joinedload(Task.department))
MAX_BOARD_ITEMS = 500

Scope = Literal["all", "assigned", "created"]


# ── Ruxsatlar ──


@dataclass(frozen=True)
class TaskViewer:
    """Vazifalarni kim ko'rayotgani.

    Ko'radi: o'zi yaratgan yoki o'ziga berilgan vazifalar; bo'lim rahbari — o'z bo'limi
    (va ichki bo'limlari) vazifalari; `tasks.manage_all` — hammasi.
    """

    user_id: int
    manage_all: bool
    department_ids: frozenset[int]

    @classmethod
    async def of(cls, session: AsyncSession, user: User) -> "TaskViewer":
        departments: frozenset[int] = frozenset()
        employee = user.employee
        if user.can(Perm.EMPLOYEES_READ_DEPARTMENT) and employee and employee.department_id:
            departments = frozenset(await department_subtree(session, employee.department_id))
        return cls(user.id, user.can(Perm.TASKS_MANAGE_ALL), departments)

    def visible(self) -> ColumnElement[bool]:
        if self.manage_all:
            return true()
        conditions = [Task.creator_id == self.user_id, Task.assignee_id == self.user_id]
        if self.department_ids:
            conditions.append(Task.department_id.in_(self.department_ids))
        return or_(*conditions)

    def can_view(self, task: Task) -> bool:
        return self.can_edit(task) or task.assignee_id == self.user_id

    def can_edit(self, task: Task) -> bool:
        """Barcha maydonlarni tahrirlash va o'chirish."""
        return (
            self.manage_all
            or task.creator_id == self.user_id
            or (task.department_id is not None and task.department_id in self.department_ids)
        )

    def can_move(self, task: Task) -> bool:
        """Holatini o'zgartirish (ijrochi ham qila oladi)."""
        return self.can_edit(task) or task.assignee_id == self.user_id


def serialize(task: Task, viewer: TaskViewer, comments_count: int = 0) -> TaskRead:
    data = TaskRead.model_validate(task)
    data.comments_count = comments_count
    data.can_edit = viewer.can_edit(task)
    data.can_move = viewer.can_move(task)
    return data


# ── O'qish ──


def _comments_count():
    return (
        select(func.count(TaskComment.id))
        .where(TaskComment.task_id == Task.id)
        .correlate_except(TaskComment)
        .scalar_subquery()
        .label("comments_count")
    )


@dataclass
class TaskFilters:
    scope: Scope = "all"
    q: str | None = None
    assignee_id: int | None = None
    department_id: int | None = None
    priority: TaskPriority | None = None
    done_days: int = 30  # «Bajarildi» ustunida necha kunlik vazifalar ko'rsatiladi


async def list_tasks(session: AsyncSession, viewer: TaskViewer, f: TaskFilters) -> list[TaskRead]:
    stmt = select(Task, _comments_count()).options(*LOAD).where(viewer.visible())
    if f.scope == "assigned":
        stmt = stmt.where(Task.assignee_id == viewer.user_id)
    elif f.scope == "created":
        stmt = stmt.where(Task.creator_id == viewer.user_id)
    for word in (f.q or "").split()[:5]:
        stmt = stmt.where(or_(Task.title.ilike(f"%{word}%"), Task.description.ilike(f"%{word}%")))
    if f.assignee_id:
        stmt = stmt.where(Task.assignee_id == f.assignee_id)
    if f.department_id:
        stmt = stmt.where(
            Task.department_id.in_(await department_subtree(session, f.department_id))
        )
    if f.priority:
        stmt = stmt.where(Task.priority == f.priority)
    since = utcnow() - timedelta(days=f.done_days)
    stmt = stmt.where(or_(Task.status != TaskStatus.DONE, Task.completed_at >= since))
    rows = await session.execute(
        stmt.order_by(Task.sort_order, Task.id.desc()).limit(MAX_BOARD_ITEMS)
    )
    return [serialize(task, viewer, count) for task, count in rows.all()]


async def get_task(session: AsyncSession, viewer: TaskViewer, task_id: int) -> Task:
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
    data = TaskDetail(**serialize(task, viewer, len(comments)).model_dump())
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
        sort_order=await _top_of_column(session, data.status),
    )
    _set_status(task, data.status)
    session.add(task)
    await session.flush()

    sent: list[Notification] = []
    if assignee and assignee.id != actor.id:
        sent = await _notify_assigned(session, task, actor, assignee)
    return task, sent


async def update_task(
    session: AsyncSession, viewer: TaskViewer, actor: User, task_id: int, data: TaskUpdate
) -> list[Notification]:
    task = await get_task(session, viewer, task_id)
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
    if changes.get("status") and changes["status"] != task.status:
        sent += await _change_status(session, task, actor, changes["status"])
    for field in ("title", "description", "priority", "due_date"):
        if field in changes:
            if field == "priority" and changes[field] is None:
                continue
            setattr(task, field, changes[field])
    return sent


async def move_task(
    session: AsyncSession, viewer: TaskViewer, actor: User, task_id: int, data: TaskMove
) -> list[Notification]:
    task = await get_task(session, viewer, task_id)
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


async def add_comment(
    session: AsyncSession, viewer: TaskViewer, actor: User, task_id: int, body: str
) -> tuple[TaskComment, list[Notification]]:
    task = await get_task(session, viewer, task_id)
    comment = TaskComment(task_id=task.id, author_id=actor.id, body=body)
    session.add(comment)
    await session.flush()
    recipients = await _users(session, {task.creator_id, task.assignee_id} - {actor.id})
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


async def _change_status(
    session: AsyncSession, task: Task, actor: User, status: TaskStatus
) -> list[Notification]:
    """Holatni o'zgartiradi. Tekshiruvga yuborilganda va bajarilganda yaratuvchiga xabar boradi."""
    _set_status(task, status)
    if status not in (TaskStatus.REVIEW, TaskStatus.DONE) or task.creator_id in (None, actor.id):
        return []
    return await notifications.notify(
        session,
        await _users(session, {task.creator_id}),
        f"task_{status.value}",
        link=f"/tasks?open={task.id}",
        title=task.title,
        actor=actor.full_name,
    )


def is_overdue(task: Task, today: date | None = None) -> bool:
    today = today or date.today()
    return task.status != TaskStatus.DONE and task.due_date is not None and task.due_date < today
