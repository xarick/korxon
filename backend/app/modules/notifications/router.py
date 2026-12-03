"""Bildirishnomalar va Telegram ulash API."""

from fastapi import APIRouter, BackgroundTasks, Depends, Response

from app.core.deps import CurrentUser, SessionDep
from app.core.schemas import Page, PageParams, make_page, paginate
from app.modules.notifications import service
from app.modules.notifications.schemas import NotificationRead, TelegramLink, UnreadCount

router = APIRouter(prefix="/notifications", tags=["notifications"])
telegram_router = APIRouter(prefix="/telegram", tags=["telegram"])


@router.get("", response_model=Page[NotificationRead])
async def my_notifications(
    user: CurrentUser,
    session: SessionDep,
    params: PageParams = Depends(),
    unread_only: bool = False,
):
    """Mening bildirishnomalarim."""
    items, total = await paginate(session, service.list_query(user, unread_only), params)
    return make_page(items, total, params)


@router.get("/unread-count", response_model=UnreadCount)
async def unread_count(user: CurrentUser, session: SessionDep):
    """O'qilmaganlar soni (header'dagi belgi uchun)."""
    return {"count": await service.unread_count(session, user)}


@router.post("/{notification_id}/read", status_code=204)
async def mark_read(notification_id: int, user: CurrentUser, session: SessionDep):
    """O'qilgan deb belgilash."""
    await service.mark_read(session, user, notification_id)
    await session.commit()
    return Response(status_code=204)


@router.post("/read-all", status_code=204)
async def mark_all_read(user: CurrentUser, session: SessionDep):
    """Hammasini o'qilgan deb belgilash."""
    await service.mark_all_read(session, user)
    await session.commit()
    return Response(status_code=204)


@router.post("/test", response_model=NotificationRead, status_code=201)
async def send_test(user: CurrentUser, session: SessionDep, background: BackgroundTasks):
    """O'zimga sinov bildirishnomasi (Telegram ulanganini tekshirish uchun)."""
    [item] = await service.notify(session, [user], "test", link="/profile")
    await session.commit()
    service.schedule_delivery(background, [item])
    return item


@telegram_router.post("/link", response_model=TelegramLink)
async def create_link(user: CurrentUser, session: SessionDep):
    """Telegram botni ulash uchun bir martalik havola."""
    url = service.create_link_code(user)
    await session.commit()
    return {"url": url, "expires_in": int(service.LINK_CODE_TTL.total_seconds())}


@telegram_router.delete("/link", status_code=204)
async def unlink(user: CurrentUser, session: SessionDep):
    """Telegram'ni uzish."""
    service.unlink(user)
    await session.commit()
    return Response(status_code=204)
