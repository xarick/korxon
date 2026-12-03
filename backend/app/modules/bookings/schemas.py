"""Bron qilish sxemalari."""

from datetime import datetime

from pydantic import Field

from app.core.schemas import InputSchema, ReadSchema
from app.modules.bookings.models import ResourceKind
from app.modules.users.schemas import UserMini


class ResourceIn(InputSchema):
    name: str = Field(min_length=1, max_length=255)
    kind: ResourceKind
    description: str | None = Field(None, max_length=2000)
    location: str | None = Field(None, max_length=255)
    capacity: int | None = Field(None, ge=1, le=10000)
    is_active: bool = True


class ResourceRead(ReadSchema):
    id: int
    name: str
    kind: ResourceKind
    description: str | None
    location: str | None
    capacity: int | None
    is_active: bool


class BookingIn(InputSchema):
    resource_id: int
    title: str = Field(min_length=1, max_length=255)
    note: str | None = Field(None, max_length=2000)
    start_at: datetime
    end_at: datetime


class BookingRead(ReadSchema):
    id: int
    resource_id: int
    title: str
    note: str | None
    start_at: datetime
    end_at: datetime
    user: UserMini | None
    can_cancel: bool = False


class MyBooking(BookingRead):
    resource: ResourceRead
