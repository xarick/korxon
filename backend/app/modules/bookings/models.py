"""Bron qilish: majlis xonalari, xizmat mashinalari, umumiy jihozlar (proyektor va h.k.).

Bir resursga vaqtlar ustma-ust tushmaydi: bron qilishda resurs qatori qulflanadi
(`SELECT ... FOR UPDATE`) va to'qnashuv tekshiriladi — bir vaqtda ikki kishi bir xil
vaqtni olib qo'ya olmaydi.
"""

from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, SmallInteger, String, Text, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin, enum_column

if TYPE_CHECKING:
    from app.modules.users.models import User


class ResourceKind(StrEnum):
    ROOM = "room"
    VEHICLE = "vehicle"
    EQUIPMENT = "equipment"


class BookingResource(TimestampMixin, Base):
    """Bron qilinadigan narsa."""

    __tablename__ = "booking_resources"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    kind: Mapped[ResourceKind] = mapped_column(enum_column(ResourceKind), index=True)
    description: Mapped[str | None] = mapped_column(Text)
    location: Mapped[str | None] = mapped_column(String(255))
    capacity: Mapped[int | None] = mapped_column(SmallInteger)  # o'rindiqlar soni
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())


class Booking(TimestampMixin, Base):
    """Bron: [start_at, end_at) oralig'i."""

    __tablename__ = "bookings"
    __table_args__ = (Index("ix_bookings_resource_period", "resource_id", "start_at", "end_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    resource_id: Mapped[int] = mapped_column(ForeignKey("booking_resources.id", ondelete="CASCADE"))
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    title: Mapped[str] = mapped_column(String(255))
    note: Mapped[str | None] = mapped_column(Text)
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    resource: Mapped[BookingResource] = relationship(lazy="raise")
    user: Mapped["User | None"] = relationship(lazy="raise")
