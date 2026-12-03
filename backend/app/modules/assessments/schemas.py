"""Testlar sxemalari: boshqarish (HR) va topshirish (xodim / nomzod)."""

from datetime import date, datetime

from pydantic import BaseModel, Field

from app.core.schemas import InputSchema, ReadSchema
from app.modules.assessments.models import AssessmentStatus, AttemptStatus, QuestionKind
from app.modules.users.schemas import UserMini

# ── Boshqarish ──


class AssessmentBase(InputSchema):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(None, max_length=20000)
    time_limit_minutes: int | None = Field(None, ge=1, le=600)
    pass_percent: int = Field(60, ge=0, le=100)
    shuffle_questions: bool = False
    shuffle_options: bool = False
    max_attempts: int = Field(1, ge=1, le=20)
    show_results: bool = True


class AssessmentCreate(AssessmentBase):
    pass


class AssessmentUpdate(InputSchema):
    title: str | None = Field(None, min_length=1, max_length=255)
    description: str | None = Field(None, max_length=20000)
    time_limit_minutes: int | None = Field(None, ge=1, le=600)
    pass_percent: int | None = Field(None, ge=0, le=100)
    shuffle_questions: bool | None = None
    shuffle_options: bool | None = None
    max_attempts: int | None = Field(None, ge=1, le=20)
    show_results: bool | None = None
    status: AssessmentStatus | None = None


class OptionIn(InputSchema):
    text: str = Field(min_length=1, max_length=2000)
    is_correct: bool = False


class QuestionIn(InputSchema):
    kind: QuestionKind
    text: str = Field(min_length=1, max_length=10000)
    points: int = Field(1, ge=0, le=100)
    options: list[OptionIn] = Field([], max_length=20)


class QuestionsIn(BaseModel):
    questions: list[QuestionIn] = Field(max_length=300)


class OptionRead(ReadSchema):
    id: int
    text: str
    is_correct: bool


class QuestionRead(ReadSchema):
    id: int
    kind: QuestionKind
    text: str
    points: int
    options: list[OptionRead]


class AssessmentRead(ReadSchema):
    id: int
    title: str
    description: str | None
    status: AssessmentStatus
    time_limit_minutes: int | None
    pass_percent: int
    shuffle_questions: bool
    shuffle_options: bool
    max_attempts: int
    show_results: bool
    created_at: datetime
    updated_at: datetime
    questions_count: int = 0
    total_points: int = 0
    assigned_count: int = 0
    attempts_count: int = 0
    pending_review: int = 0
    # Savollarni o'zgartirib bo'ladimi (urinish bo'lsa — yo'q, nusxa olish kerak)
    editable: bool = True


class AssessmentDetail(AssessmentRead):
    questions: list[QuestionRead] = []


class AssignIn(BaseModel):
    user_ids: list[int] = []
    department_ids: list[int] = []
    candidate_ids: list[int] = []
    due_date: date | None = None


class AssignResult(BaseModel):
    created: int
    skipped: int


class CandidateMini(ReadSchema):
    id: int
    full_name: str
    position_title: str | None


class AttemptSummary(BaseModel):
    id: int
    status: AttemptStatus
    started_at: datetime
    submitted_at: datetime | None
    score: float | None
    max_score: float
    percent: float | None
    passed: bool | None


class AssignmentRow(BaseModel):
    id: int
    user: UserMini | None
    candidate: CandidateMini | None
    due_date: date | None
    created_at: datetime
    attempts: list[AttemptSummary]


class AttemptRow(AttemptSummary):
    assessment_id: int
    assessment_title: str
    user: UserMini | None
    candidate: CandidateMini | None


class ReviewAnswer(BaseModel):
    question: QuestionRead
    option_ids: list[int]
    text: str | None
    points: float | None


class AttemptReview(AttemptRow):
    answers: list[ReviewAnswer]


class GradeIn(BaseModel):
    question_id: int
    points: float = Field(ge=0)


class GradesIn(BaseModel):
    grades: list[GradeIn]


# ── Topshirish ──


class TakeOption(BaseModel):
    id: int
    text: str


class TakeQuestion(BaseModel):
    id: int
    kind: QuestionKind
    text: str
    points: int
    options: list[TakeOption]


class SavedAnswer(BaseModel):
    question_id: int
    option_ids: list[int]
    text: str | None


class MyResult(BaseModel):
    score: float | None
    max_score: float
    percent: float | None
    passed: bool | None


class AttemptView(BaseModel):
    """Topshirayotgan odamga ko'rinadigan urinish (to'g'ri javoblarsiz)."""

    id: int
    assessment_id: int
    title: str
    description: str | None
    status: AttemptStatus
    started_at: datetime
    deadline_at: datetime | None
    submitted_at: datetime | None
    server_time: datetime
    questions: list[TakeQuestion]
    answers: list[SavedAnswer]
    result: MyResult | None = None


class AnswerIn(InputSchema):
    option_ids: list[int] = Field([], max_length=20)
    text: str | None = Field(None, max_length=20000)


class MyAssessment(BaseModel):
    """Menga tayinlangan test."""

    assessment_id: int
    title: str
    description: str | None
    time_limit_minutes: int | None
    questions_count: int
    max_attempts: int
    due_date: date | None
    attempts_used: int
    in_progress_attempt_id: int | None
    last_status: AttemptStatus | None
    can_start: bool
    result: MyResult | None = None
