"""Ichki kurslar: darslar, yakuniy test (testlar modulidan) va sertifikat."""

from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    false,
    func,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin, enum_column, utcnow
from app.modules.assessments.models import Assessment
from app.modules.users.models import User


class CourseStatus(StrEnum):
    DRAFT = "draft"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class Course(TimestampMixin, Base):
    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[CourseStatus] = mapped_column(
        enum_column(CourseStatus),
        default=CourseStatus.DRAFT,
        server_default=CourseStatus.DRAFT.value,
        index=True,
    )
    is_open: Mapped[bool] = mapped_column(default=False, server_default=false())  # o'zi yoziladi
    is_sequential: Mapped[bool] = mapped_column(default=True, server_default=true())
    has_certificate: Mapped[bool] = mapped_column(default=True, server_default=true())
    # Darslar tugagach topshiriladigan test
    assessment_id: Mapped[int | None] = mapped_column(
        ForeignKey("assessments.id", ondelete="SET NULL"), index=True
    )
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    assessment: Mapped[Assessment | None] = relationship(lazy="raise")
    lessons: Mapped[list["CourseLesson"]] = relationship(
        order_by="CourseLesson.position", cascade="all, delete-orphan", lazy="raise"
    )


class CourseLesson(Base):
    __tablename__ = "course_lessons"

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)
    position: Mapped[int] = mapped_column(SmallInteger)
    title: Mapped[str] = mapped_column(String(255))
    body: Mapped[str | None] = mapped_column(Text)  # Markdown
    video_url: Mapped[str | None] = mapped_column(String(512))
    duration_minutes: Mapped[int | None] = mapped_column(SmallInteger)


class CourseEnrollment(Base):
    """Xodim kursda. Sertifikat kodi kurs yakunlanganda beriladi."""

    __tablename__ = "course_enrollments"
    __table_args__ = (UniqueConstraint("course_id", "user_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    due_date: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now()
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    certificate_code: Mapped[str | None] = mapped_column(String(32), unique=True)

    course: Mapped[Course] = relationship(lazy="raise")
    user: Mapped[User] = relationship(lazy="raise")


class LessonProgress(Base):
    __tablename__ = "course_lesson_progress"

    enrollment_id: Mapped[int] = mapped_column(
        ForeignKey("course_enrollments.id", ondelete="CASCADE"), primary_key=True
    )
    lesson_id: Mapped[int] = mapped_column(
        ForeignKey("course_lessons.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    done_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now()
    )
