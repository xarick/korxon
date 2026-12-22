"""Helpdesk sxemalari."""

from datetime import datetime

from pydantic import BaseModel, Field

from app.core.schemas import InputSchema, ReadSchema
from app.modules.employees.schemas import DepartmentMini
from app.modules.helpdesk.models import TicketEventKind, TicketPriority, TicketStatus
from app.modules.users.schemas import UserMini


class CategoryIn(InputSchema):
    name_uz: str = Field(min_length=1, max_length=100)
    name_ru: str | None = Field(None, max_length=100)
    department_id: int
    sla_hours: int | None = Field(None, ge=1, le=2000)
    is_active: bool = True


class CategoryMini(ReadSchema):
    id: int
    name_uz: str
    name_ru: str | None


class CategoryRead(CategoryMini):
    department: DepartmentMini | None
    sla_hours: int | None
    is_active: bool


class TicketCreate(InputSchema):
    category_id: int
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(None, max_length=10_000)
    location: str | None = Field(None, max_length=255)
    priority: TicketPriority = TicketPriority.NORMAL
    asset_id: int | None = None  # o'zidagi aktiv (masalan, buzilgan noutbuk)


class TicketUpdate(InputSchema):
    """Ijrochi tomoni: kimga, qaysi turga, qanchalik shoshilinch."""

    assignee_id: int | None = None
    category_id: int | None = None
    priority: TicketPriority | None = None


class StatusIn(InputSchema):
    status: TicketStatus
    comment: str | None = Field(None, max_length=5000)


class CommentIn(InputSchema):
    body: str = Field(min_length=1, max_length=10_000)
    internal: bool = False


class RatingIn(InputSchema):
    rating: int = Field(ge=1, le=5)
    comment: str | None = Field(None, max_length=2000)


class AssetMini(ReadSchema):
    id: int
    name: str
    inventory_number: str


class TicketRow(ReadSchema):
    id: int
    title: str
    category: CategoryMini
    priority: TicketPriority
    status: TicketStatus
    requester: UserMini | None
    assignee: UserMini | None
    due_at: datetime | None
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None
    rating: int | None
    is_overdue: bool = False


class EventRead(ReadSchema):
    id: int
    kind: TicketEventKind
    author: UserMini | None
    body: str
    created_at: datetime


class TicketDetail(TicketRow):
    description: str | None
    location: str | None
    asset: AssetMini | None
    rating_comment: str | None
    events: list[EventRead] = []
    is_agent: bool = False
    can_rate: bool = False


class HelpdeskAccess(BaseModel):
    """Menyu uchun: men ijrochimanmi."""

    is_agent: bool
    can_manage: bool


class HelpdeskStats(BaseModel):
    open: int
    unassigned: int
    overdue: int
    resolved_30d: int
    avg_hours: float | None  # oxirgi 30 kunda hal qilish vaqti
    avg_rating: float | None
