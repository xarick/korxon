"""Ishga kirish (onboarding) va bo'shash (offboarding) rejalari.

Shablon — bosqichlar ro'yxati. Jarayon boshlanganda bosqichlar nusxalanadi, mas'ullari va
muddatlari hisoblanadi; shablon keyin o'zgarsa, ketayotgan jarayonga ta'sir qilmaydi.
"""

from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import Date, DateTime, ForeignKey, Integer, SmallInteger, String, Text, false, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin, enum_column
from app.modules.courses.models import Course
from app.modules.employees.models import Employee
from app.modules.users.models import User


class ProcessKind(StrEnum):
    ONBOARDING = "onboarding"
    OFFBOARDING = "offboarding"


class ProcessStatus(StrEnum):
    ACTIVE = "active"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class AssigneeKind(StrEnum):
    EMPLOYEE = "employee"  # xodimning o'zi
    MANAGER = "manager"  # rahbari
    INITIATOR = "initiator"  # jarayonni boshlagan (odatda HR)
    USER = "user"  # aniq bir kishi


class StepAction(StrEnum):
    NONE = "none"
    RETURN_ASSETS = "return_assets"  # xodimda aktiv qolmaguncha yakunlanmaydi
    CLOSE_ACCOUNT = "close_account"  # portaldagi hisobni yopadi
    COURSE = "course"  # kurs tayinlanadi va tugatilganda o'zi belgilanadi


class OnboardingTemplate(TimestampMixin, Base):
    __tablename__ = "onboarding_templates"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[ProcessKind] = mapped_column(enum_column(ProcessKind), index=True)
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())
    # Xodim qo'shilganda / ishdan bo'shaganda o'zi boshlanadi
    auto_start: Mapped[bool] = mapped_column(default=False, server_default=false())

    steps: Mapped[list["OnboardingTemplateStep"]] = relationship(
        order_by="OnboardingTemplateStep.position", cascade="all, delete-orphan", lazy="raise"
    )


class _StepFields:
    position: Mapped[int] = mapped_column(SmallInteger)
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    action: Mapped[StepAction] = mapped_column(
        enum_column(StepAction), default=StepAction.NONE, server_default=StepAction.NONE.value
    )
    course_id: Mapped[int | None] = mapped_column(ForeignKey("courses.id", ondelete="SET NULL"))


class OnboardingTemplateStep(_StepFields, Base):
    __tablename__ = "onboarding_template_steps"

    id: Mapped[int] = mapped_column(primary_key=True)
    template_id: Mapped[int] = mapped_column(
        ForeignKey("onboarding_templates.id", ondelete="CASCADE"), index=True
    )
    assignee_kind: Mapped[AssigneeKind] = mapped_column(enum_column(AssigneeKind))
    assignee_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    due_days: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    assignee: Mapped[User | None] = relationship(lazy="raise")


class OnboardingProcess(TimestampMixin, Base):
    __tablename__ = "onboarding_processes"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[ProcessKind] = mapped_column(enum_column(ProcessKind), index=True)
    name: Mapped[str] = mapped_column(String(255))
    status: Mapped[ProcessStatus] = mapped_column(
        enum_column(ProcessStatus),
        default=ProcessStatus.ACTIVE,
        server_default=ProcessStatus.ACTIVE.value,
        index=True,
    )
    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", ondelete="CASCADE"), index=True
    )
    start_date: Mapped[date] = mapped_column(Date)  # birinchi yoki oxirgi ish kuni
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    employee: Mapped[Employee] = relationship(lazy="raise")
    created_by: Mapped[User | None] = relationship(lazy="raise")
    steps: Mapped[list["OnboardingStep"]] = relationship(
        order_by="OnboardingStep.position",
        cascade="all, delete-orphan",
        lazy="raise",
        back_populates="process",
    )


class OnboardingStep(_StepFields, Base):
    __tablename__ = "onboarding_steps"

    id: Mapped[int] = mapped_column(primary_key=True)
    process_id: Mapped[int] = mapped_column(
        ForeignKey("onboarding_processes.id", ondelete="CASCADE"), index=True
    )
    # Shablondagi mas'ul turi: xodimga hisob keyin ochilsa, uning bosqichlari o'ziga o'tadi
    assignee_kind: Mapped[AssigneeKind] = mapped_column(
        enum_column(AssigneeKind), default=AssigneeKind.USER, server_default=AssigneeKind.USER.value
    )
    assignee_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    due_date: Mapped[date] = mapped_column(Date)
    done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    done_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    note: Mapped[str | None] = mapped_column(Text)

    process: Mapped[OnboardingProcess] = relationship(lazy="raise", back_populates="steps")
    assignee: Mapped[User | None] = relationship(foreign_keys=[assignee_id], lazy="raise")
    done_by: Mapped[User | None] = relationship(foreign_keys=[done_by_id], lazy="raise")
    course: Mapped[Course | None] = relationship(lazy="raise")
