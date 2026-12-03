"""Arizalar API."""

from datetime import date

from fastapi import APIRouter, BackgroundTasks, Depends, Query

from app.core.deps import CurrentUser, SessionDep
from app.core.schemas import Page, PageParams
from app.modules.notifications import service as notifications
from app.modules.requests import service
from app.modules.requests.models import RequestStatus, RequestType
from app.modules.requests.schemas import (
    CalendarEntry,
    Decision,
    RequestCreate,
    RequestDetail,
    RequestRead,
    VacationBalance,
)
from app.modules.requests.service import RequestFilters, Scope, Viewer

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
    return service.serialize(req, Viewer.of(user), detail=True)


@router.get("/balance", response_model=VacationBalance)
async def balance(user: CurrentUser, session: SessionDep, year: int | None = None):
    """Mening yillik ta'til kunlarim: jami, ishlatilgan, ko'rib chiqilmoqda, qolgan."""
    return await service.vacation_balance(session, user.id, year or date.today().year)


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
    return service.serialize(req, Viewer.of(user), detail=True)


@router.post("/{request_id}/cancel", response_model=RequestDetail)
async def cancel(request_id: int, user: CurrentUser, session: SessionDep):
    """Ko'rib chiqilayotgan arizani qaytarib olish (faqat egasi)."""
    req = await service.cancel(session, user, request_id)
    await session.commit()
    return service.serialize(req, Viewer.of(user), detail=True)
