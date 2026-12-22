"""Vazifalar API (Kanban doska)."""

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Response

from app.core.deps import CurrentUser, SessionDep
from app.modules.attachments import service as attachments
from app.modules.attachments.models import OwnerType
from app.modules.notifications import service as notifications
from app.modules.tasks import projects, service
from app.modules.tasks.models import TaskPriority
from app.modules.tasks.schemas import (
    ChecklistCreate,
    ChecklistUpdate,
    CommentCreate,
    CommentRead,
    ProjectCreate,
    ProjectList,
    ProjectUpdate,
    TaskCreate,
    TaskDetail,
    TaskMove,
    TaskRead,
    TaskUpdate,
)
from app.modules.tasks.service import Scope, TaskFilters, TaskViewer
from app.modules.users.models import User
from app.modules.users.schemas import UserMini

router = APIRouter(prefix="/tasks", tags=["tasks"])
projects_router = APIRouter(prefix="/projects", tags=["projects"])


def filters(
    scope: Scope = "all",
    q: str | None = Query(None, max_length=100),
    assignee_id: int | None = None,
    department_id: int | None = None,
    project_id: int | None = None,
    priority: TaskPriority | None = None,
    done_days: int = Query(30, ge=1, le=365),
) -> TaskFilters:
    return TaskFilters(
        scope=scope,
        q=q,
        assignee_id=assignee_id,
        department_id=department_id,
        project_id=project_id,
        priority=priority,
        done_days=done_days,
    )


@router.get("", response_model=list[TaskRead])
async def list_tasks(user: CurrentUser, session: SessionDep, f: TaskFilters = Depends(filters)):
    """Doska uchun vazifalar. «Bajarildi» ustunida faqat oxirgi `done_days` kunlik vazifalar."""
    viewer = await TaskViewer.of(session, user)
    return await service.list_tasks(session, viewer, f)


@router.post("", response_model=TaskDetail, status_code=201)
async def create_task(
    data: TaskCreate,
    session: SessionDep,
    background: BackgroundTasks,
    user: CurrentUser,
):
    """Yangi vazifa. Ijrochiga bildirishnoma yuboriladi."""
    task, sent = await service.create_task(session, user, data)
    await session.commit()
    notifications.schedule_delivery(background, sent)
    viewer = await TaskViewer.of(session, user)
    return await service.task_detail(session, viewer, task.id)


@router.get("/{task_id}", response_model=TaskDetail)
async def get_task(task_id: int, user: CurrentUser, session: SessionDep):
    """Vazifa va uning izohlari."""
    viewer = await TaskViewer.of(session, user)
    return await service.task_detail(session, viewer, task_id)


@router.patch("/{task_id}", response_model=TaskDetail)
async def update_task(
    task_id: int,
    data: TaskUpdate,
    user: CurrentUser,
    session: SessionDep,
    background: BackgroundTasks,
):
    """Vazifani tahrirlash (faqat yuborilgan maydonlar o'zgaradi)."""
    viewer = await TaskViewer.of(session, user)
    sent = await service.update_task(session, viewer, user, task_id, data)
    await session.commit()
    notifications.schedule_delivery(background, sent)
    return await service.task_detail(session, viewer, task_id)


@router.post("/{task_id}/move", response_model=TaskRead)
async def move_task(
    task_id: int,
    data: TaskMove,
    user: CurrentUser,
    session: SessionDep,
    background: BackgroundTasks,
):
    """Kartochkani doskada ko'chirish (ustun va tartib). Ijrochi ham qila oladi."""
    viewer = await TaskViewer.of(session, user)
    sent = await service.move_task(session, viewer, user, task_id, data)
    await session.commit()
    notifications.schedule_delivery(background, sent)
    return await service.task_detail(session, viewer, task_id)


@router.delete("/{task_id}", status_code=204)
async def delete_task(
    task_id: int, user: CurrentUser, session: SessionDep, background: BackgroundTasks
):
    """Vazifani o'chirish (yaratuvchi, bo'lim rahbari yoki `tasks.manage_all`)."""
    viewer = await TaskViewer.of(session, user)
    await service.delete_task(session, viewer, task_id)
    files = await attachments.delete_for_owner(session, OwnerType.TASK, task_id)
    await session.commit()
    background.add_task(attachments.remove_files, files)
    return Response(status_code=204)


@router.post("/{task_id}/comments", response_model=CommentRead, status_code=201)
async def add_comment(
    task_id: int,
    data: CommentCreate,
    user: CurrentUser,
    session: SessionDep,
    background: BackgroundTasks,
):
    """Izoh qoldirish. Yaratuvchi va ijrochiga bildirishnoma boradi."""
    viewer = await TaskViewer.of(session, user)
    comment, sent = await service.add_comment(session, viewer, user, task_id, data.body)
    await session.commit()
    notifications.schedule_delivery(background, sent)
    return CommentRead(
        id=comment.id,
        body=comment.body,
        author=UserMini.model_validate(user),
        created_at=comment.created_at,
    )


@router.delete("/{task_id}/comments/{comment_id}", status_code=204)
async def delete_comment(task_id: int, comment_id: int, user: CurrentUser, session: SessionDep):
    """O'z izohini o'chirish."""
    viewer = await TaskViewer.of(session, user)
    await service.delete_comment(session, viewer, task_id, comment_id)
    await session.commit()
    return Response(status_code=204)


# ── Checklist va kuzatuvchilar ──


@router.post("/{task_id}/checklist", response_model=TaskDetail, status_code=201)
async def add_checklist_item(
    task_id: int, data: ChecklistCreate, user: CurrentUser, session: SessionDep
):
    """Qadam qo'shish (ijrochi ham qila oladi)."""
    viewer = await TaskViewer.of(session, user)
    await service.add_checklist_item(session, viewer, task_id, data.text)
    await session.commit()
    return await service.task_detail(session, viewer, task_id)


@router.patch("/{task_id}/checklist/{item_id}", response_model=TaskDetail)
async def update_checklist_item(
    task_id: int, item_id: int, data: ChecklistUpdate, user: CurrentUser, session: SessionDep
):
    """Qadamni belgilash yoki matnini o'zgartirish."""
    viewer = await TaskViewer.of(session, user)
    await service.update_checklist_item(session, viewer, task_id, item_id, data.text, data.is_done)
    await session.commit()
    return await service.task_detail(session, viewer, task_id)


@router.delete("/{task_id}/checklist/{item_id}", response_model=TaskDetail)
async def delete_checklist_item(task_id: int, item_id: int, user: CurrentUser, session: SessionDep):
    """Qadamni o'chirish."""
    viewer = await TaskViewer.of(session, user)
    await service.delete_checklist_item(session, viewer, task_id, item_id)
    await session.commit()
    return await service.task_detail(session, viewer, task_id)


@router.delete("/{task_id}/watch", status_code=204)
async def unwatch(task_id: int, user: CurrentUser, session: SessionDep):
    """Vazifani kuzatishni to'xtatish."""
    await service.unwatch(session, await TaskViewer.of(session, user), task_id)
    await session.commit()


# ── Loyihalar ──


async def _projects(session: SessionDep, user: User, archived: bool = False) -> ProjectList:
    viewer = await TaskViewer.of(session, user)
    return ProjectList(
        items=await projects.list_projects(session, viewer, archived),
        can_create=projects.can_create(user),
    )


@projects_router.get("", response_model=ProjectList)
async def list_projects(user: CurrentUser, session: SessionDep, archived: bool = False):
    """Men a'zo bo'lgan loyihalar (`tasks.manage_all` — hammasi)."""
    return await _projects(session, user, archived)


@projects_router.post("", response_model=ProjectList, status_code=201)
async def create_project(data: ProjectCreate, user: CurrentUser, session: SessionDep):
    """Yangi loyiha. Yaratuvchi — egasi. Yangilangan ro'yxat qaytadi."""
    await projects.create(session, user, data)
    await session.commit()
    return await _projects(session, user)


@projects_router.patch("/{project_id}", status_code=204)
async def update_project(
    project_id: int, data: ProjectUpdate, user: CurrentUser, session: SessionDep
):
    """Nomi, a'zolari yoki arxiv holati (egasi yoki `tasks.manage_all`)."""
    await projects.update(session, await TaskViewer.of(session, user), project_id, data)
    await session.commit()


@projects_router.delete("/{project_id}", status_code=204)
async def delete_project(project_id: int, user: CurrentUser, session: SessionDep):
    """Loyihani o'chirish. Vazifalari qoladi."""
    await projects.delete(session, await TaskViewer.of(session, user), project_id)
    await session.commit()
