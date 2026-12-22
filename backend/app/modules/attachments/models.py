"""Biriktirilgan fayllar: vazifa, e'lon, ariza, hujjat, maqola, murojaat va darslarga.

Fayl diskda (`settings.storage_dir`) saqlanadi, bazada — faqat ma'lumoti. Kim ko'rishi va
yuklashi egasining (vazifa, e'lon, ariza) qoidalaridan olinadi.
"""

from enum import StrEnum

from sqlalchemy import ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin, enum_column
from app.modules.users.models import User


class OwnerType(StrEnum):
    TASK = "task"
    ANNOUNCEMENT = "announcement"
    REQUEST = "request"
    DOCUMENT = "document"  # imzolangan nusxa, ilovalar
    ARTICLE = "article"
    TICKET = "ticket"
    LESSON = "lesson"


class Attachment(TimestampMixin, Base):
    __tablename__ = "attachments"
    __table_args__ = (Index("ix_attachments_owner", "owner_type", "owner_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_type: Mapped[OwnerType] = mapped_column(enum_column(OwnerType))
    owner_id: Mapped[int] = mapped_column(Integer)
    filename: Mapped[str] = mapped_column(String(255))  # foydalanuvchi yuklagan nom
    content_type: Mapped[str] = mapped_column(String(127))
    size: Mapped[int] = mapped_column(Integer)
    # storage_dir ichidagi nisbiy yo'l: "task/2026/12/<uuid>.pdf"
    storage_key: Mapped[str] = mapped_column(String(255), unique=True)
    uploaded_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )

    uploaded_by: Mapped[User | None] = relationship(lazy="raise")
