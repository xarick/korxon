"""Arizalar: ta'til, kasallik, xizmat safari, xarajat, avans va boshqa so'rovlar.

Har bir ariza bosqichma-bosqich tasdiqlanadi (`RequestApproval`): avval xodimning
rahbari, keyin turiga qarab HR (`requests.manage`) yoki moliya (`requests.finance`).
Bosqichlar ariza yuborilgan paytda hisoblanadi va keyin o'zgarmaydi.
"""

from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin, enum_column

if TYPE_CHECKING:
    from app.modules.organization.models import Department
    from app.modules.users.models import User


class RequestType(StrEnum):
    VACATION = "vacation"  # yillik mehnat ta'tili
    UNPAID_LEAVE = "unpaid_leave"  # o'z hisobidan ta'til
    SICK_LEAVE = "sick_leave"  # kasallik varag'i
    BUSINESS_TRIP = "business_trip"  # xizmat safari
    REMOTE = "remote"  # masofadan ishlash
    EXPENSE = "expense"  # xarajatni qoplash
    ADVANCE = "advance"  # avans
    OTHER = "other"


class RequestStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class ApprovalStage(StrEnum):
    MANAGER = "manager"  # xodimning rahbari (aniq bir odam)
    HR = "hr"  # `requests.manage` ruxsati borlarning istalgani
    FINANCE = "finance"  # `requests.finance` ruxsati borlarning istalgani


class ApprovalStatus(StrEnum):
    WAITING = "waiting"  # navbati kelmagan
    PENDING = "pending"  # hozir shu bosqichda
    APPROVED = "approved"
    REJECTED = "rejected"
    SKIPPED = "skipped"  # ariza bekor qilindi yoki oldingi bosqichda rad etildi


class EmployeeRequest(TimestampMixin, Base):
    """Xodim arizasi."""

    __tablename__ = "employee_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    type: Mapped[RequestType] = mapped_column(enum_column(RequestType), index=True)
    status: Mapped[RequestStatus] = mapped_column(
        enum_column(RequestStatus),
        default=RequestStatus.PENDING,
        server_default=RequestStatus.PENDING.value,
        index=True,
    )
    requester_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    # Yuborilgan paytdagi bo'lim: rahbarlar o'z bo'limi arizalarini ko'radi
    department_id: Mapped[int | None] = mapped_column(
        ForeignKey("departments.id", ondelete="SET NULL"), index=True
    )
    start_date: Mapped[date | None] = mapped_column(Date, index=True)
    end_date: Mapped[date | None] = mapped_column(Date, index=True)
    days: Mapped[int | None] = mapped_column(SmallInteger)  # kalendar kunlari
    amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    currency: Mapped[str | None] = mapped_column(String(3))
    reason: Mapped[str | None] = mapped_column(Text)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Bekor qilingan bo'lsa: kim va nega (tasdiqlangan arizani HR ham bekor qila oladi)
    cancelled_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    cancel_reason: Mapped[str | None] = mapped_column(Text)

    cancelled_by: Mapped["User | None"] = relationship(foreign_keys=[cancelled_by_id], lazy="raise")
    requester: Mapped["User"] = relationship(foreign_keys=[requester_id], lazy="raise")
    department: Mapped["Department | None"] = relationship(lazy="raise")
    approvals: Mapped[list["RequestApproval"]] = relationship(
        back_populates="request",
        order_by="RequestApproval.step",
        cascade="all, delete-orphan",
        lazy="raise",
    )


class RequestApproval(Base):
    """Tasdiqlash bosqichi."""

    __tablename__ = "request_approvals"

    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(
        ForeignKey("employee_requests.id", ondelete="CASCADE"), index=True
    )
    step: Mapped[int] = mapped_column(SmallInteger)
    stage: Mapped[ApprovalStage] = mapped_column(enum_column(ApprovalStage))
    # MANAGER bosqichida — aniq rahbar; HR/FINANCE da bo'sh (ruxsati borlarning istalgani)
    approver_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    status: Mapped[ApprovalStatus] = mapped_column(
        enum_column(ApprovalStatus),
        default=ApprovalStatus.WAITING,
        server_default=ApprovalStatus.WAITING.value,
        index=True,
    )
    decided_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    comment: Mapped[str | None] = mapped_column(Text)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    request: Mapped[EmployeeRequest] = relationship(back_populates="approvals", lazy="raise")
    approver: Mapped["User | None"] = relationship(foreign_keys=[approver_id], lazy="raise")
    decided_by: Mapped["User | None"] = relationship(foreign_keys=[decided_by_id], lazy="raise")


class ApprovalDelegation(TimestampMixin, Base):
    """O'rinbosar: rahbar yo'qligida uning bosqichidagi arizalarni hal qiladi."""

    __tablename__ = "approval_delegations"
    __table_args__ = (
        CheckConstraint("user_id <> deputy_id", name="not_self"),
        CheckConstraint("end_date >= start_date", name="period"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    deputy_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)

    user: Mapped["User"] = relationship(foreign_keys=[user_id], lazy="raise")
    deputy: Mapped["User"] = relationship(foreign_keys=[deputy_id], lazy="raise")


class VacationAdjustment(TimestampMixin, Base):
    """Xodimning shu yilgi ta'tiliga tuzatish: o'tgan yildan qolgan kunlar (manfiy ham bo'ladi)."""

    __tablename__ = "vacation_adjustments"
    __table_args__ = (UniqueConstraint("employee_id", "year", name="uq_vacation_adjustments_year"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"))
    year: Mapped[int] = mapped_column(SmallInteger)
    days: Mapped[int] = mapped_column(SmallInteger)
    note: Mapped[str | None] = mapped_column(String(500))
