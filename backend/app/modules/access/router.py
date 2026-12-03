"""RBAC API: ruxsatlar katalogi, rollar, guruhlar, foydalanuvchining shaxsiy ruxsatlari."""

from fastapi import APIRouter, Response

from app.core.deps import SessionDep, require, require_any
from app.core.permissions import Perm
from app.modules.access import service
from app.modules.access.schemas import (
    GroupCreate,
    GroupDetail,
    GroupRead,
    GroupUpdate,
    PermissionGroup,
    RoleCreate,
    RoleRead,
    RoleUpdate,
    UserAccess,
    UserAccessUpdate,
)
from app.modules.users.models import User

router = APIRouter(prefix="/access", tags=["access"])

MANAGE = require(Perm.ACCESS_MANAGE)
# Rollar va guruhlar ro'yxati auditoriya tanlash (e'lon, so'rovnoma) va rol berish uchun ham kerak
READ = require_any(
    Perm.ACCESS_MANAGE,
    Perm.USERS_MANAGE,
    Perm.ANNOUNCEMENTS_MANAGE,
    Perm.SURVEYS_MANAGE,
)


@router.get("/permissions", response_model=list[PermissionGroup])
async def permissions(_: User = MANAGE):
    """Barcha ruxsatlar, bo'limlar bo'yicha guruhlangan."""
    return service.catalog()


@router.get("/roles", response_model=list[RoleRead])
async def list_roles(session: SessionDep, _: User = READ):
    """Rollar (foydalanuvchiga rol tanlash uchun ham)."""
    return await service.list_roles(session)


async def _role(session: SessionDep, role_id: int) -> RoleRead:
    return next(r for r in await service.list_roles(session) if r.id == role_id)


@router.post("/roles", response_model=RoleRead, status_code=201)
async def create_role(data: RoleCreate, session: SessionDep, actor: User = MANAGE):
    """Yangi rol."""
    role = await service.create_role(session, actor, data)
    await session.commit()
    return await _role(session, role.id)


@router.patch("/roles/{role_id}", response_model=RoleRead)
async def update_role(role_id: int, data: RoleUpdate, session: SessionDep, actor: User = MANAGE):
    """Rol nomi va ruxsatlari."""
    await service.update_role(session, actor, role_id, data)
    await session.commit()
    return await _role(session, role_id)


@router.delete("/roles/{role_id}", status_code=204)
async def delete_role(role_id: int, session: SessionDep, _: User = MANAGE):
    """Rolni o'chirish (tizim rollari va foydalanuvchisi bor rollar o'chmaydi)."""
    await service.delete_role(session, role_id)
    await session.commit()
    return Response(status_code=204)


@router.get("/groups", response_model=list[GroupRead])
async def list_groups(session: SessionDep, _: User = READ):
    """Guruhlar."""
    return await service.list_groups(session)


@router.post("/groups", response_model=GroupDetail, status_code=201)
async def create_group(data: GroupCreate, session: SessionDep, actor: User = MANAGE):
    """Yangi guruh (a'zolari bilan)."""
    group = await service.create_group(session, actor, data)
    await session.commit()
    return await service.group_detail(session, group.id)


@router.get("/groups/{group_id}", response_model=GroupDetail)
async def get_group(group_id: int, session: SessionDep, _: User = MANAGE):
    """Guruh va a'zolari."""
    return await service.group_detail(session, group_id)


@router.patch("/groups/{group_id}", response_model=GroupDetail)
async def update_group(group_id: int, data: GroupUpdate, session: SessionDep, actor: User = MANAGE):
    """Guruhni tahrirlash. `user_ids` berilsa, a'zolar ro'yxati to'liq almashtiriladi."""
    await service.update_group(session, actor, group_id, data)
    await session.commit()
    return await service.group_detail(session, group_id)


@router.delete("/groups/{group_id}", status_code=204)
async def delete_group(group_id: int, session: SessionDep, actor: User = MANAGE):
    """Guruhni o'chirish."""
    await service.delete_group(session, actor, group_id)
    await session.commit()
    return Response(status_code=204)


@router.get("/users/{user_id}", response_model=UserAccess)
async def get_user_access(user_id: int, session: SessionDep, _: User = MANAGE):
    """Foydalanuvchi ruxsatlari: rol, guruhlar, shaxsiy ruxsat/taqiqlar va natija."""
    return await service.user_access(session, user_id)


@router.put("/users/{user_id}", response_model=UserAccess)
async def update_user_access(
    user_id: int, data: UserAccessUpdate, session: SessionDep, actor: User = MANAGE
):
    """Guruhlar va shaxsiy ruxsatlarni o'rnatish (berilgan ro'yxat to'liq almashtiriladi)."""
    await service.update_user_access(session, actor, user_id, data)
    await session.commit()
    return await service.user_access(session, user_id)
