"""Tashkilot, filial, bo'lim va lavozim sxemalari."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import EmailStr, Field

from app.core.i18n import Lang
from app.core.schemas import InputSchema, ReadSchema
from app.modules.organization.models import PositionCategory

INN = Field(None, pattern=r"^\d{9}$")
MFO = Field(None, pattern=r"^\d{5}$")
ACCOUNT = Field(None, pattern=r"^\d{20}$")


class EmployeeMini(ReadSchema):
    id: int
    full_name: str


# ── Tashkilot ──


class OrganizationBase(InputSchema):
    name_ru: str | None = Field(None, max_length=255)
    short_name: str | None = Field(None, max_length=100)
    legal_form: str | None = Field(None, max_length=50)
    description: str | None = None
    logo_url: str | None = Field(None, max_length=512)
    inn: str | None = INN
    oked: str | None = Field(None, max_length=10)
    registration_number: str | None = Field(None, max_length=50)
    registration_date: date | None = None
    vat_number: str | None = Field(None, max_length=20)
    bank_name: str | None = Field(None, max_length=255)
    bank_account: str | None = ACCOUNT
    bank_mfo: str | None = MFO
    director_name: str | None = Field(None, max_length=255)
    accountant_name: str | None = Field(None, max_length=255)
    region: str | None = Field(None, max_length=100)
    district: str | None = Field(None, max_length=100)
    address_legal: str | None = None
    address_actual: str | None = None
    phone: str | None = Field(None, max_length=32)
    email: EmailStr | None = None
    website: str | None = Field(None, max_length=255)
    timezone: str = Field("Asia/Tashkent", max_length=64)
    default_language: Lang = "uz"
    work_week: str | None = Field(None, max_length=32)
    work_hours: str | None = Field(None, max_length=32)


class OrganizationUpdate(OrganizationBase):
    name_uz: str = Field(min_length=1, max_length=255)


class OrganizationRead(ReadSchema):
    id: int | None = None
    name_uz: str | None = None
    name_ru: str | None = None
    short_name: str | None = None
    legal_form: str | None = None
    description: str | None = None
    logo_url: str | None = None
    inn: str | None = None
    oked: str | None = None
    registration_number: str | None = None
    registration_date: date | None = None
    vat_number: str | None = None
    bank_name: str | None = None
    bank_account: str | None = None
    bank_mfo: str | None = None
    director_name: str | None = None
    accountant_name: str | None = None
    region: str | None = None
    district: str | None = None
    address_legal: str | None = None
    address_actual: str | None = None
    phone: str | None = None
    email: str | None = None
    website: str | None = None
    timezone: str = "Asia/Tashkent"
    default_language: str = "uz"
    work_week: str | None = None
    work_hours: str | None = None
    settings: dict[str, Any] = {}


# ── Filial ──


class BranchCreate(InputSchema):
    name_uz: str = Field(min_length=1, max_length=255)
    name_ru: str | None = Field(None, max_length=255)
    code: str | None = Field(None, max_length=32)
    region: str | None = Field(None, max_length=100)
    district: str | None = Field(None, max_length=100)
    address: str | None = None
    phone: str | None = Field(None, max_length=32)
    email: EmailStr | None = None
    head_employee_id: int | None = None
    is_main: bool = False
    is_active: bool = True
    sort_order: int = 0
    notes: str | None = None


class BranchUpdate(BranchCreate):
    name_uz: str | None = Field(None, min_length=1, max_length=255)
    is_main: bool | None = None
    is_active: bool | None = None
    sort_order: int | None = None


class BranchRead(ReadSchema):
    id: int
    name_uz: str
    name_ru: str | None
    code: str | None
    region: str | None
    district: str | None
    address: str | None
    phone: str | None
    email: str | None
    head_employee_id: int | None
    head: EmployeeMini | None
    is_main: bool
    is_active: bool
    sort_order: int
    notes: str | None
    employees_count: int = 0


# ── Bo'lim ──


class DepartmentCreate(InputSchema):
    name_uz: str = Field(min_length=1, max_length=255)
    name_ru: str | None = Field(None, max_length=255)
    short_name: str | None = Field(None, max_length=100)
    code: str | None = Field(None, max_length=32)
    parent_id: int | None = None
    branch_id: int | None = None
    head_employee_id: int | None = None
    phone: str | None = Field(None, max_length=32)
    email: EmailStr | None = None
    location: str | None = Field(None, max_length=255)
    description: str | None = None
    is_active: bool = True
    sort_order: int = 0


class DepartmentUpdate(DepartmentCreate):
    name_uz: str | None = Field(None, min_length=1, max_length=255)
    is_active: bool | None = None
    sort_order: int | None = None


class DepartmentRead(ReadSchema):
    id: int
    name_uz: str
    name_ru: str | None
    short_name: str | None
    code: str | None
    parent_id: int | None
    branch_id: int | None
    head_employee_id: int | None
    head: EmployeeMini | None
    phone: str | None
    email: str | None
    location: str | None
    description: str | None
    is_active: bool
    sort_order: int
    employees_count: int = 0
    created_at: datetime


# ── Lavozim ──


class PositionCreate(InputSchema):
    title_uz: str = Field(min_length=1, max_length=255)
    title_ru: str | None = Field(None, max_length=255)
    code: str | None = Field(None, max_length=32)
    department_id: int | None = None
    category: PositionCategory | None = None
    grade: str | None = Field(None, max_length=16)
    headcount: int | None = Field(None, ge=0)
    min_salary: Decimal | None = Field(None, ge=0)
    max_salary: Decimal | None = Field(None, ge=0)
    description: str | None = None
    requirements: str | None = None
    responsibilities: str | None = None
    is_active: bool = True
    sort_order: int = 0


class PositionUpdate(PositionCreate):
    title_uz: str | None = Field(None, min_length=1, max_length=255)
    is_active: bool | None = None
    sort_order: int | None = None


class PositionRead(ReadSchema):
    id: int
    title_uz: str
    title_ru: str | None
    code: str | None
    department_id: int | None
    category: PositionCategory | None
    grade: str | None
    headcount: int | None
    min_salary: Decimal | None
    max_salary: Decimal | None
    description: str | None
    requirements: str | None
    responsibilities: str | None
    is_active: bool
    sort_order: int
    employees_count: int = 0
