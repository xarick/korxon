"""Aktivlar va inventar API."""

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Response

from app.core.deps import CurrentUser, SessionDep, require
from app.core.permissions import Perm
from app.core.schemas import Page, PageParams
from app.modules.assets import service
from app.modules.assets.models import AssetCategory, AssetStatus
from app.modules.assets.schemas import (
    AssetCreate,
    AssetDetail,
    AssetRead,
    AssetSummary,
    AssetUpdate,
    AssignIn,
    Label,
    LabelsIn,
    StatusIn,
)
from app.modules.notifications import service as notifications
from app.modules.users.models import User

router = APIRouter(prefix="/assets", tags=["assets"])

Manager = require(Perm.ASSETS_MANAGE)


@router.get("", response_model=Page[AssetRead])
async def list_assets(
    session: SessionDep,
    _: User = Manager,
    params: PageParams = Depends(),
    q: str | None = Query(None, max_length=100),
    category: AssetCategory | None = None,
    status: AssetStatus | None = None,
    holder_id: int | None = None,
    department_id: int | None = None,
):
    """Barcha aktivlar (qidiruv: nomi, inventar va seriya raqami, egasi)."""
    return await service.list_assets(
        session,
        params,
        q=q,
        category=category,
        status=status,
        holder_id=holder_id,
        department_id=department_id,
    )


@router.get("/my", response_model=list[AssetRead])
async def my_assets(user: CurrentUser, session: SessionDep):
    """Menga berilgan jihozlar."""
    return await service.my_assets(session, user)


@router.get("/summary", response_model=AssetSummary)
async def summary(session: SessionDep, _: User = Manager):
    return await service.summary(session)


@router.post("/labels", response_model=list[Label])
async def labels(data: LabelsIn, session: SessionDep, _: User = Manager):
    """Chop etish uchun QR yorliqlar (QR — aktiv sahifasiga havola)."""
    return await service.labels(session, data.ids)


@router.post("", response_model=AssetDetail, status_code=201)
async def create_asset(
    data: AssetCreate, session: SessionDep, background: BackgroundTasks, user: User = Manager
):
    asset, sent = await service.create_asset(session, user, data)
    await session.commit()
    notifications.schedule_delivery(background, sent)
    return await service.get_detail(session, user, asset.id, manage=True)


@router.get("/{asset_id}", response_model=AssetDetail)
async def get_asset(asset_id: int, user: CurrentUser, session: SessionDep):
    """Aktiv kartasi (QR kod shu sahifaga olib keladi)."""
    return await service.get_detail(session, user, asset_id, manage=user.can(Perm.ASSETS_MANAGE))


@router.patch("/{asset_id}", response_model=AssetDetail)
async def update_asset(asset_id: int, data: AssetUpdate, session: SessionDep, user: User = Manager):
    await service.update_asset(session, asset_id, data)
    await session.commit()
    return await service.get_detail(session, user, asset_id, manage=True)


@router.delete("/{asset_id}", status_code=204)
async def delete_asset(asset_id: int, session: SessionDep, _: User = Manager):
    await service.delete_asset(session, asset_id)
    await session.commit()
    return Response(status_code=204)


@router.post("/{asset_id}/assign", response_model=AssetDetail)
async def assign(
    asset_id: int,
    data: AssignIn,
    session: SessionDep,
    background: BackgroundTasks,
    user: User = Manager,
):
    """Xodimga berish yoki boshqa xodimga o'tkazish. Xodimga bildirishnoma boradi."""
    sent = await service.assign(session, user, asset_id, data.employee_id, data.note)
    await session.commit()
    notifications.schedule_delivery(background, sent)
    return await service.get_detail(session, user, asset_id, manage=True)


@router.post("/{asset_id}/status", response_model=AssetDetail)
async def change_status(asset_id: int, data: StatusIn, session: SessionDep, user: User = Manager):
    """Omborga qaytarish, ta'mirga yuborish, yo'qolgan yoki hisobdan chiqarilgan deb belgilash."""
    await service.change_status(session, user, asset_id, data.status, data.note)
    await session.commit()
    return await service.get_detail(session, user, asset_id, manage=True)
