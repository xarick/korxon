"""FastAPI dependency'lari: sessiya, joriy foydalanuvchi va ruxsat tekshiruvi."""

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.core.exceptions import Forbidden, Unauthorized
from app.core.permissions import Perm
from app.core.security import decode_access_token
from app.modules.access.service import load_permissions
from app.modules.audit import service as audit
from app.modules.users.models import User

_bearer = HTTPBearer(auto_error=False)

SessionDep = Annotated[AsyncSession, Depends(get_session)]


async def get_current_user(
    session: SessionDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    """Access token orqali joriy foydalanuvchini aniqlaydi."""
    if credentials is None:
        raise Unauthorized("auth.not_authenticated")
    payload = decode_access_token(credentials.credentials)
    if payload is None:
        raise Unauthorized("auth.invalid_token")
    user = await session.get(User, int(payload["sub"]))
    if user is None or not user.is_active:
        raise Unauthorized("auth.invalid_token")
    audit.set_actor(user.id, user.full_name)
    return await load_permissions(session, user)


CurrentUser = Annotated[User, Depends(get_current_user)]


def require(*perms: Perm):
    """Endpoint uchun ruxsat talab qiladi.

    Misol: `user: User = require(Perm.EMPLOYEES_WRITE)`
    """

    async def _checker(user: CurrentUser) -> User:
        if not user.can(*perms):
            raise Forbidden()
        return user

    return Depends(_checker)


def require_any(*perms: Perm):
    """Ko'rsatilgan ruxsatlardan kamida bittasi bo'lishi kerak."""

    async def _checker(user: CurrentUser) -> User:
        if not any(user.can(p) for p in perms):
            raise Forbidden()
        return user

    return Depends(_checker)
