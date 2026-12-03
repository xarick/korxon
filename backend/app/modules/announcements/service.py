"""E'lonlar: lenta, o'qilganlik, boshqarish va auditoriyaga bildirishnoma."""

from sqlalchemy import Select, and_, delete, exists, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.database import utcnow
from app.core.exceptions import NotFound
from app.core.permissions import Perm
from app.core.schemas import PageParams
from app.modules.access import audience
from app.modules.access.audience import AudienceContext
from app.modules.announcements.models import Announcement, AnnouncementRead
from app.modules.announcements.schemas import (
    AnnouncementCreate,
    AnnouncementOut,
    AnnouncementStats,
    AnnouncementUpdate,
)
from app.modules.notifications import service as notifications
from app.modules.notifications.models import Notification
from app.modules.users.models import User
from app.modules.users.schemas import UserMini


def _active():
    return or_(Announcement.expires_at.is_(None), Announcement.expires_at > utcnow())


def _is_read(user_id: int):
    return (
        exists()
        .where(
            AnnouncementRead.announcement_id == Announcement.id,
            AnnouncementRead.user_id == user_id,
        )
        .label("is_read")
    )


def feed_query(user: User, ctx: AudienceContext, manage: bool, q: str | None) -> Select:
    """Lenta: menga mo'ljallangan va muddati o'tmagan. `manage` — hammasi (boshqaruvchi uchun)."""
    stmt = select(Announcement, _is_read(user.id)).options(joinedload(Announcement.author))
    if not (manage and user.can(Perm.ANNOUNCEMENTS_MANAGE)):
        stmt = stmt.where(audience.visible_to(Announcement, ctx), _active())
    for word in (q or "").split()[:5]:
        stmt = stmt.where(
            or_(Announcement.title.ilike(f"%{word}%"), Announcement.body.ilike(f"%{word}%"))
        )
    return stmt.order_by(Announcement.is_pinned.desc(), Announcement.created_at.desc())


async def _out(
    session: AsyncSession, item: Announcement, is_read: bool, manager: bool
) -> AnnouncementOut:
    data = AnnouncementOut(
        id=item.id,
        title=item.title,
        body=item.body,
        is_pinned=item.is_pinned,
        is_important=item.is_important,
        expires_at=item.expires_at,
        is_expired=item.expires_at is not None and item.expires_at <= utcnow(),
        author=UserMini.model_validate(item.author) if item.author else None,
        created_at=item.created_at,
        updated_at=item.updated_at,
        is_read=is_read,
    )
    if manager:
        data.audience = await audience.read(session, item)
        data.read_count = await session.scalar(
            select(func.count()).where(AnnouncementRead.announcement_id == item.id)
        )
    return data


async def feed(
    session: AsyncSession, user: User, manage: bool, q: str | None, params: PageParams
) -> tuple[list[AnnouncementOut], int]:
    ctx = await AudienceContext.of(session, user)
    stmt = feed_query(user, ctx, manage, q)
    total = (
        await session.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    )
    offset = (params.page - 1) * params.page_size
    rows = await session.execute(stmt.offset(offset).limit(params.page_size))
    manager = user.can(Perm.ANNOUNCEMENTS_MANAGE)
    return [await _out(session, a, r, manager) for a, r in rows.all()], total


async def unread_count(session: AsyncSession, user: User) -> int:
    ctx = await AudienceContext.of(session, user)
    stmt = (
        select(func.count())
        .select_from(Announcement)
        .where(audience.visible_to(Announcement, ctx), _active(), ~_is_read(user.id))
    )
    return await session.scalar(stmt) or 0


async def get(session: AsyncSession, user: User, announcement_id: int) -> AnnouncementOut:
    item = await session.scalar(
        select(Announcement)
        .options(joinedload(Announcement.author))
        .where(Announcement.id == announcement_id)
        .execution_options(populate_existing=True)
    )
    manager = user.can(Perm.ANNOUNCEMENTS_MANAGE)
    if item is None:
        raise NotFound()
    if not manager:
        ctx = await AudienceContext.of(session, user)
        if not audience.matches(item, ctx) or (item.expires_at and item.expires_at <= utcnow()):
            raise NotFound()
    is_read = bool(
        await session.scalar(
            select(AnnouncementRead.user_id).where(
                and_(
                    AnnouncementRead.announcement_id == item.id,
                    AnnouncementRead.user_id == user.id,
                )
            )
        )
    )
    return await _out(session, item, is_read, manager)


async def mark_read(session: AsyncSession, user: User, announcement_id: int) -> None:
    await get(session, user, announcement_id)
    await session.execute(
        insert(AnnouncementRead)
        .values(announcement_id=announcement_id, user_id=user.id)
        .on_conflict_do_nothing()
    )


async def mark_all_read(session: AsyncSession, user: User) -> None:
    ctx = await AudienceContext.of(session, user)
    ids = await session.scalars(
        select(Announcement.id).where(
            audience.visible_to(Announcement, ctx), _active(), ~_is_read(user.id)
        )
    )
    values = [{"announcement_id": i, "user_id": user.id} for i in ids]
    if values:
        await session.execute(insert(AnnouncementRead).values(values).on_conflict_do_nothing())


async def create(
    session: AsyncSession, actor: User, data: AnnouncementCreate
) -> tuple[Announcement, list[Notification]]:
    item = Announcement(
        title=data.title,
        body=data.body,
        is_pinned=data.is_pinned,
        is_important=data.is_important,
        expires_at=data.expires_at,
        author_id=actor.id,
    )
    await audience.apply(session, item, data.audience)
    session.add(item)
    await session.flush()
    # Muallif o'z e'lonini o'qigan hisoblanadi
    session.add(AnnouncementRead(announcement_id=item.id, user_id=actor.id))
    recipients = [u for u in await audience.resolve_users(session, item) if u.id != actor.id]
    sent = await notifications.notify(
        session,
        recipients,
        "announcement_important" if item.is_important else "announcement_new",
        link=f"/announcements?open={item.id}",
        title=item.title,
        actor=actor.full_name,
    )
    return item, sent


async def update(session: AsyncSession, announcement_id: int, data: AnnouncementUpdate) -> None:
    item = await session.get(Announcement, announcement_id)
    if item is None:
        raise NotFound()
    changes = data.model_dump(exclude_unset=True)
    for field in ("title", "body", "is_pinned", "is_important"):
        if changes.get(field) is not None:
            setattr(item, field, changes[field])
    if "expires_at" in changes:
        item.expires_at = changes["expires_at"]
    if data.audience is not None:
        await audience.apply(session, item, data.audience)


async def remove(session: AsyncSession, announcement_id: int) -> None:
    item = await session.get(Announcement, announcement_id)
    if item is None:
        raise NotFound()
    await session.execute(
        delete(AnnouncementRead).where(AnnouncementRead.announcement_id == announcement_id)
    )
    await session.delete(item)


async def stats(session: AsyncSession, announcement_id: int) -> AnnouncementStats:
    item = await session.get(Announcement, announcement_id)
    if item is None:
        raise NotFound()
    users = await audience.resolve_users(session, item)
    read_ids = set(
        await session.scalars(
            select(AnnouncementRead.user_id).where(
                AnnouncementRead.announcement_id == announcement_id
            )
        )
    )
    not_read = sorted((u for u in users if u.id not in read_ids), key=lambda u: u.full_name)
    return AnnouncementStats(
        audience_count=len(users),
        read_count=len(read_ids & {u.id for u in users}),
        not_read=[UserMini.model_validate(u) for u in not_read[:300]],
    )
