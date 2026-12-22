"""Loyihalar: vazifalarni guruhlash va a'zolarga ko'rsatish."""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.core.exceptions import BadRequest, Forbidden, NotFound
from app.core.permissions import Perm
from app.modules.tasks.models import Project, Task, TaskStatus
from app.modules.tasks.schemas import ProjectCreate, ProjectRead, ProjectUpdate
from app.modules.tasks.service import TaskViewer
from app.modules.users.models import User


def can_create(user: User) -> bool:
    """Loyihani rahbarlar ochadi."""
    return user.can(Perm.TASKS_MANAGE_ALL) or user.can(Perm.EMPLOYEES_READ_DEPARTMENT)


def _can_edit(project: Project, viewer: TaskViewer) -> bool:
    return viewer.manage_all or project.owner_id == viewer.user_id


async def _members(session: AsyncSession, ids: list[int]) -> list[User]:
    wanted = set(ids)
    users = list(
        await session.scalars(select(User).where(User.id.in_(wanted), User.is_active.is_(True)))
    )
    if len(users) != len(wanted):
        raise BadRequest("task.invalid_user")
    return users


async def list_projects(
    session: AsyncSession, viewer: TaskViewer, archived: bool
) -> list[ProjectRead]:
    stmt = (
        select(Project)
        .options(joinedload(Project.owner), selectinload(Project.members))
        .where(Project.is_archived.is_(archived))
        .order_by(Project.name, Project.id)
        .execution_options(populate_existing=True)
    )
    if not viewer.manage_all:
        stmt = stmt.where(Project.id.in_(viewer.project_ids))
    projects = list(await session.scalars(stmt))
    counts = {
        project_id: (total, done)
        for project_id, total, done in await session.execute(
            select(
                Task.project_id,
                func.count(),
                func.count().filter(Task.status == TaskStatus.DONE),
            )
            .where(Task.project_id.in_([p.id for p in projects]))
            .group_by(Task.project_id)
        )
    }
    result = []
    for project in projects:
        data = ProjectRead.model_validate(project)
        data.tasks_total, data.tasks_done = counts.get(project.id, (0, 0))
        data.can_edit = _can_edit(project, viewer)
        result.append(data)
    return result


async def create(session: AsyncSession, actor: User, data: ProjectCreate) -> Project:
    if not can_create(actor):
        raise Forbidden()
    project = Project(
        name=data.name,
        description=data.description,
        owner_id=actor.id,
        members=await _members(session, data.member_ids),
    )
    session.add(project)
    await session.flush()
    return project


async def _editable(session: AsyncSession, viewer: TaskViewer, project_id: int) -> Project:
    project = await session.scalar(
        select(Project).options(selectinload(Project.members)).where(Project.id == project_id)
    )
    if project is None or not (viewer.manage_all or project_id in viewer.project_ids):
        raise NotFound()
    if not _can_edit(project, viewer):
        raise Forbidden()
    return project


async def update(
    session: AsyncSession, viewer: TaskViewer, project_id: int, data: ProjectUpdate
) -> None:
    project = await _editable(session, viewer, project_id)
    changes = data.model_dump(exclude_unset=True)
    if changes.get("name"):
        project.name = changes["name"]
    if "description" in changes:
        project.description = changes["description"]
    if changes.get("is_archived") is not None:
        project.is_archived = changes["is_archived"]
    if changes.get("member_ids") is not None:
        # Hisobi yopilgan eski a'zolar saqlanishiga xalaqit bermasin
        inactive = [m.id for m in project.members if not m.is_active]
        wanted = [i for i in changes["member_ids"] if i not in inactive]
        project.members = await _members(session, wanted)


async def delete(session: AsyncSession, viewer: TaskViewer, project_id: int) -> None:
    """Loyiha o'chirilsa ham vazifalari qoladi (loyihasiz)."""
    await session.delete(await _editable(session, viewer, project_id))
