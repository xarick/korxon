"""E'lon sxemalari."""

from datetime import datetime

from pydantic import BaseModel, Field

from app.core.schemas import InputSchema
from app.modules.access.audience import AudienceIn, AudienceRead
from app.modules.users.schemas import UserMini


class AnnouncementCreate(InputSchema):
    title: str = Field(min_length=1, max_length=255)
    body: str = Field(min_length=1, max_length=50000)
    is_pinned: bool = False
    is_important: bool = False
    expires_at: datetime | None = None
    audience: AudienceIn = AudienceIn()


class AnnouncementUpdate(InputSchema):
    title: str | None = Field(None, min_length=1, max_length=255)
    body: str | None = Field(None, min_length=1, max_length=50000)
    is_pinned: bool | None = None
    is_important: bool | None = None
    expires_at: datetime | None = None
    audience: AudienceIn | None = None


class AnnouncementOut(BaseModel):
    id: int
    title: str
    body: str
    is_pinned: bool
    is_important: bool
    expires_at: datetime | None
    is_expired: bool
    author: UserMini | None
    created_at: datetime
    updated_at: datetime
    is_read: bool
    # Faqat boshqaruvchilar uchun
    audience: AudienceRead | None = None
    read_count: int | None = None


class AnnouncementStats(BaseModel):
    audience_count: int
    read_count: int
    not_read: list[UserMini]


class UnreadCount(BaseModel):
    count: int
