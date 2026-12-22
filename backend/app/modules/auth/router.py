"""Autentifikatsiya API.

Access token javob tanasida qaytadi (frontend uni xotirada saqlaydi).
Refresh token esa httpOnly cookie'da — JavaScript uni o'qiy olmaydi.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Cookie, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import utcnow
from app.core.deps import CurrentUser, SessionDep
from app.core.exceptions import BadRequest, Unauthorized
from app.core.ratelimit import employee_login_guard, reset_guard
from app.core.security import create_access_token, hash_password, verify_password
from app.modules.access.models import AccessRole
from app.modules.audit import service as audit
from app.modules.auth import account, service
from app.modules.auth.schemas import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    MeResponse,
    MeUpdate,
    RecoveryCodes,
    ResetPasswordRequest,
    SessionRead,
    TokenResponse,
    TotpCode,
    TotpDisable,
    TotpSetup,
    TotpSetupRequest,
)
from app.modules.users.models import User
from app.modules.users.service import clear_totp

router = APIRouter(prefix="/auth", tags=["auth"])

REFRESH_COOKIE = "korxon_refresh"
COOKIE_PATH = "/api/v1/auth"


def _set_refresh_cookie(response: Response, raw: str) -> None:
    response.set_cookie(
        REFRESH_COOKIE,
        raw,
        max_age=settings.refresh_token_expire_days * 86400,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path=COOKIE_PATH,
    )


def _token_response(user: User) -> TokenResponse:
    token, expires_in = create_access_token(user.id, user.role)
    return TokenResponse(access_token=token, expires_in=expires_in)


def _client(request: Request) -> tuple[str | None, str | None]:
    return request.headers.get("user-agent"), request.client.host if request.client else None


@contextmanager
def _limited(request: Request, user: User) -> Iterator[None]:
    """Kirgan foydalanuvchining parol yoki kodni tanlab topishini cheklash."""
    ip, key = _client(request)[1], f"#user:{user.id}"
    employee_login_guard.check(ip, key)
    try:
        yield
    except BadRequest:
        employee_login_guard.failed(ip, key)
        raise
    employee_login_guard.succeeded(ip, key)


async def _me(session: AsyncSession, user: User) -> MeResponse:
    role = await session.scalar(select(AccessRole).where(AccessRole.code == user.role))
    return MeResponse.model_validate(
        {
            "user": user,
            "role": {"code": role.code, "name_uz": role.name_uz, "name_ru": role.name_ru}
            if role
            else None,
            "permissions": sorted(user.permissions),
            "employee": user.employee,
        },
        from_attributes=True,
    )


@router.post("/login", response_model=TokenResponse)
async def login(data: LoginRequest, request: Request, response: Response, session: SessionDep):
    """Email yoki telefon raqam va parol bilan kirish."""
    agent, ip = _client(request)
    employee_login_guard.check(ip, data.login)
    try:
        user = await service.authenticate(session, data.login, data.password)
        await account.check_second_factor(session, user, data.code)
    except Unauthorized as exc:
        if exc.code == "auth.totp_required":
            # Parol to'g'ri, kod so'raladi: xato urinish emas. Hisoblagich ham tozalanmaydi,
            # aks holda kodni cheksiz tanlab ko'rish mumkin bo'lardi
            raise
        employee_login_guard.failed(ip, data.login)
        await audit.record(session, "login_failed", label=data.login[:255])
        await session.commit()
        raise
    employee_login_guard.succeeded(ip, data.login)
    raw = service.issue_refresh_token(session, user, agent, ip)
    user.last_login_at = utcnow()
    await audit.record(session, "login", actor_id=user.id, actor_name=user.full_name)
    await session.commit()
    _set_refresh_cookie(response, raw)
    return _token_response(user)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    request: Request,
    response: Response,
    session: SessionDep,
    refresh_token: Annotated[str | None, Cookie(alias=REFRESH_COOKIE)] = None,
):
    """Cookie'dagi refresh token orqali yangi access token olish."""
    user, raw = await service.rotate(session, refresh_token, *_client(request))
    await session.commit()
    _set_refresh_cookie(response, raw)
    return _token_response(user)


@router.post("/logout", status_code=204)
async def logout(
    session: SessionDep,
    refresh_token: Annotated[str | None, Cookie(alias=REFRESH_COOKIE)] = None,
):
    """Joriy sessiyadan chiqish."""
    await service.revoke(session, refresh_token)
    await session.commit()
    response = Response(status_code=204)
    response.delete_cookie(REFRESH_COOKIE, path=COOKIE_PATH)
    return response


@router.get("/me", response_model=MeResponse)
async def me(user: CurrentUser, session: SessionDep):
    """Joriy foydalanuvchi, roli, ruxsatlari va xodim kartochkasi."""
    return await _me(session, user)


@router.patch("/me", response_model=MeResponse)
async def update_me(data: MeUpdate, user: CurrentUser, session: SessionDep):
    """Shaxsiy sozlamalar: til, email bildirishnomalari."""
    if data.language:
        user.language = data.language
    if data.email_notifications is not None:
        user.email_notifications = data.email_notifications
    await session.commit()
    return await _me(session, user)


@router.post("/change-password", status_code=204)
async def change_password(
    data: ChangePasswordRequest,
    request: Request,
    user: CurrentUser,
    session: SessionDep,
):
    """Parolni almashtirish. Boshqa qurilmalardagi sessiyalar yopiladi."""
    # Ochiq qolgan sessiyadan joriy parolni tanlab topishning oldini olish
    with _limited(request, user):
        if not verify_password(data.current_password, user.password_hash):
            raise BadRequest("auth.wrong_password")
    user.password_hash = hash_password(data.new_password)
    user.password_changed_at = utcnow()
    await service.revoke_all(session, user.id)
    raw = service.issue_refresh_token(session, user, *_client(request))
    await session.commit()
    response = Response(status_code=204)
    _set_refresh_cookie(response, raw)
    return response


# ── Parolni tiklash ──


@router.post("/forgot-password", status_code=204)
async def forgot_password(
    data: ForgotPasswordRequest, request: Request, background: BackgroundTasks
):
    """Tiklash havolasini email yoki Telegram'ga yuborish. Javob har doim bir xil."""
    ip = _client(request)[1]
    reset_guard.check(ip, data.login)
    reset_guard.failed(ip, data.login)  # har bir so'rov sanaladi
    background.add_task(account.send_reset_link, data.login)


@router.post("/reset-password", status_code=204)
async def reset_password(data: ResetPasswordRequest, session: SessionDep):
    """Havoladagi token bilan yangi parol qo'yish."""
    user = await account.reset_password(session, data.token, data.new_password)
    await audit.record(session, "password_reset", actor_id=user.id, actor_name=user.full_name)
    await session.commit()


# ── Ikki bosqichli kirish ──


@router.post("/2fa/setup", response_model=TotpSetup)
async def setup_totp(
    data: TotpSetupRequest, request: Request, user: CurrentUser, session: SessionDep
):
    """QR kod va maxfiy kalit. `/2fa/enable` bilan tasdiqlanmaguncha yoqilmaydi."""
    with _limited(request, user):
        if not verify_password(data.password, user.password_hash):
            raise BadRequest("auth.wrong_password")
        result = await account.setup_totp(session, user)
    await session.commit()
    return result


@router.post("/2fa/enable", response_model=RecoveryCodes)
async def enable_totp(data: TotpCode, request: Request, user: CurrentUser, session: SessionDep):
    """Ilovadagi kod bilan tasdiqlash. Tiklash kodlari faqat shu javobda ko'rinadi."""
    with _limited(request, user):
        codes = await account.enable_totp(session, user, data.code)
    await session.commit()
    return RecoveryCodes(codes=codes)


@router.post("/2fa/disable", status_code=204)
async def disable_totp(data: TotpDisable, request: Request, user: CurrentUser, session: SessionDep):
    """O'chirish: parol va kod (yoki tiklash kodi) kerak."""
    with _limited(request, user):
        await account.confirm_disable(session, user, data.password, data.code)
    clear_totp(user)
    await session.commit()


# ── Faol sessiyalar ──


@router.get("/sessions", response_model=list[SessionRead])
async def list_sessions(
    user: CurrentUser,
    session: SessionDep,
    refresh_token: Annotated[str | None, Cookie(alias=REFRESH_COOKIE)] = None,
):
    """Hisobga kirgan qurilmalar."""
    return await account.list_sessions(session, user, refresh_token)


@router.delete("/sessions/{session_id}", status_code=204)
async def revoke_session(session_id: str, user: CurrentUser, session: SessionDep):
    """Qurilmani chiqarib yuborish (access token muddati tugagach, ko'pi bilan 15 daqiqada)."""
    await account.revoke_session(session, user, session_id)
    await session.commit()
