"""Xodim sxemalari.

Ruxsatga qarab xodim ma'lumoti ikki xil ko'rinishda qaytadi:
- to'liq (`is_full=True`) — HR, rahbariyat, o'z bo'limi rahbari va xodimning o'zi uchun;
- ma'lumotnoma (`is_full=False`) — qolganlar uchun: ism, lavozim, bo'lim, ish aloqalari.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import EmailStr, Field, field_validator

from app.core.schemas import InputSchema, ReadSchema
from app.modules.employees.enums import (
    EducationLevel,
    EmploymentStatus,
    EmploymentType,
    Gender,
    MaritalStatus,
    MilitaryStatus,
)


class EmployeeFields(InputSchema):
    """Kiritiladigan barcha maydonlar (hammasi ixtiyoriy)."""

    employee_number: str | None = Field(None, max_length=32)
    last_name: str | None = Field(None, max_length=100)
    first_name: str | None = Field(None, max_length=100)
    middle_name: str | None = Field(None, max_length=100)
    gender: Gender | None = None
    birth_date: date | None = None
    birth_place: str | None = Field(None, max_length=255)
    nationality: str | None = Field(None, max_length=64)
    citizenship: str | None = Field(None, max_length=64)
    marital_status: MaritalStatus | None = None
    children_count: int | None = Field(None, ge=0, le=30)
    photo_url: str | None = Field(None, max_length=512)

    pinfl: str | None = Field(None, pattern=r"^\d{14}$")
    inn: str | None = Field(None, pattern=r"^\d{9}$")
    passport_series: str | None = Field(None, max_length=4)
    passport_number: str | None = Field(None, max_length=16)
    passport_issued_by: str | None = Field(None, max_length=255)
    passport_issued_date: date | None = None
    passport_expiry_date: date | None = None
    driver_license_number: str | None = Field(None, max_length=32)
    driver_license_categories: str | None = Field(None, max_length=32)

    phone: str | None = Field(None, max_length=32)
    phone_secondary: str | None = Field(None, max_length=32)
    work_phone: str | None = Field(None, max_length=32)
    internal_phone: str | None = Field(None, max_length=16)
    email: EmailStr | None = None
    personal_email: EmailStr | None = None
    telegram_username: str | None = Field(None, max_length=64)

    region: str | None = Field(None, max_length=100)
    district: str | None = Field(None, max_length=100)
    address_registered: str | None = None
    address_actual: str | None = None

    branch_id: int | None = None
    department_id: int | None = None
    position_id: int | None = None
    manager_id: int | None = None
    employment_type: EmploymentType | None = None
    employment_status: EmploymentStatus | None = None
    hire_date: date | None = None
    probation_end_date: date | None = None
    contract_number: str | None = Field(None, max_length=64)
    contract_date: date | None = None
    contract_end_date: date | None = None
    work_schedule: str | None = Field(None, max_length=64)
    rate: Decimal | None = Field(None, ge=0, le=2, decimal_places=2)
    salary: Decimal | None = Field(None, ge=0, max_digits=14, decimal_places=2)
    salary_currency: str | None = Field(None, min_length=3, max_length=3)
    office_location: str | None = Field(None, max_length=128)
    dismissal_date: date | None = None
    dismissal_reason: str | None = None

    education_level: EducationLevel | None = None
    education_institution: str | None = Field(None, max_length=255)
    specialty: str | None = Field(None, max_length=255)
    graduation_year: int | None = Field(None, ge=1940, le=2100)
    academic_degree: str | None = Field(None, max_length=128)
    languages: str | None = Field(None, max_length=255)

    bank_name: str | None = Field(None, max_length=255)
    bank_account: str | None = Field(None, pattern=r"^\d{20}$")
    bank_mfo: str | None = Field(None, pattern=r"^\d{5}$")

    military_status: MilitaryStatus | None = None
    military_rank: str | None = Field(None, max_length=64)

    emergency_contact_name: str | None = Field(None, max_length=255)
    emergency_contact_phone: str | None = Field(None, max_length=32)
    emergency_contact_relation: str | None = Field(None, max_length=64)

    notes: str | None = None
    extra: dict[str, Any] | None = None

    @field_validator("passport_series", "salary_currency")
    @classmethod
    def _upper(cls, v: str | None) -> str | None:
        return v.upper() if v else v

    @field_validator("telegram_username")
    @classmethod
    def _strip_at(cls, v: str | None) -> str | None:
        return v.lstrip("@") if v else v

    @field_validator("email", "personal_email")
    @classmethod
    def _lower(cls, v: str | None) -> str | None:
        return v.lower() if v else v


class EmployeeCreate(EmployeeFields):
    last_name: str = Field(min_length=1, max_length=100)
    first_name: str = Field(min_length=1, max_length=100)


class EmployeeUpdate(EmployeeFields):
    pass


class DepartmentMini(ReadSchema):
    id: int
    name_uz: str
    name_ru: str | None


class PositionMini(ReadSchema):
    id: int
    title_uz: str
    title_ru: str | None


class BranchMini(ReadSchema):
    id: int
    name_uz: str
    name_ru: str | None


class EmployeeMini(ReadSchema):
    id: int
    full_name: str
    employee_number: str | None = None


class EmployeeRead(ReadSchema):
    """Xodim. Ma'lumotnoma ko'rinishida maxfiy maydonlar `null` bo'ladi."""

    id: int
    is_full: bool = True
    employee_number: str | None = None
    full_name: str
    last_name: str
    first_name: str
    middle_name: str | None = None
    gender: Gender | None = None
    photo_url: str | None = None
    phone: str | None = None
    work_phone: str | None = None
    internal_phone: str | None = None
    email: str | None = None
    telegram_username: str | None = None
    office_location: str | None = None
    branch_id: int | None = None
    department_id: int | None = None
    position_id: int | None = None
    manager_id: int | None = None
    branch: BranchMini | None = None
    department: DepartmentMini | None = None
    position: PositionMini | None = None
    manager: EmployeeMini | None = None
    employment_status: EmploymentStatus
    hire_date: date | None = None

    # ── Faqat to'liq ko'rinishda ──
    user_id: int | None = None
    birth_date: date | None = None
    birth_place: str | None = None
    nationality: str | None = None
    citizenship: str | None = None
    marital_status: MaritalStatus | None = None
    children_count: int | None = None
    pinfl: str | None = None
    inn: str | None = None
    passport_series: str | None = None
    passport_number: str | None = None
    passport_issued_by: str | None = None
    passport_issued_date: date | None = None
    passport_expiry_date: date | None = None
    driver_license_number: str | None = None
    driver_license_categories: str | None = None
    phone_secondary: str | None = None
    personal_email: str | None = None
    region: str | None = None
    district: str | None = None
    address_registered: str | None = None
    address_actual: str | None = None
    employment_type: EmploymentType | None = None
    probation_end_date: date | None = None
    contract_number: str | None = None
    contract_date: date | None = None
    contract_end_date: date | None = None
    work_schedule: str | None = None
    rate: Decimal | None = None
    salary: Decimal | None = None
    salary_currency: str | None = None
    dismissal_date: date | None = None
    dismissal_reason: str | None = None
    education_level: EducationLevel | None = None
    education_institution: str | None = None
    specialty: str | None = None
    graduation_year: int | None = None
    academic_degree: str | None = None
    languages: str | None = None
    bank_name: str | None = None
    bank_account: str | None = None
    bank_mfo: str | None = None
    military_status: MilitaryStatus | None = None
    military_rank: str | None = None
    emergency_contact_name: str | None = None
    emergency_contact_phone: str | None = None
    emergency_contact_relation: str | None = None
    notes: str | None = None
    extra: dict[str, Any] | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


# Ma'lumotnoma (hamma ko'radigan) maydonlar
DIRECTORY_FIELDS = (
    "id",
    "employee_number",
    "full_name",
    "last_name",
    "first_name",
    "middle_name",
    "gender",
    "photo_url",
    "phone",
    "work_phone",
    "internal_phone",
    "email",
    "telegram_username",
    "office_location",
    "branch_id",
    "department_id",
    "position_id",
    "manager_id",
    "branch",
    "department",
    "position",
    "manager",
    "employment_status",
    "hire_date",
)


class ImportRowError(ReadSchema):
    row: int
    message: str


class ImportReport(ReadSchema):
    total: int
    created: int
    updated: int
    failed: int
    dry_run: bool
    errors: list[ImportRowError]
