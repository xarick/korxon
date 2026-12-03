"""Nomzodlar (vakansiyaga topshirganlar) va ularning vaqtinchalik kirishi.

Nomzod tizim foydalanuvchisi emas: unga HR vaqtinchalik login-parol beradi va u faqat
o'ziga tayinlangan testlarni alohida sahifada (`/exam`) topshiradi.
"""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TimestampMixin, enum_column, utcnow


class CandidateStatus(StrEnum):
    NEW = "new"
    TESTING = "testing"  # kirish berilgan, testlar topshirilmoqda
    COMPLETED = "completed"  # barcha testlar topshirildi
    HIRED = "hired"
    REJECTED = "rejected"


class Candidate(TimestampMixin, Base):
    __tablename__ = "candidates"

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(32))
    email: Mapped[str | None] = mapped_column(String(255))
    position_title: Mapped[str | None] = mapped_column(String(255))  # qaysi vakansiyaga
    notes: Mapped[str | None] = mapped_column(Text)
    status: Mapped[CandidateStatus] = mapped_column(
        enum_column(CandidateStatus),
        default=CandidateStatus.NEW,
        server_default=CandidateStatus.NEW.value,
        index=True,
    )
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    # Vaqtinchalik kirish
    login: Mapped[str | None] = mapped_column(String(32), unique=True)
    password_hash: Mapped[str | None] = mapped_column(String(255))
    access_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    access_closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    @property
    def access_active(self) -> bool:
        return (
            self.login is not None
            and self.password_hash is not None
            and self.access_closed_at is None
            and self.access_expires_at is not None
            and self.access_expires_at > utcnow()
        )
