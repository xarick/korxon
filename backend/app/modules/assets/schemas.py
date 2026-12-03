"""Aktivlar sxemalari."""

from datetime import date, datetime
from decimal import Decimal

from pydantic import Field

from app.core.schemas import InputSchema, ReadSchema
from app.modules.assets.models import AssetCategory, AssetEventKind, AssetStatus
from app.modules.employees.schemas import BranchMini, DepartmentMini, EmployeeMini
from app.modules.users.schemas import UserMini


class AssetFields(InputSchema):
    name: str | None = Field(None, min_length=1, max_length=255)
    inventory_number: str | None = Field(None, max_length=32)
    category: AssetCategory | None = None
    brand: str | None = Field(None, max_length=100)
    model: str | None = Field(None, max_length=100)
    serial_number: str | None = Field(None, max_length=100)
    purchase_date: date | None = None
    purchase_price: Decimal | None = Field(None, ge=0, max_digits=14, decimal_places=2)
    currency: str | None = Field(None, pattern=r"^[A-Z]{3}$")
    warranty_until: date | None = None
    branch_id: int | None = None
    department_id: int | None = None
    location: str | None = Field(None, max_length=255)
    notes: str | None = Field(None, max_length=5000)


class AssetCreate(AssetFields):
    name: str = Field(min_length=1, max_length=255)
    category: AssetCategory
    # Bo'sh qoldirilsa avtomatik: INV-00001
    inventory_number: str | None = Field(None, max_length=32)
    # Yaratishda darhol xodimga berish
    holder_id: int | None = None


class AssetUpdate(AssetFields):
    pass


class AssignIn(InputSchema):
    employee_id: int
    note: str | None = Field(None, max_length=2000)


class StatusIn(InputSchema):
    """Omborga qaytarish, ta'mirga yuborish, yo'qolgan yoki hisobdan chiqarilgan deb belgilash."""

    status: AssetStatus
    note: str | None = Field(None, max_length=2000)


class LabelsIn(InputSchema):
    ids: list[int] = Field(min_length=1, max_length=200)


class AssetRead(ReadSchema):
    id: int
    inventory_number: str
    name: str
    category: AssetCategory
    status: AssetStatus
    brand: str | None
    model: str | None
    serial_number: str | None
    purchase_date: date | None
    # Narx va izoh faqat aktivlarni boshqaradiganlarga ko'rinadi
    purchase_price: Decimal | None
    currency: str
    warranty_until: date | None
    branch: BranchMini | None
    department: DepartmentMini | None
    location: str | None
    holder: EmployeeMini | None
    assigned_at: date | None
    notes: str | None
    created_at: datetime


class AssetEventRead(ReadSchema):
    id: int
    kind: AssetEventKind
    employee: EmployeeMini | None
    actor: UserMini | None
    note: str | None
    created_at: datetime


class AssetDetail(AssetRead):
    events: list[AssetEventRead] = []
    can_manage: bool = False


class AssetSummary(ReadSchema):
    total: int
    by_status: dict[AssetStatus, int]
    by_category: dict[AssetCategory, int]
    value: dict[str, Decimal]  # valyuta → jami narx (hisobdan chiqarilganlarsiz)
    warranty_expiring: int  # 30 kun ichida kafolati tugaydiganlar


class Label(ReadSchema):
    id: int
    inventory_number: str
    name: str
    svg: str  # QR kod (aktiv sahifasiga havola)
