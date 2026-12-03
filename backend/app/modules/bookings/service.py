"""Bron qilish logikasi: resurslar, to'qnashuvni tekshirish, bekor qilish."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.database import utcnow
from app.core.exceptions import BadRequest, Conflict, NotFound
from app.core.permissions import Perm
from app.modules.bookings.models import Booking, BookingResource, ResourceKind
from app.modules.bookings.schemas import BookingIn, BookingRead, MyBooking, ResourceIn
from app.modules.notifications import service as notifications
from app.modules.notifications.models import Notification
from app.modules.organization.models import Organization
from app.modules.users.models import User

MAX_DURATION = timedelta(days=31)
MAX_RANGE = timedelta(days=62)  # bitta so'rovda ko'rsatiladigan oraliq
# O'tgan vaqtga bron qilib bo'lmaydi (soat farqi va sekin internet uchun ozgina zaxira)
PAST_TOLERANCE = timedelta(minutes=10)
KIND_ORDER = {ResourceKind.ROOM: 0, ResourceKind.VEHICLE: 1, ResourceKind.EQUIPMENT: 2}


# ── Resurslar ──


async def list_resources(session: AsyncSession, include_inactive: bool) -> list[BookingResource]:
    # Avval xonalar, keyin transport va jihozlar
    kind_order = case(KIND_ORDER, value=BookingResource.kind, else_=len(KIND_ORDER))
    stmt = select(BookingResource).order_by(kind_order, BookingResource.name)
    if not include_inactive:
        stmt = stmt.where(BookingResource.is_active.is_(True))
    return list(await session.scalars(stmt))


async def _resource(session: AsyncSession, resource_id: int, lock: bool = False) -> BookingResource:
    stmt = select(BookingResource).where(BookingResource.id == resource_id)
    if lock:
        stmt = stmt.with_for_update()
    resource = await session.scalar(stmt)
    if resource is None:
        raise NotFound()
    return resource


async def save_resource(
    session: AsyncSession, data: ResourceIn, resource_id: int | None = None
) -> BookingResource:
    resource = await _resource(session, resource_id) if resource_id else BookingResource()
    for field, value in data.model_dump().items():
        setattr(resource, field, value)
    session.add(resource)
    await session.flush()
    return resource


async def delete_resource(session: AsyncSession, resource_id: int) -> None:
    """Bronlari bo'lgan resurs o'chirilmaydi — uni faolsizlantirish kerak (tarix saqlanadi)."""
    resource = await _resource(session, resource_id)
    if await session.scalar(select(Booking.id).where(Booking.resource_id == resource.id)):
        raise BadRequest("booking.resource_in_use")
    await session.delete(resource)


# ── Bronlar ──


def serialize(booking: Booking, user: User) -> BookingRead:
    data = BookingRead.model_validate(booking)
    data.can_cancel = can_cancel(booking, user)
    return data


def can_cancel(booking: Booking, user: User) -> bool:
    if booking.end_at <= utcnow():
        return False  # o'tib ketgan bron — tarix
    return booking.user_id == user.id or user.can(Perm.BOOKINGS_MANAGE)


async def list_bookings(
    session: AsyncSession,
    user: User,
    start: datetime,
    end: datetime,
    resource_id: int | None = None,
) -> list[BookingRead]:
    if end <= start or end - start > MAX_RANGE:
        raise BadRequest("booking.invalid_range")
    stmt = (
        select(Booking)
        .options(joinedload(Booking.user))
        .where(Booking.start_at < end, Booking.end_at > start)
        .order_by(Booking.start_at)
    )
    if resource_id:
        stmt = stmt.where(Booking.resource_id == resource_id)
    return [serialize(b, user) for b in await session.scalars(stmt.limit(2000))]


async def my_bookings(session: AsyncSession, user: User) -> list[MyBooking]:
    rows = await session.scalars(
        select(Booking)
        .options(joinedload(Booking.user), joinedload(Booking.resource))
        .where(Booking.user_id == user.id, Booking.end_at > utcnow())
        .order_by(Booking.start_at)
        .limit(100)
    )
    return [
        MyBooking(**serialize(b, user).model_dump(), resource=b.resource)  # type: ignore[arg-type]
        for b in rows
    ]


async def create_booking(session: AsyncSession, user: User, data: BookingIn) -> Booking:
    start, end = data.start_at, data.end_at
    if start.tzinfo is None or end.tzinfo is None:
        raise BadRequest("booking.timezone_required")
    if end <= start:
        raise BadRequest("booking.invalid_period")
    if end - start > MAX_DURATION:
        raise BadRequest("booking.too_long", days=MAX_DURATION.days)
    if start < utcnow() - PAST_TOLERANCE:
        raise BadRequest("booking.in_past")
    # Resurs qulflanadi: shu resursga parallel bron so'rovlari navbat bilan tekshiriladi
    resource = await _resource(session, data.resource_id, lock=True)
    if not resource.is_active:
        raise BadRequest("booking.resource_inactive")
    clash = await session.scalar(
        select(Booking)
        .options(joinedload(Booking.user))
        .where(Booking.resource_id == resource.id, Booking.start_at < end, Booking.end_at > start)
        .limit(1)
    )
    if clash:
        tz = await _org_timezone(session)
        start_local, end_local = clash.start_at.astimezone(tz), clash.end_at.astimezone(tz)
        end_fmt = "%H:%M" if start_local.date() == end_local.date() else "%d.%m.%Y %H:%M"
        raise Conflict(
            "booking.overlap",
            who=clash.user.full_name if clash.user else "—",
            period=f"{start_local:%d.%m.%Y %H:%M}–{end_local.strftime(end_fmt)}",
        )
    booking = Booking(
        resource_id=resource.id,
        user_id=user.id,
        title=data.title,
        note=data.note,
        start_at=start,
        end_at=end,
    )
    session.add(booking)
    await session.flush()
    return booking


async def _org_timezone(session: AsyncSession) -> ZoneInfo:
    name = await session.scalar(select(Organization.timezone).limit(1))
    try:
        return ZoneInfo(name or "Asia/Tashkent")
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("Asia/Tashkent")


async def cancel_booking(session: AsyncSession, user: User, booking_id: int) -> list[Notification]:
    """Egasi yoki `bookings.manage` bekor qiladi. Boshqa birov bekor qilsa — egasiga xabar."""
    booking = await session.scalar(
        select(Booking)
        .options(joinedload(Booking.user), joinedload(Booking.resource))
        .where(Booking.id == booking_id)
    )
    if booking is None:
        raise NotFound()
    if not can_cancel(booking, user):
        raise BadRequest("booking.cannot_cancel")
    owner = booking.user
    sent: list[Notification] = []
    if owner and owner.id != user.id:
        sent = await notifications.notify(
            session,
            [owner],
            "booking_cancelled",
            link="/bookings",
            resource=booking.resource.name,
            title=booking.title,
            actor=user.full_name,
        )
    await session.delete(booking)
    return sent


async def upcoming_count(session: AsyncSession, user: User) -> int:
    count = await session.scalar(
        select(func.count())
        .select_from(Booking)
        .where(Booking.user_id == user.id, Booking.end_at > utcnow())
    )
    return count or 0
