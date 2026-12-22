"""Nomzodlar (vakansiyaga topshirganlar) va ularning vaqtinchalik kirishi.

Nomzod tizim foydalanuvchisi emas: unga HR vaqtinchalik login-parol beradi va u faqat
o'ziga tayinlangan testlarni alohida sahifada (`/exam`) topshiradi.
"""

from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, SmallInteger, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin, enum_column, utcnow

if TYPE_CHECKING:
    from app.modules.organization.models import Department, Position
    from app.modules.users.models import User


class VacancyStatus(StrEnum):
    OPEN = "open"
    PAUSED = "paused"
    CLOSED = "closed"


class Vacancy(TimestampMixin, Base):
    """Bo'sh ish o'rni."""

    __tablename__ = "vacancies"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    department_id: Mapped[int | None] = mapped_column(
        ForeignKey("departments.id", ondelete="SET NULL"), index=True
    )
    position_id: Mapped[int | None] = mapped_column(ForeignKey("positions.id", ondelete="SET NULL"))
    headcount: Mapped[int] = mapped_column(SmallInteger, default=1, server_default="1")
    status: Mapped[VacancyStatus] = mapped_column(
        enum_column(VacancyStatus),
        default=VacancyStatus.OPEN,
        server_default=VacancyStatus.OPEN.value,
        index=True,
    )

    department: Mapped["Department | None"] = relationship(lazy="raise")
    position: Mapped["Position | None"] = relationship(lazy="raise")


class CandidateStatus(StrEnum):
    NEW = "new"
    TESTING = "testing"  # kirish berilgan, testlar topshirilmoqda
    COMPLETED = "completed"  # barcha testlar topshirildi
    INTERVIEW = "interview"  # suhbat bosqichida
    OFFER = "offer"  # taklif yuborilgan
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

    vacancy_id: Mapped[int | None] = mapped_column(
        ForeignKey("vacancies.id", ondelete="SET NULL"), index=True
    )
    # Ishga olingach yaratilgan xodim kartasi
    employee_id: Mapped[int | None] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"))

    vacancy: Mapped["Vacancy | None"] = relationship(lazy="selectin")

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


class InterviewResult(StrEnum):
    PLANNED = "planned"
    PASSED = "passed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Interview(TimestampMixin, Base):
    """Nomzod bilan suhbat. Xulosani suhbat o'tkazuvchi yoki HR yozadi."""

    __tablename__ = "interviews"

    id: Mapped[int] = mapped_column(primary_key=True)
    candidate_id: Mapped[int] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), index=True
    )
    interviewer_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    location: Mapped[str | None] = mapped_column(String(500))  # xona yoki video havola
    result: Mapped[InterviewResult] = mapped_column(
        enum_column(InterviewResult),
        default=InterviewResult.PLANNED,
        server_default=InterviewResult.PLANNED.value,
    )
    rating: Mapped[int | None] = mapped_column(SmallInteger)  # 1..5
    feedback: Mapped[str | None] = mapped_column(Text)

    candidate: Mapped["Candidate"] = relationship(lazy="raise")
    interviewer: Mapped["User | None"] = relationship(lazy="raise")
