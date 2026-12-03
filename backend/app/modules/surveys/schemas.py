"""So'rovnoma sxemalari."""

from datetime import datetime

from pydantic import BaseModel, Field

from app.core.schemas import InputSchema
from app.modules.access.audience import AudienceIn, AudienceRead
from app.modules.surveys.models import SurveyQuestionKind, SurveyStatus
from app.modules.users.schemas import UserMini


class SurveyQuestionIn(InputSchema):
    kind: SurveyQuestionKind
    text: str = Field(min_length=1, max_length=5000)
    required: bool = True
    options: list[str] = Field([], max_length=30)


class SurveyCreate(InputSchema):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(None, max_length=20000)
    is_anonymous: bool = True
    results_visible: bool = False
    ends_at: datetime | None = None
    audience: AudienceIn = AudienceIn()
    questions: list[SurveyQuestionIn] = Field([], max_length=100)


class SurveyUpdate(InputSchema):
    title: str | None = Field(None, min_length=1, max_length=255)
    description: str | None = Field(None, max_length=20000)
    is_anonymous: bool | None = None
    results_visible: bool | None = None
    ends_at: datetime | None = None
    audience: AudienceIn | None = None
    questions: list[SurveyQuestionIn] | None = Field(None, max_length=100)


class SurveyOptionOut(BaseModel):
    id: int
    text: str


class SurveyQuestionOut(BaseModel):
    id: int
    kind: SurveyQuestionKind
    text: str
    required: bool
    options: list[SurveyOptionOut]


class SurveyOut(BaseModel):
    id: int
    title: str
    description: str | None
    status: SurveyStatus
    is_open: bool
    is_anonymous: bool
    results_visible: bool
    ends_at: datetime | None
    published_at: datetime | None
    created_at: datetime
    author: UserMini | None
    questions_count: int
    responses_count: int | None = None  # faqat boshqaruvchilar uchun
    has_responded: bool
    can_see_results: bool
    audience: AudienceRead | None = None


class SurveyDetail(SurveyOut):
    questions: list[SurveyQuestionOut]


class AnswerIn(BaseModel):
    question_id: int
    option_ids: list[int] = Field([], max_length=30)
    text: str | None = Field(None, max_length=5000)
    rating: int | None = Field(None, ge=1, le=5)


class ResponseIn(BaseModel):
    answers: list[AnswerIn]


class OptionResult(BaseModel):
    id: int
    text: str
    count: int


class TextAnswer(BaseModel):
    text: str
    author: UserMini | None


class QuestionResult(BaseModel):
    id: int
    kind: SurveyQuestionKind
    text: str
    answered: int
    options: list[OptionResult] = []
    rating_avg: float | None = None
    rating_counts: dict[int, int] = {}
    texts: list[TextAnswer] = []


class SurveyResults(BaseModel):
    survey_id: int
    responses: int
    audience_count: int | None
    questions: list[QuestionResult]
