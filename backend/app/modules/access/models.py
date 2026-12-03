"""RBAC: rollar, guruhlar va foydalanuvchining shaxsiy ruxsat/taqiqlari."""

from enum import StrEnum

from sqlalchemy import ARRAY, Column, ForeignKey, String, Table, Text, false
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TimestampMixin, enum_column


class AccessRole(TimestampMixin, Base):
    """Rol. `code` foydalanuvchida saqlanadi (`users.role`). Tizim rollarini o'chirib bo'lmaydi."""

    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True)
    name_uz: Mapped[str] = mapped_column(String(100))
    name_ru: Mapped[str | None] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text)
    is_system: Mapped[bool] = mapped_column(default=False, server_default=false())
    permissions: Mapped[list[str]] = mapped_column(
        ARRAY(String(64)), default=list, server_default="{}"
    )


group_members = Table(
    "user_group_members",
    Base.metadata,
    Column("group_id", ForeignKey("user_groups.id", ondelete="CASCADE"), primary_key=True),
    Column("user_id", ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True),
)


class UserGroup(TimestampMixin, Base):
    """Foydalanuvchilar guruhi: guruhga berilgan ruxsatlar barcha a'zolariga tegishli."""

    __tablename__ = "user_groups"

    id: Mapped[int] = mapped_column(primary_key=True)
    name_uz: Mapped[str] = mapped_column(String(100))
    name_ru: Mapped[str | None] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text)
    permissions: Mapped[list[str]] = mapped_column(
        ARRAY(String(64)), default=list, server_default="{}"
    )


class Effect(StrEnum):
    ALLOW = "allow"
    DENY = "deny"


class UserPermission(Base):
    """Foydalanuvchiga alohida berilgan ruxsat yoki taqiq (taqiq har doim ustun)."""

    __tablename__ = "user_permissions"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    permission: Mapped[str] = mapped_column(String(64), primary_key=True)
    effect: Mapped[Effect] = mapped_column(enum_column(Effect, 8))
