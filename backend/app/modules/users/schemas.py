"""Foydalanuvchi sxemalari."""

from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from app.core.i18n import Lang
from app.core.permissions import Role
from app.core.schemas import InputSchema, ReadSchema


class UserMini(ReadSchema):
    """Boshqa modullarda foydalanuvchini qisqa ko'rsatish uchun."""

    id: int
    full_name: str


class DirectoryEntry(BaseModel):
    """Foydalanuvchini tanlash ro'yxati (ijrochi, tasdiqlovchi va h.k.)."""

    id: int
    full_name: str
    employee_id: int | None
    photo_url: str | None
    position_uz: str | None
    position_ru: str | None
    department_uz: str | None
    department_ru: str | None


class UserRead(ReadSchema):
    id: int
    email: str | None
    phone: str | None
    full_name: str
    role: str
    language: str
    is_active: bool
    telegram_linked: bool
    totp_enabled: bool
    email_notifications: bool
    telegram_username: str | None
    employee_id: int | None
    last_login_at: datetime | None
    created_at: datetime


class UserCreate(InputSchema):
    email: EmailStr | None = None
    phone: str | None = Field(None, max_length=32)
    full_name: str | None = Field(None, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    role: str = Field(Role.EMPLOYEE.value, max_length=32)
    language: Lang = "uz"
    is_active: bool = True
    employee_id: int | None = None


class UserUpdate(InputSchema):
    email: EmailStr | None = None
    phone: str | None = Field(None, max_length=32)
    full_name: str | None = Field(None, max_length=255)
    password: str | None = Field(None, min_length=8, max_length=128)
    role: str | None = Field(None, max_length=32)
    language: Lang | None = None
    is_active: bool | None = None
    employee_id: int | None = None
