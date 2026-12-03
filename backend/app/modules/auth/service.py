"""Login, refresh token aylanishi (rotation) va chiqish."""

from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import utcnow
from app.core.exceptions import Forbidden, Unauthorized
from app.core.security import generate_token, hash_token, verify_password
from app.core.utils import normalize_email, normalize_phone
from app.modules.auth.models import RefreshToken
from app.modules.users.models import User

# Bir nechta tab bir vaqtda refresh qilsa, eski token shu muddat ichida yana qabul qilinadi
REUSE_GRACE = timedelta(seconds=30)


async def authenticate(session: AsyncSession, login: str, password: str) -> User:
    """Email yoki telefon + parol bilan foydalanuvchini tekshiradi."""
    if "@" in login:
        stmt = select(User).where(User.email == normalize_email(login))
    else:
        stmt = select(User).where(User.phone == normalize_phone(login))
    user = await session.scalar(stmt)
    if not verify_password(password, user.password_hash if user else None) or user is None:
        raise Unauthorized("auth.invalid_credentials")
    if not user.is_active:
        raise Forbidden("auth.inactive")
    return user


def issue_refresh_token(
    session: AsyncSession, user: User, user_agent: str | None, ip: str | None
) -> str:
    """Yangi refresh token yaratadi. Bazaga faqat hashi yoziladi."""
    raw = generate_token(48)
    session.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_token(raw),
            expires_at=utcnow() + timedelta(days=settings.refresh_token_expire_days),
            user_agent=(user_agent or "")[:255] or None,
            ip_address=ip,
        )
    )
    return raw


async def revoke_all(session: AsyncSession, user_id: int) -> None:
    """Foydalanuvchining barcha sessiyalarini bekor qiladi."""
    await session.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )


async def rotate(
    session: AsyncSession, raw: str | None, user_agent: str | None, ip: str | None
) -> tuple[User, str]:
    """Refresh tokenni yangisiga almashtiradi.

    Allaqachon almashtirilgan token grace muddatidan keyin qayta ishlatilsa — bu o'g'irlik
    belgisi, shuning uchun foydalanuvchining barcha sessiyalari bekor qilinadi.
    """
    if not raw:
        raise Unauthorized("auth.invalid_token")
    token = await session.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw)).with_for_update()
    )
    now = utcnow()
    if token is None or token.revoked_at is not None or token.expires_at <= now:
        raise Unauthorized("auth.invalid_token")
    if token.rotated_at is not None and now - token.rotated_at > REUSE_GRACE:
        await revoke_all(session, token.user_id)
        await session.commit()
        raise Unauthorized("auth.invalid_token")

    user = await session.get(User, token.user_id)
    if user is None or not user.is_active:
        raise Unauthorized("auth.invalid_token")
    if token.rotated_at is None:
        token.rotated_at = now
    return user, issue_refresh_token(session, user, user_agent, ip)


async def revoke(session: AsyncSession, raw: str | None) -> None:
    """Bitta refresh tokenni bekor qiladi (logout)."""
    if not raw:
        return
    await session.execute(
        update(RefreshToken)
        .where(RefreshToken.token_hash == hash_token(raw), RefreshToken.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )
