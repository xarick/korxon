"""Auditoriya: e'lon, so'rovnoma va h.k. kimga mo'ljallangani.

`all=True` — hamma. Aks holda: tanlangan bo'limlar (ichki bo'limlari bilan), rollar, guruhlar va
alohida foydalanuvchilardan istalgan biriga mos kelgan foydalanuvchi.
"""

from dataclasses import dataclass

from pydantic import BaseModel
from sqlalchemy import ColumnElement, Integer, String, any_, or_, select, true
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.core.exceptions import BadRequest
from app.modules.access.models import AccessRole, UserGroup, group_members
from app.modules.employees.models import Employee
from app.modules.organization.models import Department
from app.modules.organization.tree import department_ancestors, department_subtree
from app.modules.users.models import User
from app.modules.users.schemas import UserMini


class AudienceMixin:
    audience_all: Mapped[bool] = mapped_column(default=True, server_default=true())
    audience_departments: Mapped[list[int]] = mapped_column(
        ARRAY(Integer), default=list, server_default="{}"
    )
    audience_roles: Mapped[list[str]] = mapped_column(
        ARRAY(String(32)), default=list, server_default="{}"
    )
    audience_groups: Mapped[list[int]] = mapped_column(
        ARRAY(Integer), default=list, server_default="{}"
    )
    audience_users: Mapped[list[int]] = mapped_column(
        ARRAY(Integer), default=list, server_default="{}"
    )


class AudienceIn(BaseModel):
    all: bool = True
    departments: list[int] = []
    roles: list[str] = []
    groups: list[int] = []
    users: list[int] = []


class AudienceRead(BaseModel):
    all: bool
    departments: list[int]
    roles: list[str]
    groups: list[int]
    users: list[UserMini]


@dataclass(frozen=True)
class AudienceContext:
    """Foydalanuvchi qaysi auditoriyalarga kiradi."""

    user_id: int
    role: str
    department_ids: tuple[int, ...]  # o'z bo'limi va yuqori bo'limlar
    group_ids: tuple[int, ...]

    @classmethod
    async def of(cls, session: AsyncSession, user: User) -> "AudienceContext":
        employee = user.employee
        departments: list[int] = []
        if employee and employee.department_id:
            departments = await department_ancestors(session, employee.department_id)
        groups = await session.scalars(
            select(group_members.c.group_id).where(group_members.c.user_id == user.id)
        )
        return cls(user.id, user.role, tuple(departments), tuple(groups))


def visible_to(model: type[AudienceMixin], ctx: AudienceContext) -> ColumnElement[bool]:
    """SQL sharti: yozuv shu foydalanuvchiga mo'ljallanganmi."""
    conditions = [
        model.audience_all.is_(True),
        any_(model.audience_roles) == ctx.role,
        any_(model.audience_users) == ctx.user_id,
    ]
    if ctx.department_ids:
        conditions.append(model.audience_departments.overlap(list(ctx.department_ids)))
    if ctx.group_ids:
        conditions.append(model.audience_groups.overlap(list(ctx.group_ids)))
    return or_(*conditions)


def matches(item: AudienceMixin, ctx: AudienceContext) -> bool:
    return (
        item.audience_all
        or ctx.role in item.audience_roles
        or ctx.user_id in item.audience_users
        or bool(set(item.audience_departments) & set(ctx.department_ids))
        or bool(set(item.audience_groups) & set(ctx.group_ids))
    )


async def _check_ids(session: AsyncSession, model, column, ids: list, field: str) -> None:
    if ids and len(set(await session.scalars(select(column).where(column.in_(ids))))) != len(
        set(ids)
    ):
        raise BadRequest("common.invalid_reference", field=field)


async def apply(session: AsyncSession, item: AudienceMixin, data: AudienceIn) -> None:
    """Auditoriyani tekshirib, yozuvga o'rnatadi."""
    if not data.all and not (data.departments or data.roles or data.groups or data.users):
        raise BadRequest("audience.empty")
    await _check_ids(session, Department, Department.id, data.departments, "departments")
    await _check_ids(session, AccessRole, AccessRole.code, data.roles, "roles")
    await _check_ids(session, UserGroup, UserGroup.id, data.groups, "groups")
    await _check_ids(session, User, User.id, data.users, "users")
    item.audience_all = data.all
    item.audience_departments = [] if data.all else sorted(set(data.departments))
    item.audience_roles = [] if data.all else sorted(set(data.roles))
    item.audience_groups = [] if data.all else sorted(set(data.groups))
    item.audience_users = [] if data.all else sorted(set(data.users))


async def read(session: AsyncSession, item: AudienceMixin) -> AudienceRead:
    users = []
    if item.audience_users:
        users = list(
            await session.scalars(
                select(User).where(User.id.in_(item.audience_users)).order_by(User.full_name)
            )
        )
    return AudienceRead(
        all=item.audience_all,
        departments=item.audience_departments,
        roles=item.audience_roles,
        groups=item.audience_groups,
        users=[UserMini.model_validate(u) for u in users],
    )


async def resolve_users(session: AsyncSession, item: AudienceMixin) -> list[User]:
    """Auditoriyaga kiradigan barcha faol foydalanuvchilar (bildirishnoma yuborish uchun)."""
    stmt = select(User).where(User.is_active.is_(True))
    if not item.audience_all:
        conditions: list[ColumnElement[bool]] = []
        if item.audience_roles:
            conditions.append(User.role.in_(item.audience_roles))
        if item.audience_users:
            conditions.append(User.id.in_(item.audience_users))
        if item.audience_groups:
            conditions.append(
                User.id.in_(
                    select(group_members.c.user_id).where(
                        group_members.c.group_id.in_(item.audience_groups)
                    )
                )
            )
        if item.audience_departments:
            departments: set[int] = set()
            for dep in item.audience_departments:
                departments.update(await department_subtree(session, dep))
            conditions.append(
                User.id.in_(
                    select(Employee.user_id).where(
                        Employee.department_id.in_(departments),
                        Employee.user_id.is_not(None),
                        Employee.deleted_at.is_(None),
                    )
                )
            )
        if not conditions:
            return []
        stmt = stmt.where(or_(*conditions))
    return list(await session.scalars(stmt))
