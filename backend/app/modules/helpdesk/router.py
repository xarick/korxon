"""Helpdesk API."""

from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Response

from app.core.deps import CurrentUser, SessionDep, require
from app.core.exceptions import Forbidden, NotFound
from app.core.permissions import Perm
from app.core.schemas import Page, PageParams, make_page
from app.modules.helpdesk import service
from app.modules.helpdesk.models import HelpdeskCategory, TicketStatus
from app.modules.helpdesk.schemas import (
    CategoryIn,
    CategoryRead,
    CommentIn,
    HelpdeskAccess,
    HelpdeskStats,
    RatingIn,
    StatusIn,
    TicketCreate,
    TicketDetail,
    TicketRow,
    TicketUpdate,
)
from app.modules.notifications import service as notifications
from app.modules.users.models import User
from app.modules.users.schemas import UserMini

router = APIRouter(prefix="/helpdesk", tags=["helpdesk"])

MANAGE = require(Perm.HELPDESK_MANAGE)


@router.get("/access", response_model=HelpdeskAccess)
async def my_access(user: CurrentUser, session: SessionDep):
    """Navbatni ko'ra olamanmi (bo'limim murojaatlarga javob beradimi)."""
    viewer = await service.Viewer.of(session, user)
    return HelpdeskAccess(is_agent=viewer.is_agent, can_manage=viewer.manage)


@router.get("/categories", response_model=list[CategoryRead])
async def list_categories(user: CurrentUser, session: SessionDep, all: bool = False):
    return await service.list_categories(session, all and user.can(Perm.HELPDESK_MANAGE))


@router.post("/categories", status_code=204)
async def create_category(data: CategoryIn, session: SessionDep, _: User = MANAGE):
    await service.save_category(session, data)
    await session.commit()
    return Response(status_code=204)


@router.put("/categories/{category_id}", status_code=204)
async def update_category(
    category_id: int, data: CategoryIn, session: SessionDep, _: User = MANAGE
):
    await service.save_category(session, data, category_id)
    await session.commit()
    return Response(status_code=204)


@router.delete("/categories/{category_id}", status_code=204)
async def delete_category(category_id: int, session: SessionDep, _: User = MANAGE):
    await service.delete_category(session, category_id)
    await session.commit()
    return Response(status_code=204)


@router.get("/categories/{category_id}/agents", response_model=list[UserMini])
async def list_agents(category_id: int, user: CurrentUser, session: SessionDep):
    """Shu turdagi murojaatni biriktirish mumkin bo'lganlar."""
    if not (await service.Viewer.of(session, user)).is_agent:
        raise Forbidden()
    category = await session.get(HelpdeskCategory, category_id)
    if category is None:
        raise NotFound()
    return await service.agents(session, category)


@router.get("/stats", response_model=HelpdeskStats)
async def stats(user: CurrentUser, session: SessionDep):
    return await service.stats(session, user)


@router.get("/tickets", response_model=Page[TicketRow])
async def list_tickets(
    user: CurrentUser,
    session: SessionDep,
    params: PageParams = Depends(),
    scope: Literal["my", "queue"] = "my",
    status: TicketStatus | Literal["open"] | None = None,
    category_id: int | None = None,
    assigned: Literal["me", "none"] | None = None,
    q: str | None = Query(None, max_length=100),
):
    """Mening murojaatlarim yoki bo'limim navbati (`scope=queue`)."""
    items, total = await service.list_tickets(
        session,
        user,
        params,
        scope=scope,
        status=status,
        category_id=category_id,
        assigned=assigned,
        q=q,
    )
    return make_page(items, total, params)


@router.post("/tickets", response_model=TicketDetail, status_code=201)
async def create_ticket(
    data: TicketCreate, user: CurrentUser, session: SessionDep, background: BackgroundTasks
):
    ticket, sent = await service.create(session, user, data)
    await session.commit()
    notifications.schedule_delivery(background, sent)
    return await service.detail(session, user, ticket.id)


@router.get("/tickets/{ticket_id}", response_model=TicketDetail)
async def get_ticket(ticket_id: int, user: CurrentUser, session: SessionDep):
    return await service.detail(session, user, ticket_id)


@router.patch("/tickets/{ticket_id}", status_code=204)
async def update_ticket(
    ticket_id: int,
    data: TicketUpdate,
    user: CurrentUser,
    session: SessionDep,
    background: BackgroundTasks,
):
    """Biriktirish, boshqa turga o'tkazish, muhimligi (ijrochi). Boshqa bo'limga o'tkazgan
    ijrochi murojaatni endi ko'rmasligi mumkin — shuning uchun javob bo'sh."""
    sent = await service.update_ticket(session, user, ticket_id, data)
    await session.commit()
    notifications.schedule_delivery(background, sent)
    return Response(status_code=204)


@router.post("/tickets/{ticket_id}/status", response_model=TicketDetail)
async def set_status(
    ticket_id: int,
    data: StatusIn,
    user: CurrentUser,
    session: SessionDep,
    background: BackgroundTasks,
):
    sent = await service.set_status(session, user, ticket_id, data.status, data.comment)
    await session.commit()
    notifications.schedule_delivery(background, sent)
    return await service.detail(session, user, ticket_id)


@router.post("/tickets/{ticket_id}/comments", response_model=TicketDetail, status_code=201)
async def add_comment(
    ticket_id: int,
    data: CommentIn,
    user: CurrentUser,
    session: SessionDep,
    background: BackgroundTasks,
):
    """Javob yozish. `internal` — faqat ijrochilar ko'radigan eslatma."""
    sent = await service.add_comment(session, user, ticket_id, data.body, data.internal)
    await session.commit()
    notifications.schedule_delivery(background, sent)
    return await service.detail(session, user, ticket_id)


@router.post("/tickets/{ticket_id}/rate", response_model=TicketDetail)
async def rate_ticket(ticket_id: int, data: RatingIn, user: CurrentUser, session: SessionDep):
    await service.rate(session, user, ticket_id, data.rating, data.comment)
    await session.commit()
    return await service.detail(session, user, ticket_id)
