"""Hujjat sxemalari."""

from datetime import date, datetime

from pydantic import BaseModel, Field

from app.core.schemas import InputSchema, ReadSchema
from app.modules.access.audience import AudienceIn, AudienceRead
from app.modules.documents.models import DocumentKind, DocumentStatus
from app.modules.employees.schemas import EmployeeMini
from app.modules.users.schemas import UserMini

MAX_BODY = 100_000


class TemplateIn(InputSchema):
    name: str = Field(min_length=1, max_length=255)
    kind: DocumentKind
    description: str | None = Field(None, max_length=2000)
    body: str | None = Field(None, max_length=MAX_BODY)
    number_prefix: str | None = Field(None, max_length=16)
    requires_ack: bool = True
    is_active: bool = True


class TemplateRead(ReadSchema):
    id: int
    name: str
    kind: DocumentKind
    description: str | None
    body: str | None
    file_name: str | None
    number_prefix: str | None
    requires_ack: bool
    is_active: bool
    # Hujjat yaratishda qo'lda to'ldiriladigan o'zgaruvchilar
    fields: list[str] = []


class Variable(BaseModel):
    key: str
    label: str
    employee: bool  # xodim tanlanishi kerak


class DocumentCreate(InputSchema):
    template_id: int | None = None
    kind: DocumentKind = DocumentKind.OTHER  # shablonsiz yaratilganda
    title: str = Field(min_length=1, max_length=255)
    doc_date: date
    body: str | None = Field(None, max_length=MAX_BODY)  # shablonsiz yaratilganda
    # Bir nechta xodim tanlansa — har biriga alohida hujjat
    employee_ids: list[int] = Field(default=[], max_length=100)
    values: dict[str, str] = {}
    requires_ack: bool = False
    audience: AudienceIn = AudienceIn(all=False)


class DocumentUpdate(InputSchema):
    title: str | None = Field(None, min_length=1, max_length=255)
    doc_date: date | None = None
    body: str | None = Field(None, min_length=1, max_length=MAX_BODY)
    requires_ack: bool | None = None
    audience: AudienceIn | None = None


class IssueIn(InputSchema):
    number: str | None = Field(None, max_length=64)  # bo'sh — avtomatik


class CancelIn(InputSchema):
    reason: str = Field(min_length=1, max_length=2000)


class DocumentRow(ReadSchema):
    id: int
    kind: DocumentKind
    status: DocumentStatus
    title: str
    number: str | None
    doc_date: date
    requires_ack: bool
    employee: EmployeeMini | None
    created_at: datetime
    issued_at: datetime | None
    # Menga yuborilgan bo'lsa
    is_recipient: bool = False
    acknowledged_at: datetime | None = None
    # Boshqaruvchi uchun
    recipients_count: int | None = None
    acknowledged_count: int | None = None


class RecipientRead(ReadSchema):
    user: UserMini
    acknowledged_at: datetime | None


class DocumentDetail(DocumentRow):
    text: str  # ko'rsatiladigan matn (raqam va sana qo'yilgan)
    body: str | None = None  # tahrirlanadigan asl matn (boshqaruvchi, qoralama)
    has_pdf: bool
    unfilled: list[str] = []
    cancel_reason: str | None
    created_by: UserMini | None
    audience: AudienceRead | None = None
    recipients: list[RecipientRead] = []
