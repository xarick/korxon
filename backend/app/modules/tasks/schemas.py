"""Vazifalar sxemalari."""

from datetime import date, datetime
from typing import Annotated

from pydantic import Field

from app.core.schemas import InputSchema, ReadSchema
from app.modules.employees.schemas import DepartmentMini
from app.modules.tasks.models import Recurrence, TaskPriority, TaskStatus
from app.modules.users.schemas import UserMini

ChecklistText = Annotated[str, Field(min_length=1, max_length=500)]


class TaskCreate(InputSchema):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(None, max_length=20000)
    status: TaskStatus = TaskStatus.TODO
    priority: TaskPriority = TaskPriority.MEDIUM
    due_date: date | None = None
    assignee_id: int | None = None
    department_id: int | None = None
    project_id: int | None = None
    recurrence: Recurrence | None = None
    watcher_ids: list[int] | None = Field(None, max_length=50)
    checklist: list[ChecklistText] = Field([], max_length=100)


class TaskUpdate(InputSchema):
    title: str | None = Field(None, min_length=1, max_length=255)
    description: str | None = Field(None, max_length=20000)
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    due_date: date | None = None
    assignee_id: int | None = None
    department_id: int | None = None
    project_id: int | None = None
    recurrence: Recurrence | None = None
    watcher_ids: list[int] | None = Field(None, max_length=50)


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


class ChecklistCreate(InputSchema):
    text: str = Field(min_length=1, max_length=500)


class ChecklistUpdate(InputSchema):
    text: str | None = Field(None, min_length=1, max_length=500)
    is_done: bool | None = None


class ChecklistRead(ReadSchema):
    id: int
    text: str
    is_done: bool


class ProjectMini(ReadSchema):
    id: int
    name: str


class ProjectCreate(InputSchema):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(None, max_length=5000)
    member_ids: list[int] = Field([], max_length=200)


class ProjectUpdate(InputSchema):
    name: str | None = Field(None, min_length=1, max_length=255)
    description: str | None = Field(None, max_length=5000)
    member_ids: list[int] | None = Field(None, max_length=200)
    is_archived: bool | None = None


class ProjectRead(ProjectMini):
    description: str | None
    is_archived: bool
    owner: UserMini | None
    members: list[UserMini]
    tasks_total: int = 0
    tasks_done: int = 0
    can_edit: bool = False


class ProjectList(ReadSchema):
    items: list[ProjectRead]
    can_create: bool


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
    project: ProjectMini | None
    recurrence: Recurrence | None
    watchers: list[UserMini]
    sort_order: float
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    comments_count: int = 0
    checklist_total: int = 0
    checklist_done: int = 0
    # Joriy foydalanuvchi uchun ruxsatlar
    can_edit: bool = False
    can_move: bool = False


class TaskDetail(TaskRead):
    comments: list[CommentRead] = []
    checklist: list[ChecklistRead] = []
