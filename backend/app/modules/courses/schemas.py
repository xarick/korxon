"""Kurs sxemalari."""

from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator

from app.core.schemas import InputSchema, ReadSchema
from app.modules.courses.models import CourseStatus
from app.modules.users.schemas import UserMini


class LessonIn(InputSchema):
    id: int | None = None  # mavjud dars (progress saqlanadi)
    title: str = Field(min_length=1, max_length=255)
    body: str | None = Field(None, max_length=200_000)
    video_url: str | None = Field(None, max_length=512)
    duration_minutes: int | None = Field(None, ge=1, le=1000)

    @field_validator("video_url")
    @classmethod
    def _http_only(cls, value: str | None) -> str | None:
        if value and not value.lower().startswith(("https://", "http://")):
            raise ValueError("http(s)://")
        return value


class CourseIn(InputSchema):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(None, max_length=5000)
    is_open: bool = False
    is_sequential: bool = True
    has_certificate: bool = True
    assessment_id: int | None = None
    lessons: list[LessonIn] = Field(default=[], max_length=200)


class AssessmentMini(ReadSchema):
    id: int
    title: str


class CourseRead(ReadSchema):
    id: int
    title: str
    description: str | None
    status: CourseStatus
    is_open: bool
    is_sequential: bool
    has_certificate: bool
    assessment: AssessmentMini | None
    lessons_count: int = 0
    duration_minutes: int = 0
    # Mening holatim
    enrolled: bool = False
    lessons_done: int = 0
    due_date: date | None = None
    completed_at: datetime | None = None
    certificate_code: str | None = None
    # Boshqaruvchi uchun
    enrolled_count: int | None = None
    completed_count: int | None = None


class LessonRead(ReadSchema):
    id: int
    title: str
    body: str | None
    video_url: str | None
    duration_minutes: int | None
    done: bool = False
    locked: bool = False  # oldingi darslar tugamagan (matni berilmaydi)


class CourseDetail(CourseRead):
    lessons: list[LessonRead] = []
    # Darslar tugagan, test topshirilishi kerak
    test_pending: bool = False


class EnrollIn(InputSchema):
    user_ids: list[int] = []
    department_ids: list[int] = []
    due_date: date | None = None


class EnrollResult(BaseModel):
    created: int
    skipped: int


class EnrollmentRow(BaseModel):
    id: int
    user: UserMini
    due_date: date | None
    created_at: datetime
    lessons_done: int
    completed_at: datetime | None
    test_percent: float | None  # eng yaxshi natija


class CertificateCheck(BaseModel):
    """Sertifikatni tekshirish sahifasi (QR orqali, ochiq)."""

    full_name: str
    course: str
    completed_at: datetime
    organization: str | None
