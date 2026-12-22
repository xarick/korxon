"""Autentifikatsiya sxemalari."""

from datetime import datetime

from pydantic import BaseModel, Field

from app.core.i18n import Lang
from app.core.schemas import InputSchema, ReadSchema
from app.modules.users.schemas import UserRead


class LoginRequest(InputSchema):
    login: str = Field(min_length=3, max_length=255, description="Email yoki telefon raqam")
    password: str = Field(min_length=1, max_length=128)
    # Ikki bosqichli kirish kodi: server `auth.totp_required` qaytargandan keyin yuboriladi
    code: str | None = Field(None, max_length=32)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class EmployeeBrief(ReadSchema):
    id: int
    employee_number: str | None
    full_name: str
    photo_url: str | None
    department_id: int | None
    position_id: int | None


class RoleBrief(BaseModel):
    code: str
    name_uz: str
    name_ru: str | None


class MeResponse(BaseModel):
    user: UserRead
    role: RoleBrief | None
    permissions: list[str]
    employee: EmployeeBrief | None


class MeUpdate(InputSchema):
    language: Lang | None = None
    email_notifications: bool | None = None


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class ForgotPasswordRequest(InputSchema):
    login: str = Field(min_length=3, max_length=255)


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=20, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class TotpSetupRequest(BaseModel):
    password: str = Field(min_length=1, max_length=128)


class TotpSetup(BaseModel):
    secret: str
    qr: str  # SVG rasm (data: URI)


class TotpCode(BaseModel):
    code: str = Field(min_length=6, max_length=32)


class TotpDisable(TotpCode):
    password: str = Field(min_length=1, max_length=128)


class RecoveryCodes(BaseModel):
    """Faqat bir marta ko'rsatiladi."""

    codes: list[str]


class SessionRead(BaseModel):
    id: str
    user_agent: str | None
    ip_address: str | None
    started_at: datetime
    last_used_at: datetime
    is_current: bool
