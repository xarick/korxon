"""Xodimlar biznes logikasi: ro'yxat, ko'rish huquqlari, yaratish, tahrirlash."""

from dataclasses import dataclass
from datetime import date
from typing import Any, Literal

from sqlalchemy import Select, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.database import utcnow
from app.core.exceptions import BadRequest, Conflict, NotFound
from app.core.permissions import Perm
from app.core.schemas import apply_changes
from app.modules.access.service import guard_manage_user
from app.modules.auth.service import revoke_all
from app.modules.employees.enums import EmploymentStatus, EmploymentType
from app.modules.employees.models import Employee
from app.modules.employees.schemas import (
    DIRECTORY_FIELDS,
    EmployeeCreate,
    EmployeeRead,
    EmployeeUpdate,
)
from app.modules.organization.models import Branch, Department, Position
from app.modules.organization.tree import department_subtree
from app.modules.users.models import User

LOAD_OPTIONS = (
    joinedload(Employee.branch),
    joinedload(Employee.department),
    joinedload(Employee.position),
    joinedload(Employee.manager),
)

SortField = Literal["last_name", "hire_date", "employee_number", "created_at", "birth_date"]


# ── Ko'rish huquqlari ──


@dataclass(frozen=True)
class Viewer:
    """Ma'lumotni kim ko'rayotgani."""

    user_id: int
    perms: frozenset[str]
    employee_id: int | None
    # Rahbar uchun: o'z bo'limi va uning barcha ichki bo'limlari
    department_ids: frozenset[int]

    @classmethod
    async def of(cls, session: AsyncSession, user: User) -> "Viewer":
        employee = user.employee
        departments: frozenset[int] = frozenset()
        if (
            employee
            and employee.department_id
            and user.can(Perm.EMPLOYEES_READ_DEPARTMENT)
            and not user.can(Perm.EMPLOYEES_READ_ALL)
        ):
            departments = frozenset(await department_subtree(session, employee.department_id))
        return cls(
            user_id=user.id,
            perms=user.permissions,
            employee_id=employee.id if employee else None,
            department_ids=departments,
        )

    def can_view_full(self, employee: Employee) -> bool:
        """Xodimning to'liq (maxfiy) ma'lumotini ko'ra oladimi."""
        if Perm.EMPLOYEES_READ_ALL in self.perms or employee.id == self.employee_id:
            return True
        return employee.department_id in self.department_ids


def serialize(employee: Employee, viewer: Viewer) -> EmployeeRead:
    """Xodimni ruxsatga qarab to'liq yoki ma'lumotnoma ko'rinishida qaytaradi."""
    data = EmployeeRead.model_validate(employee)
    if viewer.can_view_full(employee):
        return data
    return EmployeeRead(**{f: getattr(data, f) for f in DIRECTORY_FIELDS}, is_full=False)


# ── O'qish ──


@dataclass
class EmployeeFilters:
    q: str | None = None
    department_id: int | None = None
    include_subdepartments: bool = True
    branch_id: int | None = None
    position_id: int | None = None
    status: EmploymentStatus | None = None
    employment_type: EmploymentType | None = None
    include_dismissed: bool = False
    sort: SortField = "last_name"
    order: Literal["asc", "desc"] = "asc"


async def list_query(session: AsyncSession, f: EmployeeFilters) -> Select:
    """Filtrlar bo'yicha xodimlar so'rovi."""
    stmt = select(Employee).options(*LOAD_OPTIONS).where(Employee.deleted_at.is_(None))

    if f.q:
        for word in f.q.split()[:5]:
            like = f"%{word}%"
            stmt = stmt.where(
                or_(
                    Employee.last_name.ilike(like),
                    Employee.first_name.ilike(like),
                    Employee.middle_name.ilike(like),
                    Employee.employee_number.ilike(like),
                    Employee.phone.ilike(like),
                    Employee.email.ilike(like),
                )
            )
    if f.department_id:
        if f.include_subdepartments:
            ids = await department_subtree(session, f.department_id)
            stmt = stmt.where(Employee.department_id.in_(ids))
        else:
            stmt = stmt.where(Employee.department_id == f.department_id)
    if f.branch_id:
        stmt = stmt.where(Employee.branch_id == f.branch_id)
    if f.position_id:
        stmt = stmt.where(Employee.position_id == f.position_id)
    if f.employment_type:
        stmt = stmt.where(Employee.employment_type == f.employment_type)
    if f.status:
        stmt = stmt.where(Employee.employment_status == f.status)
    elif not f.include_dismissed:
        stmt = stmt.where(Employee.employment_status != EmploymentStatus.DISMISSED)

    column = getattr(Employee, f.sort)
    ordered = column.desc().nulls_last() if f.order == "desc" else column.asc().nulls_last()
    return stmt.order_by(ordered, Employee.last_name, Employee.first_name, Employee.id)


async def get_employee(session: AsyncSession, employee_id: int) -> Employee:
    """Xodimni bog'liq ma'lumotlari bilan oladi."""
    employee = await session.scalar(
        select(Employee)
        .options(*LOAD_OPTIONS)
        .where(Employee.id == employee_id, Employee.deleted_at.is_(None))
        .execution_options(populate_existing=True)
    )
    if employee is None:
        raise NotFound()
    return employee


# ── Yozish ──

REFERENCES: tuple[tuple[str, type], ...] = (
    ("branch_id", Branch),
    ("department_id", Department),
    ("position_id", Position),
    ("manager_id", Employee),
)


async def _validate(
    session: AsyncSession, changes: dict[str, Any], employee_id: int | None
) -> None:
    for field, model in REFERENCES:
        value = changes.get(field)
        if value is not None and await session.get(model, value) is None:
            raise BadRequest("common.invalid_reference", field=field)
    if employee_id and changes.get("manager_id") == employee_id:
        raise BadRequest("employee.self_manager")

    for field, code in (
        ("employee_number", "employee.number_taken"),
        ("pinfl", "employee.pinfl_taken"),
    ):
        value = changes.get(field)
        if not value:
            continue
        stmt = select(Employee.id).where(getattr(Employee, field) == value)
        if employee_id:
            stmt = stmt.where(Employee.id != employee_id)
        if await session.scalar(stmt):
            raise Conflict(code)


async def _assign_number(session: AsyncSession, employee: Employee) -> None:
    """Tabel raqami kiritilmagan bo'lsa, ID asosida avtomatik beradi: 00042."""
    if employee.employee_number:
        return
    candidate, suffix = f"{employee.id:05d}", 1
    while await session.scalar(select(Employee.id).where(Employee.employee_number == candidate)):
        suffix += 1
        candidate = f"{employee.id:05d}-{suffix}"
    employee.employee_number = candidate


def _apply_status_rules(employee: Employee) -> None:
    if employee.employment_status == EmploymentStatus.DISMISSED and employee.dismissal_date is None:
        employee.dismissal_date = date.today()


async def close_account(session: AsyncSession, actor: User | None, employee: Employee) -> None:
    """Ishdan bo'shagan (yoki o'chirilgan) xodim tizimga kira olmaydi: hisob va sessiyalar yopiladi.

    Qayta ishga olinsa, hisobni admin «Foydalanuvchilar» sahifasida o'zi yoqadi.
    """
    user = await session.get(User, employee.user_id) if employee.user_id else None
    if user is None or not user.is_active:
        return
    if actor is not None:
        if user.id == actor.id:
            raise BadRequest("user.cannot_modify_self")
        # Xodim kartasi orqali o'zidan yuqori hisobni (masalan, admin) o'chirib bo'lmasin
        await guard_manage_user(session, actor, user)
    user.is_active = False
    await revoke_all(session, user.id)


async def create_employee(
    session: AsyncSession, actor: User | None, data: EmployeeCreate
) -> Employee:
    """Yangi xodim qo'shadi (commit chaqiruvchida)."""
    changes = data.model_dump(exclude_none=True)
    await _validate(session, changes, None)
    employee = Employee(**changes, created_by_id=actor.id if actor else None)
    _apply_status_rules(employee)
    session.add(employee)
    await session.flush()
    await _assign_number(session, employee)
    return employee


async def update_employee(
    session: AsyncSession,
    actor: User | None,
    employee_id: int,
    data: EmployeeUpdate,
    *,
    partial: bool = True,
) -> Employee:
    """Xodimni tahrirlaydi. `partial=False` bo'lsa bo'sh qiymatlar e'tiborga olinmaydi (import)."""
    employee = await get_employee(session, employee_id)
    changes = data.model_dump(exclude_unset=partial, exclude_none=not partial)
    await _validate(session, changes, employee_id)
    was_dismissed = employee.employment_status == EmploymentStatus.DISMISSED
    if "extra" in changes and changes["extra"] is None:
        changes["extra"] = {}
    apply_changes(
        employee,
        changes,
        required=("last_name", "first_name", "employment_status", "employee_number"),
    )
    _apply_status_rules(employee)
    if employee.employment_status == EmploymentStatus.DISMISSED and not was_dismissed:
        await close_account(session, actor, employee)
    return employee


async def delete_employee(session: AsyncSession, actor: User, employee_id: int) -> None:
    """Xodimni o'chiradi (soft delete). Bog'langan hisob o'chiriladi (faolsizlantiriladi)."""
    employee = await get_employee(session, employee_id)
    await close_account(session, actor, employee)
    employee.deleted_at = utcnow()
