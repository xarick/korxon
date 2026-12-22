"""Bildirishnoma yaratish va yetkazish.

Boshqa modullardan foydalanish:

    created = await notify(session, users, "import_done", link="/employees", created=10)
    await session.commit()
    schedule_delivery(background_tasks, created)

Matnlar `app/core/i18n.py` dagi `notify.<kod>.title` / `notify.<kod>.message` kalitlaridan,
har bir foydalanuvchining o'z tilida olinadi.
"""

import asyncio
from collections.abc import Sequence
from datetime import timedelta

from fastapi import BackgroundTasks
from sqlalchemy import event, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import SessionLocal, utcnow
from app.core.exceptions import BadRequest, NotFound
from app.core.i18n import t
from app.core.security import generate_token
from app.modules.notifications import email, telegram
from app.modules.notifications.models import Notification
from app.modules.organization.models import Organization
from app.modules.users.models import User

LINK_CODE_TTL = timedelta(minutes=15)


async def notify(
    session: AsyncSession,
    users: Sequence[User],
    code: str,
    *,
    link: str | None = None,
    action: str | None = None,
    **params: object,
) -> list[Notification]:
    """Foydalanuvchilarga bildirishnoma yaratadi (commit chaqiruvchi tomonda).

    `action` — Telegram xabaridagi amal tugmalari (`telegram.action_buttons` ga qarang).
    """
    items = [
        Notification(
            user_id=user.id,
            type=code,
            title=t(f"notify.{code}.title", user.language, **params)[:255],
            message=t(f"notify.{code}.message", user.language, **params),
            link=link,
            action=action,
        )
        for user in users
        if user.is_active
    ]
    session.add_all(items)
    await session.flush()
    return items


def _delivery_enabled() -> bool:
    return settings.telegram_enabled or settings.email_enabled


def schedule_delivery(background: BackgroundTasks, items: Sequence[Notification]) -> None:
    """Javob qaytgandan keyin Telegram va emailga yuborishni rejalashtiradi."""
    if _delivery_enabled() and items:
        background.add_task(deliver, [n.id for n in items])


_tasks: set[asyncio.Task] = set()


def deliver_after_commit(session: AsyncSession, items: Sequence[Notification]) -> None:
    """Sessiya commit bo'lgach Telegram va emailga yuboradi.

    `BackgroundTasks` bo'lmagan joylar uchun (fon vazifasi, ichki funksiya).
    Commit bo'lmasa — hech narsa yuborilmaydi.
    """
    if not _delivery_enabled() or not items:
        return
    ids = [n.id for n in items]

    def _send(_session) -> None:
        task = asyncio.get_running_loop().create_task(deliver(ids))
        _tasks.add(task)
        task.add_done_callback(_tasks.discard)

    event.listen(session.sync_session, "after_commit", _send, once=True)


async def deliver(notification_ids: list[int]) -> None:
    """Bildirishnomalarni barcha sozlangan kanallarga yuboradi."""
    if settings.telegram_enabled:
        await deliver_telegram(notification_ids)
    if settings.email_enabled:
        await deliver_email(notification_ids)


async def deliver_email(notification_ids: list[int]) -> None:
    """Bildirishnomalarni emailga yuboradi (alohida sessiyada, bitta SMTP ulanish bilan)."""
    async with SessionLocal() as session:
        org_name = await session.scalar(
            select(func.coalesce(Organization.short_name, Organization.name_uz)).limit(1)
        )
        rows = (
            await session.execute(
                select(Notification, User)
                .join(User, User.id == Notification.user_id)
                .where(
                    Notification.id.in_(notification_ids),
                    Notification.email_sent_at.is_(None),
                    User.email.is_not(None),
                    User.email_notifications.is_(True),
                    User.is_active.is_(True),
                )
            )
        ).all()
        if not rows:
            return
        messages = [
            email.build_message(
                user.email,
                notification.title,
                notification.message,
                notification.link,
                t("bot.open_portal", user.language),
                org_name or settings.app_name,
            )
            for notification, user in rows
        ]
        results = await email.send_all(messages)
        for (notification, _user), sent in zip(rows, results, strict=True):
            if sent:
                notification.email_sent_at = utcnow()
        await session.commit()


async def deliver_telegram(notification_ids: list[int]) -> None:
    """Bildirishnomalarni Telegram'ga yuboradi (alohida sessiyada)."""
    async with SessionLocal() as session:
        rows = await session.execute(
            select(Notification, User)
            .join(User, User.id == Notification.user_id)
            .where(Notification.id.in_(notification_ids), User.telegram_chat_id.is_not(None))
        )
        for notification, user in rows.all():
            sent = await telegram.send_message(
                user.telegram_chat_id,
                notification.title,
                notification.message,
                notification.link,
                button_text=t("bot.open_portal", user.language),
                actions=telegram.action_buttons(notification.action, user.language),
            )
            if sent:
                notification.telegram_sent_at = utcnow()
        await session.commit()


def list_query(user: User, unread_only: bool):
    """Foydalanuvchi bildirishnomalari."""
    stmt = (
        select(Notification)
        .where(Notification.user_id == user.id)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
    )
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    return stmt


async def unread_count(session: AsyncSession, user: User) -> int:
    """O'qilmaganlar soni."""
    count = await session.scalar(
        select(func.count())
        .select_from(Notification)
        .where(Notification.user_id == user.id, Notification.is_read.is_(False))
    )
    return count or 0


async def mark_read(session: AsyncSession, user: User, notification_id: int) -> None:
    """Bitta bildirishnomani o'qilgan qiladi."""
    notification = await session.get(Notification, notification_id)
    if notification is None or notification.user_id != user.id:
        raise NotFound()
    if not notification.is_read:
        notification.is_read = True
        notification.read_at = utcnow()


async def mark_all_read(session: AsyncSession, user: User) -> None:
    """Barchasini o'qilgan qiladi."""
    await session.execute(
        update(Notification)
        .where(Notification.user_id == user.id, Notification.is_read.is_(False))
        .values(is_read=True, read_at=utcnow())
    )


def create_link_code(user: User) -> str:
    """Telegram'ni ulash uchun bir martalik kod yaratadi va deep-link qaytaradi."""
    if not settings.telegram_enabled or not settings.telegram_bot_username:
        raise BadRequest("telegram.disabled")
    code = generate_token(24)
    user.telegram_link_code = code
    user.telegram_link_expires_at = utcnow() + LINK_CODE_TTL
    return f"https://t.me/{settings.telegram_bot_username.lstrip('@')}?start={code}"


async def link_chat(
    session: AsyncSession, code: str, chat_id: int, username: str | None
) -> User | None:
    """Bot /start <kod> olganda: kodni tekshirib, chat'ni hisobga bog'laydi."""
    user = await session.scalar(select(User).where(User.telegram_link_code == code))
    if (
        user is None
        or not user.is_active
        or user.telegram_link_expires_at is None
        or user.telegram_link_expires_at < utcnow()
    ):
        return None
    # Bu chat boshqa hisobga ulangan bo'lsa, u yerdan uziladi
    await session.execute(
        update(User)
        .where(User.telegram_chat_id == chat_id, User.id != user.id)
        .values(telegram_chat_id=None, telegram_username=None)
    )
    user.telegram_chat_id = chat_id
    user.telegram_username = username
    user.telegram_link_code = None
    user.telegram_link_expires_at = None
    return user


def unlink(user: User) -> None:
    """Telegram'ni hisobdan uzadi."""
    user.telegram_chat_id = None
    user.telegram_username = None
    user.telegram_link_code = None
    user.telegram_link_expires_at = None
