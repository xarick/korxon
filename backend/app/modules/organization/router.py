"""Tashkilot, filiallar, bo'limlar va lavozimlar API."""

from fastapi import APIRouter, BackgroundTasks, File, Response, UploadFile
from pydantic import BaseModel

from app.core import images
from app.core.deps import CurrentUser, SessionDep, require
from app.core.exceptions import BadRequest
from app.core.modules import Module
from app.core.permissions import Perm
from app.modules.organization import service, toggles
from app.modules.organization.schemas import (
    BranchCreate,
    BranchRead,
    BranchUpdate,
    DepartmentCreate,
    DepartmentRead,
    DepartmentUpdate,
    OrganizationRead,
    OrganizationUpdate,
    PositionCreate,
    PositionRead,
    PositionUpdate,
)
from app.modules.users.models import User

router = APIRouter(tags=["organization"])

MANAGE = Perm.STRUCTURE_MANAGE


# ── Tashkilot ──


@router.get("/organization", response_model=OrganizationRead)
async def get_organization(session: SessionDep, _: CurrentUser):
    """Tashkilot ma'lumotlari."""
    return await service.get_organization(session) or OrganizationRead()


@router.put("/organization", response_model=OrganizationRead)
async def update_organization(
    data: OrganizationUpdate, session: SessionDep, _: User = require(Perm.ORGANIZATION_MANAGE)
):
    """Tashkilot ma'lumotlarini saqlash."""
    org = await service.update_organization(session, data)
    await session.commit()
    return org


@router.put("/organization/logo", response_model=OrganizationRead)
async def upload_logo(
    session: SessionDep,
    background: BackgroundTasks,
    file: UploadFile = File(...),
    _: User = require(Perm.ORGANIZATION_MANAGE),
):
    """Logotip yuklash (JPG, PNG, WebP)."""
    org = await service.get_organization(session)
    if org is None:
        raise BadRequest("attendance.no_organization")
    old, new = org.logo_url, await images.save(file)
    org.logo_url = new
    try:
        await session.commit()
    except BaseException:
        images.remove(new)
        raise
    background.add_task(images.remove, old)
    return org


@router.delete("/organization/logo", response_model=OrganizationRead)
async def delete_logo(
    session: SessionDep,
    background: BackgroundTasks,
    _: User = require(Perm.ORGANIZATION_MANAGE),
):
    """Logotipni o'chirish."""
    org = await service.get_organization(session)
    if org is None:
        raise BadRequest("attendance.no_organization")
    background.add_task(images.remove, org.logo_url)
    org.logo_url = None
    await session.commit()
    return org


class ModulesIn(BaseModel):
    enabled: set[Module]


@router.put("/organization/modules", status_code=204)
async def save_modules(
    data: ModulesIn, session: SessionDep, _: User = require(Perm.ORGANIZATION_MANAGE)
):
    """Modullarni yoqish va o'chirish. O'chirilganining ma'lumotlari saqlanib qoladi."""
    await toggles.save(session, data.enabled)
    await session.commit()
    return Response(status_code=204)


# ── Filiallar ──


@router.get("/branches", response_model=list[BranchRead])
async def list_branches(session: SessionDep, _: CurrentUser):
    return await service.list_branches(session)


@router.post("/branches", response_model=BranchRead, status_code=201)
async def create_branch(data: BranchCreate, session: SessionDep, _: User = require(MANAGE)):
    branch_id = await service.save_branch(session, data)
    await session.commit()
    return await service.get_branch(session, branch_id)


@router.patch("/branches/{branch_id}", response_model=BranchRead)
async def update_branch(
    branch_id: int, data: BranchUpdate, session: SessionDep, _: User = require(MANAGE)
):
    await service.save_branch(session, data, branch_id)
    await session.commit()
    return await service.get_branch(session, branch_id)


@router.delete("/branches/{branch_id}", status_code=204)
async def delete_branch(branch_id: int, session: SessionDep, _: User = require(MANAGE)):
    await service.delete_branch(session, branch_id)
    await session.commit()
    return Response(status_code=204)


# ── Bo'limlar ──


@router.get("/departments", response_model=list[DepartmentRead])
async def list_departments(session: SessionDep, _: CurrentUser):
    """Barcha bo'limlar tekis ro'yxatda (daraxtni `parent_id` orqali qurish mumkin)."""
    return await service.list_departments(session)


@router.post("/departments", response_model=DepartmentRead, status_code=201)
async def create_department(data: DepartmentCreate, session: SessionDep, _: User = require(MANAGE)):
    department_id = await service.save_department(session, data)
    await session.commit()
    return await service.get_department(session, department_id)


@router.get("/departments/{department_id}", response_model=DepartmentRead)
async def get_department(department_id: int, session: SessionDep, _: CurrentUser):
    return await service.get_department(session, department_id)


@router.patch("/departments/{department_id}", response_model=DepartmentRead)
async def update_department(
    department_id: int, data: DepartmentUpdate, session: SessionDep, _: User = require(MANAGE)
):
    await service.save_department(session, data, department_id)
    await session.commit()
    return await service.get_department(session, department_id)


@router.delete("/departments/{department_id}", status_code=204)
async def delete_department(department_id: int, session: SessionDep, _: User = require(MANAGE)):
    await service.delete_department(session, department_id)
    await session.commit()
    return Response(status_code=204)


# ── Lavozimlar ──


@router.get("/positions", response_model=list[PositionRead])
async def list_positions(session: SessionDep, _: CurrentUser, department_id: int | None = None):
    return await service.list_positions(session, department_id)


@router.post("/positions", response_model=PositionRead, status_code=201)
async def create_position(data: PositionCreate, session: SessionDep, _: User = require(MANAGE)):
    position_id = await service.save_position(session, data)
    await session.commit()
    return await service.get_position(session, position_id)


@router.patch("/positions/{position_id}", response_model=PositionRead)
async def update_position(
    position_id: int, data: PositionUpdate, session: SessionDep, _: User = require(MANAGE)
):
    await service.save_position(session, data, position_id)
    await session.commit()
    return await service.get_position(session, position_id)


@router.delete("/positions/{position_id}", status_code=204)
async def delete_position(position_id: int, session: SessionDep, _: User = require(MANAGE)):
    await service.delete_position(session, position_id)
    await session.commit()
    return Response(status_code=204)
