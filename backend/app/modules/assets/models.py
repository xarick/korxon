"""Aktivlar va inventar: kompyuter, jihoz, mebel, transport — kimda, qayerda, qanday holatda.

Har bir harakat (berish, qaytarish, ta'mirga yuborish, hisobdan chiqarish) `AssetEvent`
sifatida yoziladi — aktivning to'liq tarixi saqlanadi.
"""

from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import Date, DateTime, ForeignKey, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin, enum_column, utcnow

if TYPE_CHECKING:
    from app.modules.employees.models import Employee
    from app.modules.organization.models import Branch, Department
    from app.modules.users.models import User


class AssetCategory(StrEnum):
    COMPUTER = "computer"
    LAPTOP = "laptop"
    MONITOR = "monitor"
    PERIPHERAL = "peripheral"  # klaviatura, sichqoncha, quloqchin
    PHONE = "phone"
    PRINTER = "printer"
    NETWORK = "network"  # router, switch
    FURNITURE = "furniture"
    VEHICLE = "vehicle"
    TOOL = "tool"
    OTHER = "other"


class AssetStatus(StrEnum):
    IN_STOCK = "in_stock"  # omborda, bo'sh
    IN_USE = "in_use"  # xodimga berilgan
    REPAIR = "repair"  # ta'mirda
    WRITTEN_OFF = "written_off"  # hisobdan chiqarilgan
    LOST = "lost"  # yo'qolgan


class AssetEventKind(StrEnum):
    CREATED = "created"
    ASSIGNED = "assigned"
    RETURNED = "returned"
    REPAIR = "repair"
    WRITTEN_OFF = "written_off"
    LOST = "lost"
    RESTORED = "restored"  # ta'mirdan / yo'qolgandan omborga qaytdi


class Asset(TimestampMixin, Base):
    """Aktiv (inventar birligi)."""

    __tablename__ = "assets"

    id: Mapped[int] = mapped_column(primary_key=True)
    inventory_number: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(255), index=True)
    category: Mapped[AssetCategory] = mapped_column(enum_column(AssetCategory), index=True)
    status: Mapped[AssetStatus] = mapped_column(
        enum_column(AssetStatus),
        default=AssetStatus.IN_STOCK,
        server_default=AssetStatus.IN_STOCK.value,
        index=True,
    )
    brand: Mapped[str | None] = mapped_column(String(100))
    model: Mapped[str | None] = mapped_column(String(100))
    serial_number: Mapped[str | None] = mapped_column(String(100), index=True)
    purchase_date: Mapped[date | None] = mapped_column(Date)
    purchase_price: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    currency: Mapped[str] = mapped_column(String(3), default="UZS", server_default="UZS")
    warranty_until: Mapped[date | None] = mapped_column(Date)
    branch_id: Mapped[int | None] = mapped_column(
        ForeignKey("branches.id", ondelete="SET NULL"), index=True
    )
    department_id: Mapped[int | None] = mapped_column(
        ForeignKey("departments.id", ondelete="SET NULL"), index=True
    )
    location: Mapped[str | None] = mapped_column(String(255))  # xona, qavat
    # Hozir kimda (status = in_use)
    holder_id: Mapped[int | None] = mapped_column(
        ForeignKey("employees.id", ondelete="SET NULL"), index=True
    )
    assigned_at: Mapped[date | None] = mapped_column(Date)
    notes: Mapped[str | None] = mapped_column(Text)

    holder: Mapped["Employee | None"] = relationship(lazy="raise")
    branch: Mapped["Branch | None"] = relationship(lazy="raise")
    department: Mapped["Department | None"] = relationship(lazy="raise")


class AssetEvent(Base):
    """Aktiv tarixidagi bitta voqea."""

    __tablename__ = "asset_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id", ondelete="CASCADE"), index=True)
    kind: Mapped[AssetEventKind] = mapped_column(enum_column(AssetEventKind))
    employee_id: Mapped[int | None] = mapped_column(
        ForeignKey("employees.id", ondelete="SET NULL"), index=True
    )
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), index=True
    )

    employee: Mapped["Employee | None"] = relationship(lazy="raise")
    actor: Mapped["User | None"] = relationship(lazy="raise")
