"""Onboarding / offboarding sxemalari."""

from datetime import date, datetime

from pydantic import BaseModel, Field

from app.core.schemas import InputSchema, ReadSchema
from app.modules.employees.schemas import EmployeeMini
from app.modules.onboarding.models import AssigneeKind, ProcessKind, ProcessStatus, StepAction
from app.modules.users.schemas import UserMini


class TemplateStepIn(InputSchema):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(None, max_length=5000)
    action: StepAction = StepAction.NONE
    course_id: int | None = None
    assignee_kind: AssigneeKind = AssigneeKind.INITIATOR
    assignee_id: int | None = None
    # Boshlanish sanasidan necha kun keyin (bo'shashda manfiy — oldin)
    due_days: int = Field(0, ge=-365, le=365)


class TemplateIn(InputSchema):
    kind: ProcessKind
    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(None, max_length=5000)
    is_active: bool = True
    auto_start: bool = False
    steps: list[TemplateStepIn] = Field(min_length=1, max_length=100)


class TemplateStepRead(ReadSchema):
    title: str
    description: str | None
    action: StepAction
    course_id: int | None
    assignee_kind: AssigneeKind
    assignee: UserMini | None
    due_days: int


class TemplateRead(ReadSchema):
    id: int
    kind: ProcessKind
    name: str
    description: str | None
    is_active: bool
    auto_start: bool
    steps: list[TemplateStepRead]


class StartIn(InputSchema):
    template_id: int
    employee_id: int
    start_date: date


class CourseMini(ReadSchema):
    id: int
    title: str


class StepRead(ReadSchema):
    id: int
    title: str
    description: str | None
    action: StepAction
    course: CourseMini | None
    assignee: UserMini | None
    due_date: date
    done_at: datetime | None
    done_by: UserMini | None
    note: str | None
    can_complete: bool = False


class ProcessRow(BaseModel):
    id: int
    kind: ProcessKind
    name: str
    status: ProcessStatus
    employee: EmployeeMini
    start_date: date
    steps_total: int
    steps_done: int
    overdue: int
    completed_at: datetime | None


class ProcessDetail(ProcessRow):
    created_by: UserMini | None
    steps: list[StepRead]
    # Xodimda qolgan aktivlar (bo'shashda)
    assets_left: int = 0


class MyStep(StepRead):
    process_id: int
    kind: ProcessKind
    employee: EmployeeMini


class CompleteIn(InputSchema):
    note: str | None = Field(None, max_length=2000)


class StepUpdate(InputSchema):
    """Mas'ul yoki muddatni almashtirish (boshqaruvchi)."""

    assignee_id: int | None = None
    due_date: date | None = None
