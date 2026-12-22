"""Ombor: mahsulotlar, qoldiq va harakatlar (kirim, chiqim, ko'chirish, tuzatish).

Harakat o'chirilmaydi va tahrirlanmaydi — xato bo'lsa teskari harakat yoki tuzatish yoziladi.
Qoldiq (`StockBalance`) har harakat bilan bir tranzaksiyada yangilanadi.
"""

from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Numeric, String, Text, func, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin, enum_column, utcnow
from app.modules.employees.models import Employee
from app.modules.organization.models import Department
from app.modules.users.models import User


class MovementKind(StrEnum):
    IN = "in"
    OUT = "out"
    TRANSFER = "transfer"  # bir ombordan boshqasiga
    ADJUST = "adjust"  # inventarizatsiya: haqiqiy qoldiq kiritiladi


class Warehouse(Base):
    __tablename__ = "warehouses"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    address: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())


class WarehouseProduct(TimestampMixin, Base):
    __tablename__ = "warehouse_products"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), index=True)
    sku: Mapped[str] = mapped_column(String(64), unique=True)  # artikul (QR kodda ham shu)
    category: Mapped[str | None] = mapped_column(String(100), index=True)
    unit: Mapped[str] = mapped_column(String(16), default="dona", server_default="dona")
    price: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))  # oxirgi kirim narxi
    # Umumiy qoldiq shundan kamaysa — ogohlantirish
    min_quantity: Mapped[Decimal | None] = mapped_column(Numeric(14, 3))
    notes: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())


class StockBalance(Base):
    __tablename__ = "stock_balances"
    __table_args__ = (CheckConstraint("quantity >= 0", name="not_negative"),)

    product_id: Mapped[int] = mapped_column(
        ForeignKey("warehouse_products.id", ondelete="CASCADE"), primary_key=True
    )
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"), primary_key=True)
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), default=0, server_default="0")


class StockMovement(Base):
    __tablename__ = "stock_movements"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[MovementKind] = mapped_column(enum_column(MovementKind), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("warehouse_products.id"), index=True)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"), index=True)
    to_warehouse_id: Mapped[int | None] = mapped_column(ForeignKey("warehouses.id"))
    # Har doim musbat; «tuzatish»da farq (manfiy ham bo'lishi mumkin)
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3))
    balance_after: Mapped[Decimal] = mapped_column(Numeric(14, 3))  # shu ombordagi qoldiq
    price: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    partner: Mapped[str | None] = mapped_column(String(255))  # yetkazib beruvchi yoki oluvchi
    document_no: Mapped[str | None] = mapped_column(String(64))  # yuk xati, faktura
    employee_id: Mapped[int | None] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"))
    department_id: Mapped[int | None] = mapped_column(
        ForeignKey("departments.id", ondelete="SET NULL")
    )
    note: Mapped[str | None] = mapped_column(Text)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), index=True
    )

    product: Mapped[WarehouseProduct] = relationship(lazy="raise")
    warehouse: Mapped[Warehouse] = relationship(foreign_keys=[warehouse_id], lazy="raise")
    to_warehouse: Mapped[Warehouse | None] = relationship(
        foreign_keys=[to_warehouse_id], lazy="raise"
    )
    employee: Mapped[Employee | None] = relationship(lazy="raise")
    department: Mapped[Department | None] = relationship(lazy="raise")
    actor: Mapped[User | None] = relationship(lazy="raise")
