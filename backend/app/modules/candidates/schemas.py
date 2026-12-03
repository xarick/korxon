"""Nomzodlar sxemalari."""

from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from app.core.schemas import InputSchema, ReadSchema
from app.modules.assessments.schemas import AttemptRow, MyAssessment
from app.modules.candidates.models import CandidateStatus


class CandidateCreate(InputSchema):
    full_name: str = Field(min_length=1, max_length=255)
    phone: str | None = Field(None, max_length=32)
    email: EmailStr | None = None
    position_title: str | None = Field(None, max_length=255)
    notes: str | None = Field(None, max_length=5000)
    assessment_ids: list[int] = []  # darhol tayinlanadigan testlar


class CandidateUpdate(InputSchema):
    full_name: str | None = Field(None, min_length=1, max_length=255)
    phone: str | None = Field(None, max_length=32)
    email: EmailStr | None = None
    position_title: str | None = Field(None, max_length=255)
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
    assigned_count: int = 0
    finished_count: int = 0


class CandidateDetail(CandidateRead):
    assessments: list[MyAssessment] = []
    attempts: list[AttemptRow] = []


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
