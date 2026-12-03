"""Ishlab chiqarish kalendari va davomat.

Kalendar: odatiy dam olish kunlari tashkilotning ish haftasidan (`organization.work_week`:
5/2 — shanba-yakshanba, 6/1 — yakshanba) olinadi. `calendar_days` faqat istisnolarni saqlaydi:
bayramlar, ko'chirilgan dam olish va ish kunlari.

Davomat: har bir xodim uchun kuniga bitta yozuv (kelgan va ketgan vaqti).
"""

from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import Date, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TimestampMixin, enum_column


class DayKind(StrEnum):
    HOLIDAY = "holiday"  # bayram — ishlanmaydi, ta'til kunlariga kirmaydi
    DAYOFF = "dayoff"  # qo'shimcha dam olish kuni (masalan, ko'chirilgan)
    WORKDAY = "workday"  # dam olish kuni ish kuniga aylantirilgan


class CalendarDay(TimestampMixin, Base):
    __tablename__ = "calendar_days"

    id: Mapped[int] = mapped_column(primary_key=True)
    date: Mapped[date] = mapped_column(Date, unique=True)
    kind: Mapped[DayKind] = mapped_column(enum_column(DayKind))
    name_uz: Mapped[str | None] = mapped_column(String(255))
    name_ru: Mapped[str | None] = mapped_column(String(255))


class AttendanceSource(StrEnum):
    WEB = "web"
    TELEGRAM = "telegram"
    MANUAL = "manual"  # HR qo'lda kiritgan yoki tuzatgan


class Attendance(TimestampMixin, Base):
    __tablename__ = "attendance"
    __table_args__ = (UniqueConstraint("employee_id", "date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"))
    date: Mapped[date] = mapped_column(Date, index=True)  # tashkilot vaqt mintaqasida
    check_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    check_out_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    in_source: Mapped[AttendanceSource | None] = mapped_column(enum_column(AttendanceSource))
    out_source: Mapped[AttendanceSource | None] = mapped_column(enum_column(AttendanceSource))
    note: Mapped[str | None] = mapped_column(Text)
    edited_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
