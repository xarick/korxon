"""Arizalar biznes logikasi: yuborish, bosqichma-bosqich tasdiqlash, ta'til qoldig'i, kalendar.

Bosqichlar:
1. Rahbar — xodimning bevosita rahbari (`employees.manager_id`), bo'lmasa bo'lim
   (va yuqori bo'limlar) boshlig'i. Rahbari yo'q bo'lsa bu bosqich bo'lmaydi.
2. Ta'til, kasallik, safar va boshqalar — HR (`requests.manage`);
   xarajat va avans — moliya (`requests.finance`).

`requests.manage` rahbar bosqichini ham hal qila oladi. Rahbar ta'tilga chiqayotganda
o'rinbosar tayinlashi mumkin (`ApprovalDelegation`): u shu muddatda faqat rahbar bosqichini
hal qiladi, HR va moliya ruxsatlari o'tmaydi.
O'z arizasini hech kim tasdiqlay olmaydi.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from sqlalchemy import ColumnElement, and_, exists, false, func, or_, select, true
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.core.database import utcnow
from app.core.exceptions import BadRequest, Forbidden, NotFound
from app.core.i18n import t
from app.core.permissions import Perm, Role
from app.core.schemas import PageParams, make_page, paginate
from app.modules.access.service import users_with_permission
from app.modules.attendance.calendar import WorkCalendar, load_rules
from app.modules.employees.models import Employee
from app.modules.notifications import service as notifications
from app.modules.notifications.models import Notification
from app.modules.organization.models import Organization
from app.modules.organization.tree import department_heads, department_subtree
from app.modules.requests.models import (
    ApprovalDelegation,
    ApprovalStage,
    ApprovalStatus,
    EmployeeRequest,
    RequestApproval,
    RequestStatus,
    RequestType,
    VacationAdjustment,
)
from app.modules.requests.schemas import (
    CalendarEntry,
    DelegationCreate,
    EmployeeVacation,
    EmployeeVacationUpdate,
    RequestCreate,
    RequestDetail,
    RequestRead,
    VacationBalance,
)
from app.modules.users.models import User

# Sanasi bor arizalar (kalendarda ko'rinadi) va pulga oid arizalar
DATE_TYPES = frozenset(
    {
        RequestType.VACATION,
        RequestType.UNPAID_LEAVE,
        RequestType.SICK_LEAVE,
        RequestType.BUSINESS_TRIP,
        RequestType.REMOTE,
    }
)
MONEY_TYPES = frozenset({RequestType.EXPENSE, RequestType.ADVANCE})
LEAVE_TYPES = frozenset({RequestType.VACATION, RequestType.UNPAID_LEAVE})
MAX_DAYS = 366
# Mehnat kodeksi bo'yicha yillik asosiy ta'til — kamida 21 kalendar kun.
# Tashkilot sozlamalarida (`organization.settings.vacation_days_per_year`) o'zgartirsa bo'ladi.
DEFAULT_VACATION_DAYS = 21

STAGE_PERM: dict[ApprovalStage, Perm] = {
    ApprovalStage.HR: Perm.REQUESTS_MANAGE,
    ApprovalStage.FINANCE: Perm.REQUESTS_FINANCE,
}

LOAD = (
    joinedload(EmployeeRequest.requester),
    joinedload(EmployeeRequest.department),
    joinedload(EmployeeRequest.cancelled_by),
)
LOAD_DETAIL = (
    *LOAD,
    selectinload(EmployeeRequest.approvals).options(
        joinedload(RequestApproval.approver), joinedload(RequestApproval.decided_by)
    ),
)

Scope = Literal["mine", "approvals", "all"]


def final_stage(kind: RequestType) -> ApprovalStage:
    return ApprovalStage.FINANCE if kind in MONEY_TYPES else ApprovalStage.HR


# ── Kim nimani ko'radi va hal qiladi ──


async def org_today(session: AsyncSession) -> date:
    """Tashkilot vaqt mintaqasidagi bugungi sana."""
    return utcnow().astimezone((await load_rules(session)).tz).date()


@dataclass(frozen=True)
class Viewer:
    user_id: int
    manage: bool
    finance: bool
    # O'zi va hozir o'rniga ishlayotgan rahbarlari: ularning bosqichini hal qila oladi
    acting_as: frozenset[int]
    today: date

    @classmethod
    async def of(cls, session: AsyncSession, user: User) -> "Viewer":
        today = await org_today(session)
        delegators = await session.scalars(
            select(ApprovalDelegation.user_id)
            .join(User, User.id == ApprovalDelegation.user_id)
            .where(
                ApprovalDelegation.deputy_id == user.id,
                ApprovalDelegation.start_date <= today,
                ApprovalDelegation.end_date >= today,
            )
        )
        return cls(
            user.id,
            user.can(Perm.REQUESTS_MANAGE),
            user.can(Perm.REQUESTS_FINANCE),
            frozenset({user.id, *delegators}),
            today,
        )

    def visible(self) -> ColumnElement[bool]:
        if self.manage:
            return true()
        conditions = [
            EmployeeRequest.requester_id == self.user_id,
            exists().where(
                RequestApproval.request_id == EmployeeRequest.id,
                or_(
                    RequestApproval.approver_id.in_(self.acting_as),
                    RequestApproval.decided_by_id == self.user_id,
                ),
            ),
        ]
        if self.finance:
            conditions.append(EmployeeRequest.type.in_(MONEY_TYPES))
        return or_(*conditions)

    def can_view(self, req: EmployeeRequest) -> bool:
        return (
            self.manage
            or req.requester_id == self.user_id
            or (self.finance and req.type in MONEY_TYPES)
            or any(
                a.approver_id in self.acting_as or a.decided_by_id == self.user_id
                for a in req.approvals
            )
        )

    def can_decide_stage(self, approval: RequestApproval) -> bool:
        if approval.stage == ApprovalStage.MANAGER:
            return approval.approver_id in self.acting_as or self.manage
        return self.manage if approval.stage == ApprovalStage.HR else self.finance

    def can_decide(self, req: EmployeeRequest) -> bool:
        current = current_approval(req)
        return (
            current is not None
            and req.requester_id != self.user_id
            and self.can_decide_stage(current)
        )

    def can_cancel(self, req: EmployeeRequest) -> bool:
        """Kutayotganini egasi qaytarib oladi. Tasdiqlanganini: egasi — boshlanishidan oldin,
        HR (yoki pul arizasida moliya) — istalgan payt, lekin o'zinikini emas."""
        own = req.requester_id == self.user_id
        if req.status == RequestStatus.PENDING:
            return own
        if req.status != RequestStatus.APPROVED:
            return False
        if own:
            return req.start_date is not None and req.start_date > self.today
        return self.finance if req.type in MONEY_TYPES else self.manage

    def awaiting(self) -> ColumnElement[bool]:
        """SQL: ariza hozir shu foydalanuvchining qaroriga muhtoj."""
        stage_conditions = [
            and_(
                RequestApproval.stage == ApprovalStage.MANAGER,
                RequestApproval.approver_id.in_(self.acting_as) if not self.manage else true(),
            ),
            and_(RequestApproval.stage == ApprovalStage.HR, true() if self.manage else false()),
            and_(
                RequestApproval.stage == ApprovalStage.FINANCE,
                true() if self.finance else false(),
            ),
        ]
        return and_(
            EmployeeRequest.status == RequestStatus.PENDING,
            EmployeeRequest.requester_id != self.user_id,
            exists().where(
                RequestApproval.request_id == EmployeeRequest.id,
                RequestApproval.status == ApprovalStatus.PENDING,
                or_(*stage_conditions),
            ),
        )


def current_approval(req: EmployeeRequest) -> RequestApproval | None:
    if req.status != RequestStatus.PENDING:
        return None
    return next((a for a in req.approvals if a.status == ApprovalStatus.PENDING), None)


def serialize(req: EmployeeRequest, viewer: Viewer, detail: bool = False) -> RequestRead:
    schema = RequestDetail if detail else RequestRead
    data = schema.model_validate(req)
    current = current_approval(req)
    data.current_stage = current.stage if current else None
    data.can_decide = viewer.can_decide(req)
    data.can_cancel = viewer.can_cancel(req)
    return data


# ── O'qish ──


@dataclass
class RequestFilters:
    scope: Scope = "mine"
    status: RequestStatus | None = None
    type: RequestType | None = None
    q: str | None = None


async def list_requests(
    session: AsyncSession, user: User, f: RequestFilters, params: PageParams
) -> dict:
    viewer = await Viewer.of(session, user)
    stmt = select(EmployeeRequest).options(*LOAD_DETAIL)
    if f.scope == "mine":
        stmt = stmt.where(EmployeeRequest.requester_id == user.id)
    elif f.scope == "approvals":
        stmt = stmt.where(viewer.awaiting())
    else:
        stmt = stmt.where(viewer.visible())
    if f.status:
        stmt = stmt.where(EmployeeRequest.status == f.status)
    if f.type:
        stmt = stmt.where(EmployeeRequest.type == f.type)
    for word in (f.q or "").split()[:5]:
        stmt = stmt.where(
            EmployeeRequest.requester_id.in_(
                select(User.id).where(User.full_name.ilike(f"%{word}%"))
            )
        )
    stmt = stmt.order_by(EmployeeRequest.created_at.desc(), EmployeeRequest.id.desc())
    items, total = await paginate(session, stmt, params)
    return make_page([serialize(r, viewer) for r in items], total, params)


async def _load(session: AsyncSession, request_id: int, lock: bool = False) -> EmployeeRequest:
    stmt = (
        select(EmployeeRequest)
        .options(*LOAD_DETAIL)
        .where(EmployeeRequest.id == request_id)
        .execution_options(populate_existing=True)
    )
    if lock:
        # Ikki kishi bir vaqtda tasdiqlasa — ikkinchisi birinchisining natijasini ko'radi
        stmt = stmt.with_for_update(of=EmployeeRequest)
    req = await session.scalar(stmt)
    if req is None:
        raise NotFound()
    return req


async def get_request(session: AsyncSession, user: User, request_id: int) -> RequestDetail:
    viewer = await Viewer.of(session, user)
    req = await _load(session, request_id)
    if not viewer.can_view(req):
        raise NotFound()
    return serialize(req, viewer, detail=True)  # type: ignore[return-value]


async def awaiting_count(session: AsyncSession, user: User) -> int:
    """Menyudagi raqam: qarorimni kutayotgan arizalar."""
    viewer = await Viewer.of(session, user)
    count = await session.scalar(
        select(func.count()).select_from(EmployeeRequest).where(viewer.awaiting())
    )
    return count or 0


# ── Ta'til qoldig'i ──


async def vacation_days_per_year(session: AsyncSession) -> int:
    org_settings = await session.scalar(
        select(Organization.settings).order_by(Organization.id).limit(1)
    )
    value = (org_settings or {}).get("vacation_days_per_year")
    return value if isinstance(value, int) and value > 0 else DEFAULT_VACATION_DAYS


async def vacation_balance(session: AsyncSession, user_id: int, year: int) -> VacationBalance:
    """Qoldiq = yillik kunlar (shaxsiy yoki umumiy) + o'tgan yildan qolgani − ishlatilgani."""
    employee = await session.scalar(select(Employee).where(Employee.user_id == user_id))
    return await _balance(session, employee, user_id, year)


async def _balance(
    session: AsyncSession, employee: Employee | None, user_id: int | None, year: int
) -> VacationBalance:
    rows = await session.execute(
        select(EmployeeRequest.status, func.coalesce(func.sum(EmployeeRequest.days), 0))
        .where(
            EmployeeRequest.requester_id == user_id,
            EmployeeRequest.type == RequestType.VACATION,
            EmployeeRequest.status.in_((RequestStatus.APPROVED, RequestStatus.PENDING)),
            func.extract("year", EmployeeRequest.start_date) == year,
        )
        .group_by(EmployeeRequest.status)
    )
    sums = {status: int(total) for status, total in rows.all()}
    base = (employee.vacation_days if employee else None) or await vacation_days_per_year(session)
    adjustment = await _adjustment(session, employee.id, year) if employee else None
    carried = adjustment.days if adjustment else 0
    entitled = max(base + carried, 0)
    used = sums.get(RequestStatus.APPROVED, 0)
    pending = sums.get(RequestStatus.PENDING, 0)
    return VacationBalance(
        year=year,
        entitled=entitled,
        base=base,
        carried=carried,
        used=used,
        pending=pending,
        remaining=max(entitled - used - pending, 0),
    )


async def _adjustment(
    session: AsyncSession, employee_id: int, year: int
) -> VacationAdjustment | None:
    return await session.scalar(
        select(VacationAdjustment).where(
            VacationAdjustment.employee_id == employee_id, VacationAdjustment.year == year
        )
    )


async def _employee(session: AsyncSession, employee_id: int) -> Employee:
    employee = await session.get(Employee, employee_id)
    if employee is None or employee.deleted_at is not None:
        raise NotFound()
    return employee


async def employee_vacation(session: AsyncSession, employee_id: int, year: int) -> EmployeeVacation:
    """HR uchun: xodimning ta'til hisobi."""
    employee = await _employee(session, employee_id)
    balance = await _balance(session, employee, employee.user_id, year)
    previous = await _balance(session, employee, employee.user_id, year - 1)
    adjustment = await _adjustment(session, employee_id, year)
    return EmployeeVacation(
        **balance.model_dump(),
        vacation_days=employee.vacation_days,
        default_days=await vacation_days_per_year(session),
        note=adjustment.note if adjustment else None,
        previous_remaining=previous.remaining,
    )


async def save_employee_vacation(
    session: AsyncSession, employee_id: int, data: EmployeeVacationUpdate
) -> None:
    employee = await _employee(session, employee_id)
    employee.vacation_days = data.vacation_days
    # Ikki HR bir vaqtda saqlasa, yozuv ikkilanmasin
    await session.execute(select(Employee.id).where(Employee.id == employee_id).with_for_update())
    adjustment = await _adjustment(session, employee_id, data.year)
    if adjustment is None:
        if not data.carried and not data.note:
            return
        adjustment = VacationAdjustment(employee_id=employee_id, year=data.year)
        session.add(adjustment)
    adjustment.days = data.carried
    adjustment.note = data.note


# ── O'rinbosar ──


async def list_delegations(session: AsyncSession, user: User) -> list[ApprovalDelegation]:
    """Men tayinlagan va menga berilgan, hali tugamagan o'rinbosarliklar."""
    today = await org_today(session)
    return list(
        await session.scalars(
            select(ApprovalDelegation)
            .options(joinedload(ApprovalDelegation.user), joinedload(ApprovalDelegation.deputy))
            .where(
                or_(
                    ApprovalDelegation.user_id == user.id,
                    ApprovalDelegation.deputy_id == user.id,
                ),
                ApprovalDelegation.end_date >= today,
            )
            .order_by(ApprovalDelegation.start_date, ApprovalDelegation.id)
        )
    )


async def create_delegation(
    session: AsyncSession, user: User, data: DelegationCreate
) -> list[Notification]:
    if data.end_date < data.start_date or data.end_date < await org_today(session):
        raise BadRequest("request.invalid_period")
    deputy = await session.get(User, data.deputy_id)
    if deputy is None or not deputy.is_active or deputy.id == user.id:
        raise BadRequest("request.invalid_deputy")
    session.add(ApprovalDelegation(user_id=user.id, **data.model_dump()))
    return await notifications.notify(
        session,
        [deputy],
        "delegation_created",
        link="/requests?tab=approvals",
        name=user.full_name,
        period=f"{data.start_date:%d.%m.%Y} – {data.end_date:%d.%m.%Y}",
    )


async def delete_delegation(session: AsyncSession, user: User, delegation_id: int) -> None:
    delegation = await session.get(ApprovalDelegation, delegation_id)
    if delegation is None or delegation.user_id != user.id:
        raise NotFound()
    await session.delete(delegation)


async def _with_deputies(session: AsyncSession, approver: User) -> list[User]:
    """Rahbar va uning hozirgi o'rinbosarlari."""
    today = await org_today(session)
    deputies = await session.scalars(
        select(User)
        .join(ApprovalDelegation, ApprovalDelegation.deputy_id == User.id)
        .where(
            ApprovalDelegation.user_id == approver.id,
            ApprovalDelegation.start_date <= today,
            ApprovalDelegation.end_date >= today,
        )
        .distinct()
    )
    return [approver, *deputies]


# ── Yuborish ──


async def _manager_user_id(session: AsyncSession, user: User) -> int | None:
    """Xodimning rahbari (foydalanuvchi ID si): bevosita rahbar, bo'lmasa bo'lim boshlig'i."""
    employee = user.employee
    if employee is None:
        return None
    candidates: list[int] = []
    if employee.manager_id:
        candidates.append(employee.manager_id)
    if employee.department_id:
        candidates += await department_heads(session, employee.department_id)
    for employee_id in candidates:
        if employee_id == employee.id:
            continue
        manager = await session.scalar(
            select(User)
            .join(Employee, Employee.user_id == User.id)
            .where(Employee.id == employee_id, User.is_active.is_(True))
        )
        if manager is not None and manager.id != user.id:
            return manager.id
    return None


def _validate(data: RequestCreate) -> int | None:
    """Turiga qarab majburiy maydonlarni tekshiradi. Kunlar sonini qaytaradi."""
    if data.type in DATE_TYPES:
        if data.start_date is None or data.end_date is None:
            raise BadRequest("request.dates_required")
        if data.end_date < data.start_date:
            raise BadRequest("request.invalid_period")
        days = (data.end_date - data.start_date).days + 1
        if days > MAX_DAYS:
            raise BadRequest("request.too_long", max=MAX_DAYS)
        return days
    if data.type in MONEY_TYPES and data.amount is None:
        raise BadRequest("request.amount_required")
    if data.type == RequestType.OTHER and not data.reason:
        raise BadRequest("request.reason_required")
    return None


async def _check_overlap(session: AsyncSession, user_id: int, start: date, end: date) -> None:
    clash = await session.scalar(
        select(EmployeeRequest.id).where(
            EmployeeRequest.requester_id == user_id,
            EmployeeRequest.type.in_(DATE_TYPES),
            EmployeeRequest.status.in_((RequestStatus.PENDING, RequestStatus.APPROVED)),
            EmployeeRequest.start_date <= end,
            EmployeeRequest.end_date >= start,
        )
    )
    if clash:
        raise BadRequest("request.overlap", id=clash)


async def create_request(
    session: AsyncSession, user: User, data: RequestCreate
) -> tuple[EmployeeRequest, list[Notification]]:
    days = _validate(data)
    is_dated = data.type in DATE_TYPES
    # Bir vaqtda yuborilgan ikki ariza ta'til qoldig'i va to'qnashuv tekshiruvini chetlab
    # o'tmasin: shu foydalanuvchining arizalari navbat bilan tekshiriladi
    await session.execute(select(User.id).where(User.id == user.id).with_for_update())
    if is_dated:
        assert data.start_date and data.end_date
        await _check_overlap(session, user.id, data.start_date, data.end_date)
    if data.type in LEAVE_TYPES:
        # Ta'til kalendar kunlarda, bayramlar kirmaydi (Mehnat kodeksi)
        assert data.start_date and data.end_date
        cal = await WorkCalendar.load(session, data.start_date, data.end_date)
        days = cal.leave_days(data.start_date, data.end_date)
        if days == 0:
            raise BadRequest("request.only_holidays")
    if data.type == RequestType.VACATION:
        assert data.start_date and days
        balance = await vacation_balance(session, user.id, data.start_date.year)
        if days > balance.remaining:
            raise BadRequest("request.vacation_exceeds", remaining=balance.remaining)

    req = EmployeeRequest(
        type=data.type,
        requester_id=user.id,
        department_id=user.employee.department_id if user.employee else None,
        start_date=data.start_date if is_dated else None,
        end_date=data.end_date if is_dated else None,
        days=days,
        amount=data.amount if data.type in MONEY_TYPES else None,
        currency=data.currency if data.type in MONEY_TYPES else None,
        reason=data.reason,
    )
    stages: list[tuple[ApprovalStage, int | None]] = []
    manager_id = await _manager_user_id(session, user)
    if manager_id:
        stages.append((ApprovalStage.MANAGER, manager_id))
    stages.append((final_stage(data.type), None))
    req.approvals = [
        RequestApproval(
            step=i + 1,
            stage=stage,
            approver_id=approver_id,
            status=ApprovalStatus.PENDING if i == 0 else ApprovalStatus.WAITING,
        )
        for i, (stage, approver_id) in enumerate(stages)
    ]
    session.add(req)
    await session.flush()
    req = await _load(session, req.id)
    sent = await _notify_stage(session, req)
    return req, sent


# ── Qaror ──


async def stage_recipients(
    session: AsyncSession, req: EmployeeRequest, approval: RequestApproval
) -> list[User]:
    if approval.approver_id:
        approver = await session.get(User, approval.approver_id)
        users = await _with_deputies(session, approver) if approver else []
    else:
        users = await users_with_permission(session, STAGE_PERM[approval.stage])
        # Super admin hamma narsani qila oladi, lekin bosqichning asl egalari bo'lsa
        # unga har bir ariza haqida xabar yuborilmaydi
        regular = [u for u in users if u.role != Role.SUPER_ADMIN.value]
        users = regular or users
    return [u for u in users if u.id != req.requester_id]


def _summary(req: EmployeeRequest, lang: str) -> str:
    if req.start_date and req.end_date:
        period = f"{req.start_date:%d.%m.%Y} – {req.end_date:%d.%m.%Y}"
        return t("request.period", lang, period=period, days=req.days or 0)
    if req.amount is not None:
        amount = f"{req.amount:,.0f}".replace(",", " ")
        return f"{amount} {req.currency or ''}".strip()
    return (req.reason or "")[:200]


async def _notify(
    session: AsyncSession,
    users: Sequence[User],
    code: str,
    req: EmployeeRequest,
    action: str | None = None,
    **params: object,
) -> list[Notification]:
    """Har bir foydalanuvchiga o'z tilida (ariza turi ham tarjima qilinadi)."""
    sent: list[Notification] = []
    for user in users:
        sent += await notifications.notify(
            session,
            [user],
            code,
            link=f"/requests?open={req.id}",
            action=action,
            type=t(f"request.type.{req.type.value}", user.language),
            name=req.requester.full_name,
            summary=_summary(req, user.language),
            **params,
        )
    return sent


async def _notify_stage(session: AsyncSession, req: EmployeeRequest) -> list[Notification]:
    """Joriy bosqichni hal qila oladiganlarga: «tasdiqlash kerak» (Telegram'da tugmalar bilan)."""
    current = current_approval(req)
    if current is None:
        return []
    users = await stage_recipients(session, req, current)
    return await _notify(session, users, "request_pending", req, action=f"request:{req.id}")


async def decide(
    session: AsyncSession, user: User, request_id: int, approve: bool, comment: str | None
) -> tuple[EmployeeRequest, list[Notification]]:
    """Joriy bosqich bo'yicha qaror. Oxirgi bosqich tasdiqlansa — ariza tasdiqlanadi."""
    viewer = await Viewer.of(session, user)
    req = await _load(session, request_id, lock=True)
    if not viewer.can_view(req) and not viewer.can_decide(req):
        raise NotFound()
    if req.status != RequestStatus.PENDING:
        raise BadRequest("request.already_decided")
    if req.requester_id == user.id:
        raise Forbidden("request.own")
    current = current_approval(req)
    if current is None or not viewer.can_decide_stage(current):
        raise Forbidden()
    if not approve and not comment:
        raise BadRequest("request.comment_required")

    now = utcnow()
    current.status = ApprovalStatus.APPROVED if approve else ApprovalStatus.REJECTED
    current.decided_by_id = user.id
    current.decided_at = now
    current.comment = comment
    waiting = [a for a in req.approvals if a.status == ApprovalStatus.WAITING]
    requester = req.requester
    if not approve:
        for a in waiting:
            a.status = ApprovalStatus.SKIPPED
        req.status = RequestStatus.REJECTED
        req.decided_at = now
        await session.flush()
        sent = await _notify(
            session, [requester], "request_rejected", req, actor=user.full_name, comment=comment
        )
    elif waiting:
        waiting[0].status = ApprovalStatus.PENDING
        await session.flush()
        sent = await _notify_stage(session, req)
    else:
        req.status = RequestStatus.APPROVED
        req.decided_at = now
        await session.flush()
        sent = await _notify(session, [requester], "request_approved", req, actor=user.full_name)
    return await _load(session, req.id), sent


async def cancel(
    session: AsyncSession, user: User, request_id: int, reason: str | None = None
) -> tuple[EmployeeRequest, list[Notification]]:
    """Arizani bekor qiladi. Tasdiqlangan ta'til bekor bo'lsa, kunlar qoldiqqa qaytadi."""
    viewer = await Viewer.of(session, user)
    req = await _load(session, request_id, lock=True)
    if not viewer.can_view(req):
        raise NotFound()
    if not viewer.can_cancel(req):
        if req.status in (RequestStatus.PENDING, RequestStatus.APPROVED) and (
            req.requester_id != user.id
        ):
            raise Forbidden()
        raise BadRequest("request.cannot_cancel")
    own = req.requester_id == user.id
    was_approved = req.status == RequestStatus.APPROVED
    if not own and not reason:
        raise BadRequest("request.comment_required")
    req.status = RequestStatus.CANCELLED
    req.cancelled_by_id = user.id
    req.cancel_reason = reason
    req.decided_at = utcnow()
    for a in req.approvals:
        if a.status in (ApprovalStatus.PENDING, ApprovalStatus.WAITING):
            a.status = ApprovalStatus.SKIPPED
    await session.flush()
    req = await _load(session, req.id)
    # HR bekor qilsa — egasiga, egasi tasdiqlanganini bekor qilsa — tasdiqlaganlarga xabar
    if not own:
        recipients = [req.requester]
    elif was_approved:
        recipients = [a.decided_by for a in req.approvals if a.decided_by]
    else:
        recipients = []
    unique = {u.id: u for u in recipients if u.id != user.id}
    sent = await _notify(
        session,
        list(unique.values()),
        "request_cancelled",
        req,
        actor=user.full_name,
        reason=reason or "—",
    )
    return req, sent


# ── Kalendar ──


async def calendar(
    session: AsyncSession,
    user: User,
    start: date,
    end: date,
    department_id: int | None = None,
) -> list[CalendarEntry]:
    """Kim qachon ishda emas: tasdiqlangan arizalar (ta'til, kasallik, safar, masofadan).

    HR va barcha xodimlarni ko'ra oladiganlar — hammani; bo'lim rahbari — o'z bo'limini;
    oddiy xodim — o'z bo'limidagi hamkasblarini (sababi ko'rsatilmaydi).
    """
    if end < start or (end - start) > timedelta(days=93):
        raise BadRequest("request.invalid_period")
    stmt = (
        select(EmployeeRequest)
        .options(*LOAD)
        .where(
            EmployeeRequest.status == RequestStatus.APPROVED,
            EmployeeRequest.type.in_(DATE_TYPES),
            EmployeeRequest.start_date <= end,
            EmployeeRequest.end_date >= start,
        )
    )
    see_all = user.can(Perm.REQUESTS_MANAGE) or user.can(Perm.EMPLOYEES_READ_ALL)
    see_reasons: set[int] = set()  # bo'limlar, ularda sababni ko'rish mumkin
    if not see_all:
        own = user.employee.department_id if user.employee else None
        departments: set[int] = {own} if own else set()
        if own and user.can(Perm.EMPLOYEES_READ_DEPARTMENT):
            see_reasons = set(await department_subtree(session, own))
            departments |= see_reasons
        stmt = stmt.where(
            or_(
                EmployeeRequest.requester_id == user.id,
                EmployeeRequest.department_id.in_(departments) if departments else false(),
            )
        )
    if department_id:
        stmt = stmt.where(
            EmployeeRequest.department_id.in_(await department_subtree(session, department_id))
        )
    rows = await session.scalars(stmt.order_by(EmployeeRequest.start_date).limit(1000))
    return [
        CalendarEntry(
            id=r.id,
            user=r.requester,  # type: ignore[arg-type]
            department=r.department,  # type: ignore[arg-type]
            type=r.type
            if see_all or r.requester_id == user.id or r.department_id in see_reasons
            else None,
            start_date=r.start_date,  # type: ignore[arg-type]
            end_date=r.end_date,  # type: ignore[arg-type]
        )
        for r in rows
    ]
