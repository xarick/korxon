"""Yuborilgan eslatmalar jurnali."""

from datetime import datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, utcnow


class ReminderLog(Base):
    """Har bir eslatma bir marta yuborilsin: kalit — nima haqida va qaysi bosqichda."""

    __tablename__ = "reminder_log"

    key: Mapped[str] = mapped_column(String(200), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), index=True
    )
