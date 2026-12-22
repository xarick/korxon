"""Arizalar API."""

from datetime import date

from fastapi import APIRouter, BackgroundTasks, Depends, Query

from app.core.deps import CurrentUser, SessionDep, require
from app.core.permissions import Perm
from app.core.schemas import Page, PageParams
from app.modules.notifications import service as notifications
from app.modules.requests import service
from app.modules.requests.models import RequestStatus, RequestType
from app.modules.requests.schemas import (
    CalendarEntry,
    CancelIn,
    Decision,
    DelegationCreate,
    DelegationRead,
    EmployeeVacation,
    EmployeeVacationUpdate,
    RequestCreate,
    RequestDetail,
    RequestRead,
    VacationBalance,
)
from app.modules.requests.service import RequestFilters, Scope, Viewer
from app.modules.users.models import User

router = APIRouter(prefix="/requests", tags=["requests"])


def filters(
    scope: Scope = "mine",
    status: RequestStatus | None = None,
    type: RequestType | None = None,
    q: str | None = Query(None, max_length=100),
) -> RequestFilters:
    return RequestFilters(scope=scope, status=status, type=type, q=q)


@router.get("", response_model=Page[RequestRead])
async def list_requests(
    user: CurrentUser,
    session: SessionDep,
    f: RequestFilters = Depends(filters),
    params: PageParams = Depends(),
):
    """`mine` — mening arizalarim, `approvals` — qarorimni kutayotganlar, `all` — ko'ra
    oladiganlarimning hammasi."""
    return await service.list_requests(session, user, f, params)


@router.post("", response_model=RequestDetail, status_code=201)
async def create_request(
    data: RequestCreate, user: CurrentUser, session: SessionDep, background: BackgroundTasks
):
    """Ariza yuborish. Birinchi bosqichdagi tasdiqlovchiga bildirishnoma boradi."""
    req, sent = await service.create_request(session, user, data)
    await session.commit()
    notifications.schedule_delivery(background, sent)
    return service.serialize(req, await Viewer.of(session, user), detail=True)


@router.get("/balance", response_model=VacationBalance)
async def balance(user: CurrentUser, session: SessionDep, year: int | None = None):
    """Mening yillik ta'til kunlarim: jami, ishlatilgan, ko'rib chiqilmoqda, qolgan."""
    return await service.vacation_balance(session, user.id, year or date.today().year)


@router.get("/balance/{employee_id}", response_model=EmployeeVacation)
async def employee_balance(
    employee_id: int,
    session: SessionDep,
    year: int | None = Query(None, ge=2000, le=2100),
    _: User = require(Perm.REQUESTS_MANAGE),
):
    """Xodimning ta'til hisobi (HR)."""
    return await service.employee_vacation(session, employee_id, year or date.today().year)


@router.put("/balance/{employee_id}", response_model=EmployeeVacation)
async def save_employee_balance(
    employee_id: int,
    data: EmployeeVacationUpdate,
    session: SessionDep,
    _: User = require(Perm.REQUESTS_MANAGE),
):
    """Shaxsiy ta'til normasi va o'tgan yildan qolgan kunlar (HR)."""
    await service.save_employee_vacation(session, employee_id, data)
    await session.commit()
    return await service.employee_vacation(session, employee_id, data.year)


@router.get("/delegations", response_model=list[DelegationRead])
async def list_delegations(user: CurrentUser, session: SessionDep):
    """O'rinbosarlar: men tayinlagan va menga berilgan."""
    return await service.list_delegations(session, user)


@router.post("/delegations", status_code=204)
async def create_delegation(
    data: DelegationCreate, user: CurrentUser, session: SessionDep, background: BackgroundTasks
):
    """Yo'qligimda arizalarni kim tasdiqlaydi."""
    sent = await service.create_delegation(session, user, data)
    await session.commit()
    notifications.schedule_delivery(background, sent)


@router.delete("/delegations/{delegation_id}", status_code=204)
async def delete_delegation(delegation_id: int, user: CurrentUser, session: SessionDep):
    """O'rinbosarni bekor qilish (faqat tayinlagan kishi)."""
    await service.delete_delegation(session, user, delegation_id)
    await session.commit()


@router.get("/calendar", response_model=list[CalendarEntry])
async def calendar(
    user: CurrentUser,
    session: SessionDep,
    start: date,
    end: date,
    department_id: int | None = None,
):
    """Kim qachon ishda emas (tasdiqlangan arizalar). Ko'pi bilan 3 oylik oraliq."""
    return await service.calendar(session, user, start, end, department_id)


@router.get("/{request_id}", response_model=RequestDetail)
async def get_request(request_id: int, user: CurrentUser, session: SessionDep):
    return await service.get_request(session, user, request_id)


@router.post("/{request_id}/decision", response_model=RequestDetail)
async def decide(
    request_id: int,
    data: Decision,
    user: CurrentUser,
    session: SessionDep,
    background: BackgroundTasks,
):
    """Joriy bosqich bo'yicha tasdiqlash yoki rad etish (rad etilsa izoh majburiy)."""
    req, sent = await service.decide(session, user, request_id, data.approve, data.comment)
    await session.commit()
    notifications.schedule_delivery(background, sent)
    return service.serialize(req, await Viewer.of(session, user), detail=True)


@router.post("/{request_id}/cancel", response_model=RequestDetail)
async def cancel(
    request_id: int,
    user: CurrentUser,
    session: SessionDep,
    background: BackgroundTasks,
    data: CancelIn | None = None,
):
    """Bekor qilish: egasi (kutayotganini yoki hali boshlanmaganini) yoki HR (sababi bilan)."""
    req, sent = await service.cancel(session, user, request_id, data.reason if data else None)
    await session.commit()
    notifications.schedule_delivery(background, sent)
    return service.serialize(req, await Viewer.of(session, user), detail=True)
