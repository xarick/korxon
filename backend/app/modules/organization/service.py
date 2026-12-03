"""Tashkilot tuzilmasi biznes logikasi."""

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.exceptions import BadRequest, Conflict, NotFound
from app.core.schemas import apply_changes
from app.modules.employees.enums import EmploymentStatus
from app.modules.employees.models import Employee
from app.modules.organization.models import Branch, Department, Organization, Position
from app.modules.organization.schemas import (
    BranchCreate,
    BranchUpdate,
    DepartmentCreate,
    DepartmentUpdate,
    OrganizationUpdate,
    PositionCreate,
    PositionUpdate,
)

ORGANIZATION_ID = 1


def _employees_count(fk: Any, parent_id: Any) -> Any:
    """Faol (o'chirilmagan, ishdan bo'shamagan) xodimlar soni — korrelyatsiyalangan subquery."""
    return (
        select(func.count(Employee.id))
        .where(
            fk == parent_id,
            Employee.deleted_at.is_(None),
            Employee.employment_status != EmploymentStatus.DISMISSED,
        )
        .correlate_except(Employee)
        .scalar_subquery()
    )


def _with_count(obj: Any, count: int) -> Any:
    obj.employees_count = count
    return obj


async def _ensure_exists(
    session: AsyncSession, model: type, obj_id: int | None, field: str
) -> None:
    if obj_id is not None and await session.get(model, obj_id) is None:
        raise BadRequest("common.invalid_reference", field=field)


async def _ensure_code_free(
    session: AsyncSession, model: Any, code: str | None, exclude_id: int | None = None
) -> None:
    if not code:
        return
    stmt = select(model.id).where(model.code == code)
    if exclude_id:
        stmt = stmt.where(model.id != exclude_id)
    if await session.scalar(stmt):
        raise Conflict("code.taken")


async def _ensure_employee(session: AsyncSession, employee_id: int | None, field: str) -> None:
    await _ensure_exists(session, Employee, employee_id, field)


# ── Tashkilot ──


async def get_organization(session: AsyncSession) -> Organization | None:
    """Tashkilot yozuvi (hali kiritilmagan bo'lishi mumkin)."""
    return await session.get(Organization, ORGANIZATION_ID)


async def update_organization(session: AsyncSession, data: OrganizationUpdate) -> Organization:
    """Tashkilot ma'lumotlarini saqlaydi (yo'q bo'lsa yaratadi)."""
    org = await get_organization(session)
    if org is None:
        org = Organization(id=ORGANIZATION_ID, name_uz=data.name_uz)
        session.add(org)
    apply_changes(org, data.model_dump(exclude_unset=True), required=("name_uz",))
    return org


# ── Filiallar ──


async def list_branches(session: AsyncSession) -> list[Branch]:
    count = _employees_count(Employee.branch_id, Branch.id).label("cnt")
    rows = await session.execute(
        select(Branch, count)
        .options(joinedload(Branch.head))
        .order_by(Branch.is_main.desc(), Branch.sort_order, Branch.name_uz)
    )
    return [_with_count(b, c) for b, c in rows.unique().all()]


async def get_branch(session: AsyncSession, branch_id: int) -> Branch:
    count = _employees_count(Employee.branch_id, Branch.id).label("cnt")
    row = (
        await session.execute(
            select(Branch, count)
            .options(joinedload(Branch.head))
            .where(Branch.id == branch_id)
            .execution_options(populate_existing=True)
        )
    ).first()
    if row is None:
        raise NotFound()
    return _with_count(*row)


async def save_branch(
    session: AsyncSession, data: BranchCreate | BranchUpdate, branch_id: int | None = None
) -> int:
    changes = data.model_dump(exclude_unset=branch_id is not None)
    branch = await get_branch(session, branch_id) if branch_id else Branch()
    await _ensure_code_free(session, Branch, changes.get("code"), branch_id)
    await _ensure_employee(session, changes.get("head_employee_id"), "head_employee_id")
    apply_changes(branch, changes, required=("name_uz",))
    if branch_id is None:
        session.add(branch)
    await session.flush()
    return branch.id


async def delete_branch(session: AsyncSession, branch_id: int) -> None:
    branch = await get_branch(session, branch_id)
    has_departments = await session.scalar(
        select(Department.id).where(Department.branch_id == branch_id).limit(1)
    )
    if has_departments or branch.employees_count:
        raise Conflict("branch.has_departments")
    await session.delete(branch)


# ── Bo'limlar ──


async def list_departments(session: AsyncSession) -> list[Department]:
    """Barcha bo'limlar (tekis ro'yxat). Frontend `parent_id` orqali daraxt quradi."""
    count = _employees_count(Employee.department_id, Department.id).label("cnt")
    rows = await session.execute(
        select(Department, count)
        .options(joinedload(Department.head))
        .order_by(Department.sort_order, Department.name_uz)
    )
    return [_with_count(d, c) for d, c in rows.unique().all()]


async def get_department(session: AsyncSession, department_id: int) -> Department:
    count = _employees_count(Employee.department_id, Department.id).label("cnt")
    row = (
        await session.execute(
            select(Department, count)
            .options(joinedload(Department.head))
            .where(Department.id == department_id)
            .execution_options(populate_existing=True)
        )
    ).first()
    if row is None:
        raise NotFound()
    return _with_count(*row)


async def _check_cycle(
    session: AsyncSession, department_id: int, new_parent_id: int | None
) -> None:
    """Bo'limni o'zining avlodiga ko'chirishni taqiqlaydi."""
    current = new_parent_id
    while current is not None:
        if current == department_id:
            raise BadRequest("department.cycle")
        current = await session.scalar(select(Department.parent_id).where(Department.id == current))


async def save_department(
    session: AsyncSession,
    data: DepartmentCreate | DepartmentUpdate,
    department_id: int | None = None,
) -> int:
    changes = data.model_dump(exclude_unset=department_id is not None)
    department = await get_department(session, department_id) if department_id else Department()
    await _ensure_code_free(session, Department, changes.get("code"), department_id)
    await _ensure_exists(session, Department, changes.get("parent_id"), "parent_id")
    await _ensure_exists(session, Branch, changes.get("branch_id"), "branch_id")
    await _ensure_employee(session, changes.get("head_employee_id"), "head_employee_id")
    if department_id and "parent_id" in changes:
        await _check_cycle(session, department_id, changes["parent_id"])
    apply_changes(department, changes, required=("name_uz",))
    if department_id is None:
        session.add(department)
    await session.flush()
    return department.id


async def delete_department(session: AsyncSession, department_id: int) -> None:
    department = await get_department(session, department_id)
    if await session.scalar(
        select(Department.id).where(Department.parent_id == department_id).limit(1)
    ):
        raise Conflict("department.has_children")
    if department.employees_count:
        raise Conflict("department.has_employees")
    await session.delete(department)


# ── Lavozimlar ──


async def list_positions(session: AsyncSession, department_id: int | None = None) -> list[Position]:
    count = _employees_count(Employee.position_id, Position.id).label("cnt")
    stmt = select(Position, count).order_by(Position.sort_order, Position.title_uz)
    if department_id is not None:
        stmt = stmt.where(Position.department_id == department_id)
    rows = await session.execute(stmt)
    return [_with_count(p, c) for p, c in rows.all()]


async def get_position(session: AsyncSession, position_id: int) -> Position:
    count = _employees_count(Employee.position_id, Position.id).label("cnt")
    row = (
        await session.execute(
            select(Position, count)
            .where(Position.id == position_id)
            .execution_options(populate_existing=True)
        )
    ).first()
    if row is None:
        raise NotFound()
    return _with_count(*row)


async def save_position(
    session: AsyncSession, data: PositionCreate | PositionUpdate, position_id: int | None = None
) -> int:
    changes = data.model_dump(exclude_unset=position_id is not None)
    position = await get_position(session, position_id) if position_id else Position()
    await _ensure_code_free(session, Position, changes.get("code"), position_id)
    await _ensure_exists(session, Department, changes.get("department_id"), "department_id")
    apply_changes(position, changes, required=("title_uz",))
    if position_id is None:
        session.add(position)
    await session.flush()
    return position.id


async def delete_position(session: AsyncSession, position_id: int) -> None:
    position = await get_position(session, position_id)
    if position.employees_count:
        raise Conflict("position.has_employees")
    await session.delete(position)
