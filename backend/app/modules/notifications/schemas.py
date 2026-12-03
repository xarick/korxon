"""Bildirishnoma sxemalari."""

from datetime import datetime

from pydantic import BaseModel

from app.core.schemas import ReadSchema


class NotificationRead(ReadSchema):
    id: int
    type: str
    title: str
    message: str | None
    link: str | None
    is_read: bool
    created_at: datetime


class UnreadCount(BaseModel):
    count: int


class TelegramLink(BaseModel):
    url: str
    expires_in: int
