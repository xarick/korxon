"""Loyihalar, vazifalar (Kanban doska), checklist, kuzatuvchilar va izohlar."""

from datetime import date, datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import (
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    SmallInteger,
    String,
    Table,
    Text,
    false,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin, enum_column, utcnow

if TYPE_CHECKING:
    from app.modules.organization.models import Department
    from app.modules.users.models import User


class TaskStatus(StrEnum):
    """Doska ustunlari."""

    TODO = "todo"
    IN_PROGRESS = "in_progress"
    REVIEW = "review"
    DONE = "done"


class TaskPriority(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class Recurrence(StrEnum):
    """Takrorlanish: vazifa bajarilgach keyingisi avtomatik yaratiladi."""

    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"


project_members = Table(
    "project_members",
    Base.metadata,
    Column("project_id", ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True),
    Column("user_id", ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True),
)

task_watchers = Table(
    "task_watchers",
    Base.metadata,
    Column("task_id", ForeignKey("tasks.id", ondelete="CASCADE"), primary_key=True),
    Column("user_id", ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True),
)


class Project(TimestampMixin, Base):
    """Loyiha: a'zolari undagi barcha vazifalarni ko'radi, egasi — tahrirlaydi."""

    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    owner_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    is_archived: Mapped[bool] = mapped_column(default=False, server_default=false())

    owner: Mapped["User | None"] = relationship(foreign_keys=[owner_id], lazy="raise")
    members: Mapped[list["User"]] = relationship(
        secondary=project_members, order_by="User.full_name", lazy="raise"
    )


class Task(TimestampMixin, Base):
    """Vazifa. `department_id` — rahbar o'z bo'limi vazifalarini ko'rishi uchun."""

    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[TaskStatus] = mapped_column(
        enum_column(TaskStatus),
        default=TaskStatus.TODO,
        server_default=TaskStatus.TODO.value,
        index=True,
    )
    priority: Mapped[TaskPriority] = mapped_column(
        enum_column(TaskPriority),
        default=TaskPriority.MEDIUM,
        server_default=TaskPriority.MEDIUM.value,
    )
    due_date: Mapped[date | None] = mapped_column(Date, index=True)
    creator_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    assignee_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    department_id: Mapped[int | None] = mapped_column(
        ForeignKey("departments.id", ondelete="SET NULL"), index=True
    )
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), index=True
    )
    recurrence: Mapped[Recurrence | None] = mapped_column(enum_column(Recurrence))
    # Oylik takrorda asl kun: 31-yanvar → 28-fevral → 31-mart
    recurrence_day: Mapped[int | None] = mapped_column(SmallInteger)
    # Ustun ichidagi tartib: ikki kartochka orasiga qo'yilganda o'rtacha qiymat olinadi
    sort_order: Mapped[float] = mapped_column(Float, default=0, server_default="0")
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    creator: Mapped["User | None"] = relationship(foreign_keys=[creator_id], lazy="raise")
    assignee: Mapped["User | None"] = relationship(foreign_keys=[assignee_id], lazy="raise")
    department: Mapped["Department | None"] = relationship(lazy="raise")
    project: Mapped["Project | None"] = relationship(lazy="raise")
    watchers: Mapped[list["User"]] = relationship(
        secondary=task_watchers, order_by="User.full_name", lazy="raise"
    )


class ChecklistItem(Base):
    """Vazifa ichidagi kichik qadam."""

    __tablename__ = "task_checklist_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"), index=True)
    text: Mapped[str] = mapped_column(String(500))
    is_done: Mapped[bool] = mapped_column(default=False, server_default=false())


class TaskComment(Base):
    """Vazifaga izoh."""

    __tablename__ = "task_comments"

    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"), index=True)
    author_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now()
    )

    author: Mapped["User | None"] = relationship(lazy="raise")
