"""Nomzodlar sxemalari."""

from datetime import date, datetime

from pydantic import AwareDatetime, BaseModel, EmailStr, Field

from app.core.schemas import InputSchema, ReadSchema
from app.modules.assessments.schemas import AttemptRow, MyAssessment
from app.modules.candidates.models import CandidateStatus, InterviewResult, VacancyStatus
from app.modules.employees.schemas import DepartmentMini, PositionMini
from app.modules.users.schemas import UserMini


class VacancyCreate(InputSchema):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(None, max_length=20000)
    department_id: int | None = None
    position_id: int | None = None
    headcount: int = Field(1, ge=1, le=1000)
    status: VacancyStatus = VacancyStatus.OPEN


class VacancyUpdate(InputSchema):
    title: str | None = Field(None, min_length=1, max_length=255)
    description: str | None = Field(None, max_length=20000)
    department_id: int | None = None
    position_id: int | None = None
    headcount: int | None = Field(None, ge=1, le=1000)
    status: VacancyStatus | None = None


class VacancyMini(ReadSchema):
    id: int
    title: str
    department_id: int | None
    position_id: int | None


class VacancyRead(VacancyMini):
    description: str | None
    headcount: int
    status: VacancyStatus
    department: DepartmentMini | None
    position: PositionMini | None
    created_at: datetime
    candidates_active: int = 0  # hali hal qilinmagan nomzodlar
    candidates_hired: int = 0


class InterviewCreate(InputSchema):
    scheduled_at: AwareDatetime
    interviewer_id: int
    location: str | None = Field(None, max_length=500)


class InterviewUpdate(InputSchema):
    scheduled_at: AwareDatetime | None = None
    location: str | None = Field(None, max_length=500)
    result: InterviewResult | None = None
    rating: int | None = Field(None, ge=1, le=5)
    feedback: str | None = Field(None, max_length=5000)


class InterviewFeedback(InputSchema):
    result: InterviewResult
    rating: int | None = Field(None, ge=1, le=5)
    feedback: str | None = Field(None, max_length=5000)


class InterviewRead(ReadSchema):
    id: int
    scheduled_at: datetime
    location: str | None
    interviewer: UserMini | None
    result: InterviewResult
    rating: int | None
    feedback: str | None


class InterviewCandidate(ReadSchema):
    id: int
    full_name: str
    position_title: str | None
    vacancy: VacancyMini | None


class MyInterview(InterviewRead):
    """Suhbat o'tkazuvchi ko'radigan: nomzodning aloqa ma'lumotlari va izohlarisiz."""

    candidate: InterviewCandidate


class HireIn(InputSchema):
    last_name: str = Field(min_length=1, max_length=100)
    first_name: str = Field(min_length=1, max_length=100)
    middle_name: str | None = Field(None, max_length=100)
    branch_id: int | None = None
    department_id: int | None = None
    position_id: int | None = None
    hire_date: date
    probation_end_date: date | None = None


class CandidateCreate(InputSchema):
    full_name: str = Field(min_length=1, max_length=255)
    phone: str | None = Field(None, max_length=32)
    email: EmailStr | None = None
    position_title: str | None = Field(None, max_length=255)
    vacancy_id: int | None = None
    notes: str | None = Field(None, max_length=5000)
    assessment_ids: list[int] = []  # darhol tayinlanadigan testlar


class CandidateUpdate(InputSchema):
    full_name: str | None = Field(None, min_length=1, max_length=255)
    phone: str | None = Field(None, max_length=32)
    email: EmailStr | None = None
    position_title: str | None = Field(None, max_length=255)
    vacancy_id: int | None = None
    notes: str | None = Field(None, max_length=5000)
    status: CandidateStatus | None = None


class CandidateRead(ReadSchema):
    id: int
    full_name: str
    phone: str | None
    email: str | None
    position_title: str | None
    notes: str | None
    status: CandidateStatus
    login: str | None
    access_active: bool
    access_expires_at: datetime | None
    access_closed_at: datetime | None
    last_login_at: datetime | None
    created_at: datetime
    vacancy: VacancyMini | None = None
    employee_id: int | None = None
    assigned_count: int = 0
    finished_count: int = 0


class CandidateDetail(CandidateRead):
    assessments: list[MyAssessment] = []
    attempts: list[AttemptRow] = []
    interviews: list[InterviewRead] = []


class AccessIn(BaseModel):
    days: int = Field(7, ge=1, le=60)


class AccessCredentials(BaseModel):
    """Faqat bir marta ko'rsatiladi: parol bazada hash ko'rinishida saqlanadi."""

    login: str
    password: str
    expires_at: datetime
    url: str


class CandidateLogin(InputSchema):
    login: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=1, max_length=128)


class CandidateToken(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class CandidateMe(BaseModel):
    id: int
    full_name: str
    position_title: str | None
    access_expires_at: datetime | None
