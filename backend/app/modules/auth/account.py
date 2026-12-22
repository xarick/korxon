"""Hisob xavfsizligi: parolni tiklash, ikki bosqichli kirish (2FA) va faol sessiyalar."""

import logging
from datetime import datetime, timedelta

import segno
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import totp
from app.core.config import settings
from app.core.database import SessionLocal, utcnow
from app.core.exceptions import BadRequest, NotFound, Unauthorized
from app.core.i18n import t
from app.core.security import (
    generate_token,
    hash_password,
    hash_token,
    readable_secret,
    verify_password,
)
from app.modules.auth.models import PasswordReset, RefreshToken
from app.modules.auth.schemas import SessionRead, TotpSetup
from app.modules.auth.service import find_by_login, revoke_all
from app.modules.notifications import email, telegram
from app.modules.organization.models import Organization
from app.modules.users.models import User

logger = logging.getLogger(__name__)

RESET_TTL = timedelta(minutes=30)
RECOVERY_CODES = 10


async def _org_name(session: AsyncSession) -> str:
    name = await session.scalar(
        select(func.coalesce(Organization.short_name, Organization.name_uz)).limit(1)
    )
    return name or settings.app_name


# ── Parolni tiklash ──


async def send_reset_link(login: str) -> None:
    """Tiklash havolasini emailga va Telegram'ga yuboradi (fon vazifasi, alohida sessiyada).

    Hisob topilmasa ham, xabar yuborib bo'lmasa ham jim turadi: javobdan hisob bor-yo'qligini
    bilib bo'lmasin. Havola portal bildirishnomalariga yozilmaydi.
    """
    async with SessionLocal() as session:
        user = await find_by_login(session, login)
        if user is None or not user.is_active:
            return
        by_email = settings.email_enabled and bool(user.email)
        by_telegram = settings.telegram_enabled and user.telegram_chat_id is not None
        if not by_email and not by_telegram:
            logger.info("Parolni tiklash: %s-foydalanuvchida email ham, Telegram ham yo'q", user.id)
            return
        raw = generate_token(32)
        # Eski havolalar bekor bo'ladi
        await session.execute(delete(PasswordReset).where(PasswordReset.user_id == user.id))
        session.add(
            PasswordReset(
                user_id=user.id, token_hash=hash_token(raw), expires_at=utcnow() + RESET_TTL
            )
        )
        await session.commit()

        # Token `#` dan keyin: server jurnallariga va Referer sarlavhasiga tushmaydi
        link = f"/reset-password#{raw}"
        lang = user.language
        title = t("auth.reset_title", lang)
        text = t("auth.reset_text", lang, minutes=int(RESET_TTL.total_seconds() // 60))
        button = t("auth.reset_button", lang)
        if by_email and user.email:
            org = await _org_name(session)
            await email.send_all([email.build_message(user.email, title, text, link, button, org)])
        if by_telegram and user.telegram_chat_id:
            url = f"{settings.public_url.rstrip('/')}{link}"
            await telegram.send_message(user.telegram_chat_id, title, f"{text}\n\n{url}")


async def reset_password(session: AsyncSession, token: str, new_password: str) -> User:
    """Havoladagi token bilan yangi parol qo'yadi va barcha sessiyalarni yopadi."""
    row = await session.scalar(
        select(PasswordReset).where(PasswordReset.token_hash == hash_token(token)).with_for_update()
    )
    if row is None or row.expires_at <= utcnow():
        raise BadRequest("auth.reset_invalid")
    user = await session.get(User, row.user_id)
    if user is None or not user.is_active:
        raise BadRequest("auth.reset_invalid")
    user.password_hash = hash_password(new_password)
    user.password_changed_at = utcnow()
    await session.execute(delete(PasswordReset).where(PasswordReset.user_id == user.id))
    await revoke_all(session, user.id)
    return user


# ── Ikki bosqichli kirish ──


async def check_second_factor(session: AsyncSession, user: User, code: str | None) -> None:
    """2FA yoqilgan bo'lsa kodni tekshiradi. Kod bir marta ishlaydi (tiklash kodi ham)."""
    if not user.totp_enabled:
        return
    if not code:
        raise Unauthorized("auth.totp_required")
    if not await _consume_code(session, user, code):
        raise Unauthorized("auth.totp_invalid")


async def _consume_code(session: AsyncSession, user: User, code: str) -> bool:
    code = "".join(code.split()).lower()
    step = totp.match_step(user.totp_secret or "", code)
    if step is not None:
        # Bir vaqtda kelgan ikki so'rovdan faqat bittasi o'tadi
        result = await session.execute(
            update(User)
            .where(
                User.id == user.id,
                or_(User.totp_last_step.is_(None), User.totp_last_step < step),
            )
            .values(totp_last_step=step)
            .execution_options(synchronize_session=False)
        )
        await session.refresh(user, ["totp_last_step"])
        return result.rowcount == 1
    hashes = await session.scalar(
        select(User.totp_recovery_hashes).where(User.id == user.id).with_for_update()
    )
    used = hash_token(code.replace("-", ""))
    if used not in (hashes or []):
        return False
    user.totp_recovery_hashes = [h for h in hashes or [] if h != used]
    return True


async def setup_totp(session: AsyncSession, user: User) -> TotpSetup:
    """Yangi maxfiy kalit. Kod bilan tasdiqlanmaguncha 2FA yoqilmaydi."""
    if user.totp_enabled:
        raise BadRequest("auth.totp_already_enabled")
    user.totp_secret = totp.new_secret()
    user.totp_last_step = None
    uri = totp.provisioning_uri(
        user.totp_secret, user.email or user.phone or user.full_name, await _org_name(session)
    )
    qr = segno.make(uri, error="m").svg_data_uri(scale=5, border=2)
    return TotpSetup(secret=user.totp_secret, qr=qr)


async def enable_totp(session: AsyncSession, user: User, code: str) -> list[str]:
    """Ilovadagi kod to'g'ri bo'lsa 2FA'ni yoqadi. Tiklash kodlari faqat shu yerda ko'rinadi."""
    if user.totp_enabled:
        raise BadRequest("auth.totp_already_enabled")
    if not user.totp_secret or not await _consume_code(session, user, code):
        raise BadRequest("auth.totp_invalid")
    codes = [readable_secret(10) for _ in range(RECOVERY_CODES)]
    user.totp_enabled_at = utcnow()
    user.totp_recovery_hashes = [hash_token(c) for c in codes]
    return [f"{c[:5]}-{c[5:]}" for c in codes]


async def confirm_disable(session: AsyncSession, user: User, password: str, code: str) -> None:
    """2FA'ni o'chirish uchun parol ham, kod ham kerak."""
    if not user.totp_enabled:
        raise BadRequest("auth.totp_not_enabled")
    if not verify_password(password, user.password_hash):
        raise BadRequest("auth.wrong_password")
    if not await _consume_code(session, user, code):
        raise BadRequest("auth.totp_invalid")


# ── Faol sessiyalar ──


async def list_sessions(
    session: AsyncSession, user: User, current_raw: str | None
) -> list[SessionRead]:
    """Har bir qurilma bir marta: oxirgi tokeni bo'yicha."""
    rows = await session.scalars(
        select(RefreshToken)
        .where(
            RefreshToken.user_id == user.id,
            RefreshToken.revoked_at.is_(None),
            RefreshToken.expires_at > utcnow(),
        )
        .order_by(RefreshToken.created_at.desc(), RefreshToken.id.desc())
    )
    current = None
    if current_raw:
        current = await session.scalar(
            select(RefreshToken.session_id).where(
                RefreshToken.token_hash == hash_token(current_raw), RefreshToken.user_id == user.id
            )
        )
    latest: dict[str, RefreshToken] = {}
    for row in rows:
        latest.setdefault(row.session_id, row)
    items = [
        SessionRead(
            id=row.session_id,
            user_agent=row.user_agent,
            ip_address=row.ip_address,
            started_at=row.session_started_at,
            last_used_at=row.created_at,
            is_current=row.session_id == current,
        )
        for row in latest.values()
    ]
    return sorted(items, key=lambda s: not s.is_current)


async def revoke_session(session: AsyncSession, user: User, session_id: str) -> None:
    result = await session.execute(
        update(RefreshToken)
        .where(
            RefreshToken.user_id == user.id,
            RefreshToken.session_id == session_id,
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=utcnow())
    )
    if not result.rowcount:
        raise NotFound()


async def cleanup(session: AsyncSession, now: datetime) -> None:
    """Muddati o'tgan tokenlar bazada yig'ilib qolmasin."""
    old = now - timedelta(days=30)
    await session.execute(delete(RefreshToken).where(RefreshToken.expires_at < old))
    await session.execute(delete(PasswordReset).where(PasswordReset.expires_at < now))
