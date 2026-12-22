"""Helpdesk: xodimlarning IT, xo'jalik va boshqa bo'limlarga murojaatlari.

Har bir murojaat turi bitta bo'limga biriktiriladi. Shu bo'lim (va ichki bo'limlari) xodimlari
ijrochi hisoblanadi: navbatni ko'radi, o'ziga oladi, javob yozadi.
"""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, ForeignKey, SmallInteger, String, Text, func, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin, enum_column, utcnow
from app.modules.assets.models import Asset
from app.modules.organization.models import Department
from app.modules.users.models import User


class TicketPriority(StrEnum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


class TicketStatus(StrEnum):
    NEW = "new"
    IN_PROGRESS = "in_progress"
    WAITING = "waiting"  # murojaatchidan javob kutilmoqda
    RESOLVED = "resolved"  # hal qilindi, murojaatchi tasdiqlashi mumkin
    CLOSED = "closed"


class TicketEventKind(StrEnum):
    COMMENT = "comment"
    INTERNAL = "internal"  # faqat ijrochilar ko'radi
    STATUS = "status"  # body — yangi holat
    ASSIGNED = "assigned"  # body — ijrochi ismi


class HelpdeskCategory(Base):
    __tablename__ = "helpdesk_categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    name_uz: Mapped[str] = mapped_column(String(100))
    name_ru: Mapped[str | None] = mapped_column(String(100))
    department_id: Mapped[int | None] = mapped_column(
        ForeignKey("departments.id", ondelete="SET NULL"), index=True
    )
    # Shuncha soat ichida hal qilinishi kerak
    sla_hours: Mapped[int | None] = mapped_column(SmallInteger)
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())

    department: Mapped[Department | None] = relationship(lazy="raise")


class HelpdeskTicket(TimestampMixin, Base):
    __tablename__ = "helpdesk_tickets"

    id: Mapped[int] = mapped_column(primary_key=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("helpdesk_categories.id"), index=True)
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    location: Mapped[str | None] = mapped_column(String(255))  # xona, qavat
    priority: Mapped[TicketPriority] = mapped_column(
        enum_column(TicketPriority),
        default=TicketPriority.NORMAL,
        server_default=TicketPriority.NORMAL.value,
    )
    status: Mapped[TicketStatus] = mapped_column(
        enum_column(TicketStatus),
        default=TicketStatus.NEW,
        server_default=TicketStatus.NEW.value,
        index=True,
    )
    requester_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    assignee_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    asset_id: Mapped[int | None] = mapped_column(ForeignKey("assets.id", ondelete="SET NULL"))
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rating: Mapped[int | None] = mapped_column(SmallInteger)  # 1–5
    rating_comment: Mapped[str | None] = mapped_column(Text)

    category: Mapped[HelpdeskCategory] = relationship(lazy="raise")
    requester: Mapped[User | None] = relationship(foreign_keys=[requester_id], lazy="raise")
    assignee: Mapped[User | None] = relationship(foreign_keys=[assignee_id], lazy="raise")
    asset: Mapped[Asset | None] = relationship(lazy="raise")


class HelpdeskEvent(Base):
    """Murojaat tasmasi: yozishmalar va holat o'zgarishlari."""

    __tablename__ = "helpdesk_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    ticket_id: Mapped[int] = mapped_column(
        ForeignKey("helpdesk_tickets.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[TicketEventKind] = mapped_column(enum_column(TicketEventKind))
    author_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now()
    )

    author: Mapped[User | None] = relationship(lazy="raise")
