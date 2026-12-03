"""E'lonlar API."""

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Response

from app.core.deps import CurrentUser, SessionDep, require
from app.core.permissions import Perm
from app.core.schemas import Page, PageParams, make_page
from app.modules.announcements import service
from app.modules.announcements.schemas import (
    AnnouncementCreate,
    AnnouncementOut,
    AnnouncementStats,
    AnnouncementUpdate,
    UnreadCount,
)
from app.modules.attachments import service as attachments
from app.modules.attachments.models import OwnerType
from app.modules.notifications import service as notifications
from app.modules.users.models import User

router = APIRouter(prefix="/announcements", tags=["announcements"])

MANAGE = require(Perm.ANNOUNCEMENTS_MANAGE)


@router.get("", response_model=Page[AnnouncementOut])
async def feed(
    user: CurrentUser,
    session: SessionDep,
    params: PageParams = Depends(),
    q: str | None = Query(None, max_length=100),
    manage: bool = False,
):
    """E'lonlar lentasi: mahkamlanganlar birinchi. `manage=true` — barchasi (boshqaruvchi)."""
    items, total = await service.feed(session, user, manage, q, params)
    return make_page(items, total, params)


@router.get("/unread-count", response_model=UnreadCount)
async def unread_count(user: CurrentUser, session: SessionDep):
    """O'qilmagan e'lonlar soni."""
    return {"count": await service.unread_count(session, user)}


@router.post("/read-all", status_code=204)
async def read_all(user: CurrentUser, session: SessionDep):
    """Hammasini o'qilgan deb belgilash."""
    await service.mark_all_read(session, user)
    await session.commit()
    return Response(status_code=204)


@router.post("", response_model=AnnouncementOut, status_code=201)
async def create(
    data: AnnouncementCreate,
    session: SessionDep,
    background: BackgroundTasks,
    actor: User = MANAGE,
):
    """Yangi e'lon. Auditoriyaga bildirishnoma (portal + Telegram) yuboriladi."""
    item, sent = await service.create(session, actor, data)
    await session.commit()
    notifications.schedule_delivery(background, sent)
    return await service.get(session, actor, item.id)


@router.get("/{announcement_id}", response_model=AnnouncementOut)
async def get(announcement_id: int, user: CurrentUser, session: SessionDep):
    """Bitta e'lon."""
    return await service.get(session, user, announcement_id)


@router.post("/{announcement_id}/read", status_code=204)
async def mark_read(announcement_id: int, user: CurrentUser, session: SessionDep):
    """O'qildi deb belgilash."""
    await service.mark_read(session, user, announcement_id)
    await session.commit()
    return Response(status_code=204)


@router.patch("/{announcement_id}", response_model=AnnouncementOut)
async def update(
    announcement_id: int, data: AnnouncementUpdate, session: SessionDep, actor: User = MANAGE
):
    """E'lonni tahrirlash."""
    await service.update(session, announcement_id, data)
    await session.commit()
    return await service.get(session, actor, announcement_id)


@router.delete("/{announcement_id}", status_code=204)
async def delete(
    announcement_id: int, session: SessionDep, background: BackgroundTasks, _: User = MANAGE
):
    """E'lonni o'chirish (biriktirilgan fayllari bilan)."""
    await service.remove(session, announcement_id)
    files = await attachments.delete_for_owner(session, OwnerType.ANNOUNCEMENT, announcement_id)
    await session.commit()
    background.add_task(attachments.remove_files, files)
    return Response(status_code=204)


@router.get("/{announcement_id}/stats", response_model=AnnouncementStats)
async def stats(announcement_id: int, session: SessionDep, _: User = MANAGE):
    """Auditoriya, nechta odam o'qigani va kim hali o'qimagani."""
    return await service.stats(session, announcement_id)
