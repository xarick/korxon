"""Tashkilot tuzilmasi: tashkilot, filiallar, bo'limlar, lavozimlar."""

from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import TYPE_CHECKING, Any

from sqlalchemy import Date, ForeignKey, Integer, Numeric, String, Text, false, true
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin, enum_column

if TYPE_CHECKING:
    from app.modules.employees.models import Employee


class PositionCategory(StrEnum):
    """Lavozim toifasi."""

    LEADERSHIP = "leadership"  # rahbariyat
    MANAGER = "manager"  # o'rta bo'g'in rahbar
    SPECIALIST = "specialist"  # mutaxassis
    WORKER = "worker"  # ishchi
    TECHNICAL = "technical"  # texnik xodim
    OTHER = "other"


class Organization(TimestampMixin, Base):
    """Tashkilot rekvizitlari va umumiy sozlamalar. Tizimda bitta yozuv bo'ladi (id=1)."""

    __tablename__ = "organization"

    id: Mapped[int] = mapped_column(primary_key=True)
    name_uz: Mapped[str] = mapped_column(String(255))
    name_ru: Mapped[str | None] = mapped_column(String(255))
    short_name: Mapped[str | None] = mapped_column(String(100))
    legal_form: Mapped[str | None] = mapped_column(String(50))  # MChJ, AJ, DUK, XK ...
    description: Mapped[str | None] = mapped_column(Text)
    logo_url: Mapped[str | None] = mapped_column(String(512))

    # Rekvizitlar
    inn: Mapped[str | None] = mapped_column(String(9))  # STIR
    oked: Mapped[str | None] = mapped_column(String(10))
    registration_number: Mapped[str | None] = mapped_column(String(50))
    registration_date: Mapped[date | None] = mapped_column(Date)
    vat_number: Mapped[str | None] = mapped_column(String(20))  # QQS to'lovchi kodi
    bank_name: Mapped[str | None] = mapped_column(String(255))
    bank_account: Mapped[str | None] = mapped_column(String(20))
    bank_mfo: Mapped[str | None] = mapped_column(String(5))
    director_name: Mapped[str | None] = mapped_column(String(255))
    accountant_name: Mapped[str | None] = mapped_column(String(255))

    # Aloqa va manzil
    region: Mapped[str | None] = mapped_column(String(100))
    district: Mapped[str | None] = mapped_column(String(100))
    address_legal: Mapped[str | None] = mapped_column(Text)
    address_actual: Mapped[str | None] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(String(32))
    email: Mapped[str | None] = mapped_column(String(255))
    website: Mapped[str | None] = mapped_column(String(255))

    # Sozlamalar
    timezone: Mapped[str] = mapped_column(
        String(64), default="Asia/Tashkent", server_default="Asia/Tashkent"
    )
    default_language: Mapped[str] = mapped_column(String(2), default="uz", server_default="uz")
    work_week: Mapped[str | None] = mapped_column(String(32))  # masalan: "5/2" yoki "6/1"
    work_hours: Mapped[str | None] = mapped_column(String(32))  # masalan: "09:00-18:00"
    settings: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")


class Branch(TimestampMixin, Base):
    """Filial yoki ofis."""

    __tablename__ = "branches"

    id: Mapped[int] = mapped_column(primary_key=True)
    name_uz: Mapped[str] = mapped_column(String(255))
    name_ru: Mapped[str | None] = mapped_column(String(255))
    code: Mapped[str | None] = mapped_column(String(32), unique=True)
    region: Mapped[str | None] = mapped_column(String(100))
    district: Mapped[str | None] = mapped_column(String(100))
    address: Mapped[str | None] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(String(32))
    email: Mapped[str | None] = mapped_column(String(255))
    head_employee_id: Mapped[int | None] = mapped_column(
        ForeignKey("employees.id", ondelete="SET NULL", use_alter=True)
    )
    is_main: Mapped[bool] = mapped_column(default=False, server_default=false())
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    notes: Mapped[str | None] = mapped_column(Text)

    head: Mapped["Employee | None"] = relationship(foreign_keys=[head_employee_id], lazy="raise")


class Department(TimestampMixin, Base):
    """Bo'lim. `parent_id` orqali ichma-ich daraxt tuzilma hosil qiladi."""

    __tablename__ = "departments"

    id: Mapped[int] = mapped_column(primary_key=True)
    name_uz: Mapped[str] = mapped_column(String(255))
    name_ru: Mapped[str | None] = mapped_column(String(255))
    short_name: Mapped[str | None] = mapped_column(String(100))
    code: Mapped[str | None] = mapped_column(String(32), unique=True)
    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"), index=True
    )
    branch_id: Mapped[int | None] = mapped_column(
        ForeignKey("branches.id", ondelete="SET NULL"), index=True
    )
    head_employee_id: Mapped[int | None] = mapped_column(
        ForeignKey("employees.id", ondelete="SET NULL", use_alter=True)
    )
    phone: Mapped[str | None] = mapped_column(String(32))
    email: Mapped[str | None] = mapped_column(String(255))
    location: Mapped[str | None] = mapped_column(String(255))  # bino, qavat, xona
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    head: Mapped["Employee | None"] = relationship(foreign_keys=[head_employee_id], lazy="raise")
    branch: Mapped["Branch | None"] = relationship(lazy="raise")


class Position(TimestampMixin, Base):
    """Lavozim (shtat birligi)."""

    __tablename__ = "positions"

    id: Mapped[int] = mapped_column(primary_key=True)
    title_uz: Mapped[str] = mapped_column(String(255))
    title_ru: Mapped[str | None] = mapped_column(String(255))
    code: Mapped[str | None] = mapped_column(String(32), unique=True)
    department_id: Mapped[int | None] = mapped_column(
        ForeignKey("departments.id", ondelete="SET NULL"), index=True
    )
    category: Mapped[PositionCategory | None] = mapped_column(enum_column(PositionCategory))
    grade: Mapped[str | None] = mapped_column(String(16))  # razryad / daraja
    headcount: Mapped[int | None] = mapped_column(Integer)  # shtat bo'yicha o'rinlar soni
    min_salary: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    max_salary: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    description: Mapped[str | None] = mapped_column(Text)
    requirements: Mapped[str | None] = mapped_column(Text)
    responsibilities: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    department: Mapped["Department | None"] = relationship(lazy="raise")
