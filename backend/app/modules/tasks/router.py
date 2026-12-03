"""Vazifalar API (Kanban doska)."""

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Response

from app.core.deps import CurrentUser, SessionDep
from app.modules.attachments import service as attachments
from app.modules.attachments.models import OwnerType
from app.modules.notifications import service as notifications
from app.modules.tasks import service
from app.modules.tasks.models import TaskPriority
from app.modules.tasks.schemas import (
    CommentCreate,
    CommentRead,
    TaskCreate,
    TaskDetail,
    TaskMove,
    TaskRead,
    TaskUpdate,
)
from app.modules.tasks.service import Scope, TaskFilters, TaskViewer
from app.modules.users.schemas import UserMini

router = APIRouter(prefix="/tasks", tags=["tasks"])


def filters(
    scope: Scope = "all",
    q: str | None = Query(None, max_length=100),
    assignee_id: int | None = None,
    department_id: int | None = None,
    priority: TaskPriority | None = None,
    done_days: int = Query(30, ge=1, le=365),
) -> TaskFilters:
    return TaskFilters(
        scope=scope,
        q=q,
        assignee_id=assignee_id,
        department_id=department_id,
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
