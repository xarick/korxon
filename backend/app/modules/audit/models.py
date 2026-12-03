"""Audit jurnali: kim, qachon, qaysi IP'dan, nimani o'zgartirdi."""

from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, Integer, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, utcnow


class AuditLog(Base):
    __tablename__ = "audit_log"
    __table_args__ = (Index("ix_audit_log_entity", "entity_type", "entity_id"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), index=True
    )
    actor_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    # Foydalanuvchi keyin o'chirilsa ham kim qilgani ko'rinib tursin
    actor_name: Mapped[str | None] = mapped_column(String(255))
    # create | update | delete | login | login_failed
    action: Mapped[str] = mapped_column(String(16), index=True)
    entity_type: Mapped[str | None] = mapped_column(String(64))  # jadval nomi
    entity_id: Mapped[int | None] = mapped_column(Integer)
    entity_label: Mapped[str | None] = mapped_column(String(255))
    # {"maydon": [eski, yangi]} — yaratishda eski qiymat null
    changes: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    ip: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(String(255))
