"""Xodim kartochkasi.

Ustunlar ataylab keng qilingan: deyarli hammasi ixtiyoriy (NULL), shuning uchun keyinchalik
yangi ustun qo'shish kamdan-kam kerak bo'ladi. Ro'yxatda yo'q qo'shimcha ma'lumotlar `extra`
(JSONB) ustunida saqlanadi.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import Date, DateTime, ForeignKey, Numeric, SmallInteger, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin, enum_column
from app.modules.employees.enums import (
    EducationLevel,
    EmploymentStatus,
    EmploymentType,
    Gender,
    MaritalStatus,
    MilitaryStatus,
)

if TYPE_CHECKING:
    from app.modules.organization.models import Branch, Department, Position
    from app.modules.users.models import User


class Employee(TimestampMixin, Base):
    """Xodim (HR kartochkasi)."""

    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_number: Mapped[str | None] = mapped_column(String(32), unique=True)  # tabel raqami
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), unique=True
    )

    # ── Shaxsiy ma'lumotlar ──
    last_name: Mapped[str] = mapped_column(String(100), index=True)
    first_name: Mapped[str] = mapped_column(String(100), index=True)
    middle_name: Mapped[str | None] = mapped_column(String(100))
    gender: Mapped[Gender | None] = mapped_column(enum_column(Gender))
    birth_date: Mapped[date | None] = mapped_column(Date)
    birth_place: Mapped[str | None] = mapped_column(String(255))
    nationality: Mapped[str | None] = mapped_column(String(64))
    citizenship: Mapped[str | None] = mapped_column(String(64))
    marital_status: Mapped[MaritalStatus | None] = mapped_column(enum_column(MaritalStatus))
    children_count: Mapped[int | None] = mapped_column(SmallInteger)
    photo_url: Mapped[str | None] = mapped_column(String(512))

    # ── Hujjatlar ──
    pinfl: Mapped[str | None] = mapped_column(String(14), unique=True)  # JSHSHIR
    inn: Mapped[str | None] = mapped_column(String(9))  # STIR
    passport_series: Mapped[str | None] = mapped_column(String(4))
    passport_number: Mapped[str | None] = mapped_column(String(16))
    passport_issued_by: Mapped[str | None] = mapped_column(String(255))
    passport_issued_date: Mapped[date | None] = mapped_column(Date)
    passport_expiry_date: Mapped[date | None] = mapped_column(Date)
    driver_license_number: Mapped[str | None] = mapped_column(String(32))
    driver_license_categories: Mapped[str | None] = mapped_column(String(32))

    # ── Aloqa ──
    phone: Mapped[str | None] = mapped_column(String(32))
    phone_secondary: Mapped[str | None] = mapped_column(String(32))
    work_phone: Mapped[str | None] = mapped_column(String(32))
    internal_phone: Mapped[str | None] = mapped_column(String(16))  # ichki raqam
    email: Mapped[str | None] = mapped_column(String(255))  # ish emaili
    personal_email: Mapped[str | None] = mapped_column(String(255))
    telegram_username: Mapped[str | None] = mapped_column(String(64))

    # ── Manzil ──
    region: Mapped[str | None] = mapped_column(String(100))
    district: Mapped[str | None] = mapped_column(String(100))
    address_registered: Mapped[str | None] = mapped_column(Text)  # doimiy ro'yxatdagi manzil
    address_actual: Mapped[str | None] = mapped_column(Text)  # yashash manzili

    # ── Ish joyi ──
    branch_id: Mapped[int | None] = mapped_column(
        ForeignKey("branches.id", ondelete="SET NULL"), index=True
    )
    department_id: Mapped[int | None] = mapped_column(
        ForeignKey("departments.id", ondelete="SET NULL"), index=True
    )
    position_id: Mapped[int | None] = mapped_column(
        ForeignKey("positions.id", ondelete="SET NULL"), index=True
    )
    manager_id: Mapped[int | None] = mapped_column(
        ForeignKey("employees.id", ondelete="SET NULL"), index=True
    )
    employment_type: Mapped[EmploymentType | None] = mapped_column(enum_column(EmploymentType))
    employment_status: Mapped[EmploymentStatus] = mapped_column(
        enum_column(EmploymentStatus),
        default=EmploymentStatus.ACTIVE,
        server_default=EmploymentStatus.ACTIVE.value,
        index=True,
    )
    hire_date: Mapped[date | None] = mapped_column(Date)
    probation_end_date: Mapped[date | None] = mapped_column(Date)
    contract_number: Mapped[str | None] = mapped_column(String(64))
    contract_date: Mapped[date | None] = mapped_column(Date)
    contract_end_date: Mapped[date | None] = mapped_column(Date)
    work_schedule: Mapped[str | None] = mapped_column(String(64))
    rate: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))  # stavka: 1.00, 0.50
    salary: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    salary_currency: Mapped[str | None] = mapped_column(String(3))
    # Yillik ta'til kunlari (bo'sh — tashkilot bo'yicha umumiy qiymat)
    vacation_days: Mapped[int | None] = mapped_column(SmallInteger)
    office_location: Mapped[str | None] = mapped_column(String(128))  # xona / kabinet
    dismissal_date: Mapped[date | None] = mapped_column(Date)
    dismissal_reason: Mapped[str | None] = mapped_column(Text)

    # ── Ta'lim ──
    education_level: Mapped[EducationLevel | None] = mapped_column(enum_column(EducationLevel))
    education_institution: Mapped[str | None] = mapped_column(String(255))
    specialty: Mapped[str | None] = mapped_column(String(255))
    graduation_year: Mapped[int | None] = mapped_column(SmallInteger)
    academic_degree: Mapped[str | None] = mapped_column(String(128))
    languages: Mapped[str | None] = mapped_column(String(255))  # biladigan tillari

    # ── Bank ──
    bank_name: Mapped[str | None] = mapped_column(String(255))
    bank_account: Mapped[str | None] = mapped_column(String(20))
    bank_mfo: Mapped[str | None] = mapped_column(String(5))

    # ── Harbiy hisob ──
    military_status: Mapped[MilitaryStatus | None] = mapped_column(enum_column(MilitaryStatus))
    military_rank: Mapped[str | None] = mapped_column(String(64))

    # ── Favqulodda aloqa ──
    emergency_contact_name: Mapped[str | None] = mapped_column(String(255))
    emergency_contact_phone: Mapped[str | None] = mapped_column(String(32))
    emergency_contact_relation: Mapped[str | None] = mapped_column(String(64))

    # ── Boshqa ──
    notes: Mapped[str | None] = mapped_column(Text)
    extra: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)

    user: Mapped["User | None"] = relationship(
        back_populates="employee", foreign_keys=[user_id], lazy="raise"
    )
    branch: Mapped["Branch | None"] = relationship(foreign_keys=[branch_id], lazy="raise")
    department: Mapped["Department | None"] = relationship(
        foreign_keys=[department_id], lazy="raise"
    )
    position: Mapped["Position | None"] = relationship(foreign_keys=[position_id], lazy="raise")
    manager: Mapped["Employee | None"] = relationship(
        remote_side=[id], foreign_keys=[manager_id], lazy="raise"
    )

    @property
    def full_name(self) -> str:
        """Familiya Ism Otasining ismi."""
        return " ".join(p for p in (self.last_name, self.first_name, self.middle_name) if p)

    def __repr__(self) -> str:
        return f"<Employee {self.id} {self.full_name}>"
