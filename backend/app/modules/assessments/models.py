"""Testlar: savollar, tayinlash, urinishlar va javoblar.

Testni xodim (`user_id`) yoki nomzod (`candidate_id`) topshiradi — ikkalasidan biri.
"""

from datetime import date, datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import (
    ARRAY,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    false,
    func,
    true,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin, enum_column, utcnow

if TYPE_CHECKING:
    from app.modules.candidates.models import Candidate
    from app.modules.users.models import User


class AssessmentStatus(StrEnum):
    DRAFT = "draft"  # tahrirlanmoqda, hech kimga ko'rinmaydi
    PUBLISHED = "published"  # tayinlash va topshirish mumkin
    ARCHIVED = "archived"  # yangi urinish yo'q, natijalar saqlanadi


class QuestionKind(StrEnum):
    SINGLE = "single"  # bitta to'g'ri javob
    MULTIPLE = "multiple"  # bir nechta to'g'ri javob
    TEXT = "text"  # ochiq javob, qo'lda baholanadi


class AttemptStatus(StrEnum):
    IN_PROGRESS = "in_progress"
    PENDING_REVIEW = "pending_review"  # ochiq javoblar baholanishi kutilmoqda
    GRADED = "graded"


class Assessment(TimestampMixin, Base):
    __tablename__ = "assessments"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[AssessmentStatus] = mapped_column(
        enum_column(AssessmentStatus),
        default=AssessmentStatus.DRAFT,
        server_default=AssessmentStatus.DRAFT.value,
        index=True,
    )
    time_limit_minutes: Mapped[int | None] = mapped_column(Integer)
    pass_percent: Mapped[int] = mapped_column(Integer, default=60, server_default="60")
    shuffle_questions: Mapped[bool] = mapped_column(default=False, server_default=false())
    shuffle_options: Mapped[bool] = mapped_column(default=False, server_default=false())
    max_attempts: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    # Xodim natijasini ko'radimi (nomzodlar hech qachon ko'rmaydi)
    show_results: Mapped[bool] = mapped_column(default=True, server_default=true())
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    questions: Mapped[list["Question"]] = relationship(
        order_by="Question.position",
        cascade="all, delete-orphan",
        lazy="raise",
        back_populates="assessment",
    )


class Question(Base):
    __tablename__ = "assessment_questions"

    id: Mapped[int] = mapped_column(primary_key=True)
    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("assessments.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[QuestionKind] = mapped_column(enum_column(QuestionKind))
    text: Mapped[str] = mapped_column(Text)
    points: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    position: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    assessment: Mapped[Assessment] = relationship(back_populates="questions", lazy="raise")
    options: Mapped[list["QuestionOption"]] = relationship(
        order_by="QuestionOption.position", cascade="all, delete-orphan", lazy="raise"
    )


class QuestionOption(Base):
    __tablename__ = "assessment_options"

    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(
        ForeignKey("assessment_questions.id", ondelete="CASCADE"), index=True
    )
    text: Mapped[str] = mapped_column(Text)
    is_correct: Mapped[bool] = mapped_column(default=False, server_default=false())
    position: Mapped[int] = mapped_column(Integer, default=0, server_default="0")


class Assignment(Base):
    """Kimga qaysi test tayinlangan."""

    __tablename__ = "assessment_assignments"
    __table_args__ = (
        UniqueConstraint("assessment_id", "user_id", name="uq_assessment_assignments_user"),
        UniqueConstraint(
            "assessment_id", "candidate_id", name="uq_assessment_assignments_candidate"
        ),
        CheckConstraint("(user_id IS NULL) <> (candidate_id IS NULL)", name="one_taker"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("assessments.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    candidate_id: Mapped[int | None] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), index=True
    )
    due_date: Mapped[date | None] = mapped_column(Date)
    assigned_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now()
    )

    assessment: Mapped[Assessment] = relationship(lazy="raise")
    user: Mapped["User | None"] = relationship(foreign_keys=[user_id], lazy="raise")
    candidate: Mapped["Candidate | None"] = relationship(lazy="raise")


class Attempt(Base):
    """Testni bir marta topshirish."""

    __tablename__ = "assessment_attempts"
    __table_args__ = (
        CheckConstraint("(user_id IS NULL) <> (candidate_id IS NULL)", name="one_taker"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("assessments.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    candidate_id: Mapped[int | None] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[AttemptStatus] = mapped_column(
        enum_column(AttemptStatus),
        default=AttemptStatus.IN_PROGRESS,
        server_default=AttemptStatus.IN_PROGRESS.value,
        index=True,
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now()
    )
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    score: Mapped[float | None] = mapped_column(Float)
    max_score: Mapped[float] = mapped_column(Float, default=0, server_default="0")
    percent: Mapped[float | None] = mapped_column(Float)
    passed: Mapped[bool | None] = mapped_column()
    # Savollar va variantlar shu urinish uchun qaysi tartibda ko'rsatilgani
    question_order: Mapped[list[int]] = mapped_column(ARRAY(Integer), default=list)
    option_order: Mapped[dict[str, list[int]]] = mapped_column(JSONB, default=dict)
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    assessment: Mapped[Assessment] = relationship(lazy="raise")
    user: Mapped["User | None"] = relationship(foreign_keys=[user_id], lazy="raise")
    candidate: Mapped["Candidate | None"] = relationship(lazy="raise")
    answers: Mapped[list["Answer"]] = relationship(cascade="all, delete-orphan", lazy="raise")


class Answer(Base):
    __tablename__ = "assessment_answers"
    __table_args__ = (UniqueConstraint("attempt_id", "question_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    attempt_id: Mapped[int] = mapped_column(
        ForeignKey("assessment_attempts.id", ondelete="CASCADE"), index=True
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("assessment_questions.id", ondelete="CASCADE")
    )
    option_ids: Mapped[list[int]] = mapped_column(ARRAY(Integer), default=list, server_default="{}")
    text: Mapped[str | None] = mapped_column(Text)
    points: Mapped[float | None] = mapped_column(Float)  # None — hali baholanmagan
