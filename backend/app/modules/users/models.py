"""Tizim foydalanuvchisi (login qila oladigan hisob)."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, ForeignKey, String, true
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin
from app.core.permissions import Perm, Role

if TYPE_CHECKING:
    from app.modules.employees.models import Employee


class User(TimestampMixin, Base):
    """Hisob. Xodimga (Employee) bog'lanishi ixtiyoriy: har bir xodimda hisob bo'lmasligi mumkin."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str | None] = mapped_column(String(255), unique=True)
    phone: Mapped[str | None] = mapped_column(String(32), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(255))
    # Rol kodi (`roles.code`): tizim rollari yoki admin yaratgan rollar
    role: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("roles.code", onupdate="CASCADE"),
        default=Role.EMPLOYEE.value,
        server_default=Role.EMPLOYEE.value,
        index=True,
    )
    language: Mapped[str] = mapped_column(String(2), default="uz", server_default="uz")
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())

    # Bildirishnomalar emailga ham yuborilsinmi (SMTP sozlangan bo'lsa)
    email_notifications: Mapped[bool] = mapped_column(default=True, server_default=true())
    telegram_chat_id: Mapped[int | None] = mapped_column(BigInteger, unique=True)
    telegram_username: Mapped[str | None] = mapped_column(String(64))
    telegram_link_code: Mapped[str | None] = mapped_column(String(64), unique=True)
    telegram_link_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    password_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Ikki bosqichli kirish (TOTP). `totp_enabled_at` bo'sh bo'lsa — hali yoqilmagan
    totp_secret: Mapped[str | None] = mapped_column(String(64))
    totp_enabled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Oxirgi ishlatilgan kod vaqti: bitta kod ikki marta qabul qilinmaydi
    totp_last_step: Mapped[int | None] = mapped_column(BigInteger)
    totp_recovery_hashes: Mapped[list[str]] = mapped_column(
        JSONB, default=list, server_default="[]"
    )

    employee: Mapped["Employee | None"] = relationship(
        back_populates="user", lazy="selectin", foreign_keys="Employee.user_id"
    )

    # Amaldagi ruxsatlar: so'rov boshida `access.service.load_permissions` bilan yuklanadi
    _permissions = None  # frozenset[str] | None (bazaga yozilmaydi)

    @property
    def permissions(self) -> frozenset[str]:
        if self._permissions is None:
            raise RuntimeError("User.permissions yuklanmagan (access.service.load_permissions)")
        return self._permissions

    @permissions.setter
    def permissions(self, value: frozenset[str]) -> None:
        self._permissions = value

    def can(self, *perms: Perm | str) -> bool:
        """Foydalanuvchida barcha ko'rsatilgan ruxsatlar bormi."""
        return set(perms) <= self.permissions

    @property
    def employee_id(self) -> int | None:
        """Bog'langan xodim ID si."""
        return self.employee.id if self.employee else None

    @property
    def totp_enabled(self) -> bool:
        """Ikki bosqichli kirish yoqilganmi."""
        return self.totp_enabled_at is not None

    @property
    def telegram_linked(self) -> bool:
        """Telegram ulanganmi."""
        return self.telegram_chat_id is not None

    def __repr__(self) -> str:
        return f"<User {self.id} {self.email or self.phone} {self.role}>"
