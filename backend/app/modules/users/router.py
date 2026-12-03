"""Foydalanuvchilar API (boshqarish — `users.manage`, ro'yxatdan tanlash — hamma uchun)."""

from fastapi import APIRouter, BackgroundTasks, Depends, Query

from app.core.deps import CurrentUser, SessionDep, require
from app.core.permissions import Perm
from app.core.schemas import Page, PageParams, make_page, paginate
from app.modules.notifications import service as notifications
from app.modules.users import service
from app.modules.users.models import User
from app.modules.users.schemas import DirectoryEntry, UserCreate, UserRead, UserUpdate

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=Page[UserRead])
async def list_users(
    session: SessionDep,
    params: PageParams = Depends(),
    q: str | None = None,
    role: str | None = None,
    is_active: bool | None = None,
    _: User = require(Perm.USERS_MANAGE),
):
    """Foydalanuvchilar ro'yxati."""
    items, total = await paginate(session, service.list_query(q, role, is_active), params)
    return make_page(items, total, params)


@router.get("/directory", response_model=list[DirectoryEntry])
async def user_directory(
    session: SessionDep,
    _: CurrentUser,
    q: str | None = Query(None, max_length=100),
    limit: int = Query(20, ge=1, le=100),
):
    """Faol foydalanuvchilarni qidirish (vazifa ijrochisi va h.k. tanlash uchun)."""
    return await service.directory(session, q, limit)


@router.post("", response_model=UserRead, status_code=201)
async def create_user(
    data: UserCreate,
    session: SessionDep,
    background: BackgroundTasks,
    actor: User = require(Perm.USERS_MANAGE),
):
    """Yangi hisob yaratish."""
    user = await service.create_user(session, actor, data)
    created = await notifications.notify(session, [user], "account_created", link="/profile")
    await session.commit()
    notifications.schedule_delivery(background, created)
    return await service.get_user(session, user.id)


@router.get("/{user_id}", response_model=UserRead)
async def get_user(user_id: int, session: SessionDep, _: User = require(Perm.USERS_MANAGE)):
    """Hisob ma'lumotlari."""
    return await service.get_user(session, user_id)


@router.patch("/{user_id}", response_model=UserRead)
async def update_user(
    user_id: int,
    data: UserUpdate,
    session: SessionDep,
    actor: User = require(Perm.USERS_MANAGE),
):
    """Hisobni tahrirlash (rol, holat, parolni tiklash, xodimga bog'lash)."""
    await service.update_user(session, actor, user_id, data)
    await session.commit()
    return await service.get_user(session, user_id)
