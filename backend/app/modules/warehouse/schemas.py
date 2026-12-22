"""Ombor sxemalari."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.core.schemas import InputSchema, ReadSchema
from app.modules.employees.schemas import DepartmentMini, EmployeeMini
from app.modules.users.schemas import UserMini
from app.modules.warehouse.models import MovementKind


class WarehouseIn(InputSchema):
    name: str = Field(min_length=1, max_length=255)
    address: str | None = Field(None, max_length=255)
    is_active: bool = True


class WarehouseMini(ReadSchema):
    id: int
    name: str


class WarehouseRead(WarehouseMini):
    address: str | None
    is_active: bool


class ProductIn(InputSchema):
    name: str = Field(min_length=1, max_length=255)
    sku: str | None = Field(None, max_length=64)  # bo'sh — avtomatik
    category: str | None = Field(None, max_length=100)
    unit: str = Field("dona", min_length=1, max_length=16)
    price: Decimal | None = Field(None, ge=0, max_digits=14, decimal_places=2)
    min_quantity: Decimal | None = Field(None, ge=0, max_digits=14, decimal_places=3)
    notes: str | None = Field(None, max_length=5000)
    is_active: bool = True


class ProductMini(ReadSchema):
    id: int
    name: str
    sku: str
    unit: str


class BalanceRead(BaseModel):
    warehouse: WarehouseMini
    quantity: Decimal


class ProductRead(ProductMini):
    category: str | None
    price: Decimal | None
    min_quantity: Decimal | None
    notes: str | None
    is_active: bool
    quantity: Decimal = Decimal(0)  # barcha (yoki tanlangan) ombordagi qoldiq
    is_low: bool = False


class ProductDetail(ProductRead):
    balances: list[BalanceRead] = []


class MovementIn(InputSchema):
    kind: MovementKind
    product_id: int
    warehouse_id: int
    to_warehouse_id: int | None = None
    # «Tuzatish»da — sanab chiqilgan haqiqiy qoldiq
    quantity: Decimal = Field(ge=0, max_digits=14, decimal_places=3)
    price: Decimal | None = Field(None, ge=0, max_digits=14, decimal_places=2)
    partner: str | None = Field(None, max_length=255)
    document_no: str | None = Field(None, max_length=64)
    employee_id: int | None = None
    department_id: int | None = None
    note: str | None = Field(None, max_length=2000)


class MovementRead(ReadSchema):
    id: int
    kind: MovementKind
    product: ProductMini
    warehouse: WarehouseMini
    to_warehouse: WarehouseMini | None
    quantity: Decimal
    balance_after: Decimal
    price: Decimal | None
    partner: str | None
    document_no: str | None
    employee: EmployeeMini | None
    department: DepartmentMini | None
    note: str | None
    actor: UserMini | None
    created_at: datetime


class WarehouseSummary(BaseModel):
    products: int
    low: int
    value: Decimal  # qoldiq × oxirgi narx
    categories: list[str]
    units: list[str]


class LabelsIn(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=200)


class ProductLabel(BaseModel):
    id: int
    sku: str
    name: str
    svg: str
