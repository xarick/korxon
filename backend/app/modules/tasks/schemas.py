"""Vazifalar sxemalari."""

from datetime import date, datetime

from pydantic import Field

from app.core.schemas import InputSchema, ReadSchema
from app.modules.employees.schemas import DepartmentMini
from app.modules.tasks.models import TaskPriority, TaskStatus
from app.modules.users.schemas import UserMini


class TaskCreate(InputSchema):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(None, max_length=20000)
    status: TaskStatus = TaskStatus.TODO
    priority: TaskPriority = TaskPriority.MEDIUM
    due_date: date | None = None
    assignee_id: int | None = None
    department_id: int | None = None


class TaskUpdate(InputSchema):
    title: str | None = Field(None, min_length=1, max_length=255)
    description: str | None = Field(None, max_length=20000)
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    due_date: date | None = None
    assignee_id: int | None = None
    department_id: int | None = None


class TaskMove(InputSchema):
    """Kartochkani boshqa ustunga yoki ustun ichida boshqa joyga ko'chirish."""

    status: TaskStatus
    sort_order: float


class CommentCreate(InputSchema):
    body: str = Field(min_length=1, max_length=5000)


class CommentRead(ReadSchema):
    id: int
    body: str
    author: UserMini | None
    created_at: datetime


class TaskRead(ReadSchema):
    id: int
    title: str
    description: str | None
    status: TaskStatus
    priority: TaskPriority
    due_date: date | None
    creator: UserMini | None
    assignee: UserMini | None
    department: DepartmentMini | None
    sort_order: float
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    comments_count: int = 0
    # Joriy foydalanuvchi uchun ruxsatlar
    can_edit: bool = False
    can_move: bool = False


class TaskDetail(TaskRead):
    comments: list[CommentRead] = []
