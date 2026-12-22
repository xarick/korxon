"""Hujjatlar: shablonlar, buyruq/shartnoma/ma'lumotnomalar va «tanishdim» belgisi.

Shablon ikki xil: matnli (portalda yoziladi, Word va PDF chiqadi) yoki tayyor `.docx` fayl
(blanka bilan, faqat Word chiqadi). Ikkalasida ham `{{xodim}}` kabi o'zgaruvchilar bor.
"""

from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, Text, false, true
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin, enum_column
from app.modules.access.audience import AudienceMixin
from app.modules.employees.models import Employee
from app.modules.users.models import User


class DocumentKind(StrEnum):
    ORDER = "order"  # buyruq
    CONTRACT = "contract"  # shartnoma
    REFERENCE = "reference"  # ma'lumotnoma
    POLICY = "policy"  # nizom, ichki tartib
    OTHER = "other"


class DocumentStatus(StrEnum):
    DRAFT = "draft"
    ISSUED = "issued"
    CANCELLED = "cancelled"


class DocumentTemplate(TimestampMixin, Base):
    __tablename__ = "document_templates"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    kind: Mapped[DocumentKind] = mapped_column(enum_column(DocumentKind), index=True)
    description: Mapped[str | None] = mapped_column(Text)
    body: Mapped[str | None] = mapped_column(Text)
    file_key: Mapped[str | None] = mapped_column(String(255))  # .docx shablon
    file_name: Mapped[str | None] = mapped_column(String(255))
    number_prefix: Mapped[str | None] = mapped_column(String(16))  # "B-" → B-12/2026
    requires_ack: Mapped[bool] = mapped_column(default=True, server_default=true())
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())


class Document(AudienceMixin, TimestampMixin, Base):
    """Hujjat. Auditoriya — xodimning o'zidan tashqari yana kim tanishishi kerak."""

    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[DocumentKind] = mapped_column(enum_column(DocumentKind), index=True)
    status: Mapped[DocumentStatus] = mapped_column(
        enum_column(DocumentStatus),
        default=DocumentStatus.DRAFT,
        server_default=DocumentStatus.DRAFT.value,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255))
    number: Mapped[str | None] = mapped_column(String(64))  # chiqarilganda beriladi
    number_prefix: Mapped[str | None] = mapped_column(String(16))
    seq: Mapped[int | None] = mapped_column(Integer)
    doc_date: Mapped[date] = mapped_column(Date, index=True)
    body: Mapped[str | None] = mapped_column(Text)
    file_key: Mapped[str | None] = mapped_column(String(255))  # .docx shablondan to'ldirilgan
    # Avtomatik o'zgaruvchilardan tashqari qo'lda kiritilganlari
    values: Mapped[dict[str, str]] = mapped_column(JSONB, default=dict, server_default="{}")
    requires_ack: Mapped[bool] = mapped_column(default=False, server_default=false())
    template_id: Mapped[int | None] = mapped_column(
        ForeignKey("document_templates.id", ondelete="SET NULL"), index=True
    )
    employee_id: Mapped[int | None] = mapped_column(
        ForeignKey("employees.id", ondelete="SET NULL"), index=True
    )
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    issued_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancel_reason: Mapped[str | None] = mapped_column(Text)

    employee: Mapped[Employee | None] = relationship(lazy="raise")
    created_by: Mapped[User | None] = relationship(lazy="raise")


class DocumentRecipient(Base):
    """Hujjat kimga yuborilgan va u qachon «tanishdim» degan."""

    __tablename__ = "document_recipients"

    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ip_address: Mapped[str | None] = mapped_column(String(64))

    user: Mapped[User] = relationship(lazy="raise")
