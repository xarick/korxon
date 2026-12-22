"""Arizalar sxemalari."""

from datetime import date, datetime
from decimal import Decimal

from pydantic import Field

from app.core.schemas import InputSchema, ReadSchema
from app.modules.employees.schemas import DepartmentMini
from app.modules.requests.models import ApprovalStage, ApprovalStatus, RequestStatus, RequestType
from app.modules.users.schemas import UserMini


class RequestCreate(InputSchema):
    type: RequestType
    start_date: date | None = None
    end_date: date | None = None
    amount: Decimal | None = Field(None, gt=0, max_digits=14, decimal_places=2)
    currency: str = Field("UZS", pattern=r"^[A-Z]{3}$")
    reason: str | None = Field(None, max_length=5000)


class Decision(InputSchema):
    approve: bool
    comment: str | None = Field(None, max_length=2000)


class CancelIn(InputSchema):
    reason: str | None = Field(None, max_length=2000)


class DelegationCreate(InputSchema):
    deputy_id: int
    start_date: date
    end_date: date


class DelegationRead(ReadSchema):
    id: int
    user: UserMini
    deputy: UserMini
    start_date: date
    end_date: date


class ApprovalRead(ReadSchema):
    id: int
    step: int
    stage: ApprovalStage
    status: ApprovalStatus
    approver: UserMini | None
    decided_by: UserMini | None
    comment: str | None
    decided_at: datetime | None


class RequestRead(ReadSchema):
    id: int
    type: RequestType
    status: RequestStatus
    requester: UserMini
    department: DepartmentMini | None
    start_date: date | None
    end_date: date | None
    days: int | None
    amount: Decimal | None
    currency: str | None
    reason: str | None
    created_at: datetime
    decided_at: datetime | None
    cancelled_by: UserMini | None
    cancel_reason: str | None
    # Hozir qaysi bosqichda (yakunlangan bo'lsa — None)
    current_stage: ApprovalStage | None = None
    # Joriy foydalanuvchi uchun
    can_decide: bool = False
    can_cancel: bool = False


class RequestDetail(RequestRead):
    approvals: list[ApprovalRead] = []


class VacationBalance(ReadSchema):
    year: int
    entitled: int  # jami: yillik kunlar + o'tgan yildan qolgani
    base: int  # yillik ta'til kunlari
    carried: int  # o'tgan yildan qolgan (yoki tuzatish)
    used: int  # tasdiqlangan
    pending: int  # ko'rib chiqilmoqda
    remaining: int


class CalendarEntry(ReadSchema):
    id: int
    user: UserMini
    department: DepartmentMini | None
    type: RequestType | None  # ko'rish huquqi bo'lmasa — None («ishda emas»)
    start_date: date
    end_date: date


class EmployeeVacation(VacationBalance):
    """HR uchun: xodimning ta'til hisobi va uni tahrirlash qiymatlari."""

    vacation_days: int | None  # shaxsiy norma (None — tashkilot bo'yicha)
    default_days: int
    note: str | None
    previous_remaining: int  # o'tgan yildan ishlatilmay qolgan kunlar (taklif)


class EmployeeVacationUpdate(InputSchema):
    year: int = Field(ge=2000, le=2100)
    vacation_days: int | None = Field(None, ge=1, le=366)
    carried: int = Field(0, ge=-366, le=366)
    note: str | None = Field(None, max_length=500)
