"""Helpdesk mantig'i: kim ijrochi, murojaat holatlari, yozishma, baho."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

from sqlalchemy import and_, case, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.database import utcnow
from app.core.exceptions import BadRequest, Forbidden, NotFound
from app.core.i18n import t
from app.core.permissions import Perm
from app.core.schemas import PageParams
from app.modules.access.service import users_with_permission
from app.modules.assets.models import Asset
from app.modules.employees.models import Employee
from app.modules.helpdesk.models import (
    HelpdeskCategory,
    HelpdeskEvent,
    HelpdeskTicket,
    TicketEventKind,
    TicketPriority,
    TicketStatus,
)
from app.modules.helpdesk.schemas import (
    CategoryIn,
    EventRead,
    HelpdeskStats,
    TicketCreate,
    TicketDetail,
    TicketRow,
    TicketUpdate,
)
from app.modules.notifications import service as notifications
from app.modules.notifications.models import Notification
from app.modules.organization.models import Department
from app.modules.organization.tree import department_ancestors, department_subtree
from app.modules.users.models import User

OPEN = (TicketStatus.NEW, TicketStatus.IN_PROGRESS, TicketStatus.WAITING)
AUTO_CLOSE_DAYS = 5  # hal qilingan murojaat shuncha kundan keyin o'zi yopiladi
PRIORITY_ORDER = {
    TicketPriority.URGENT: 0,
    TicketPriority.HIGH: 1,
    TicketPriority.NORMAL: 2,
    TicketPriority.LOW: 3,
}


@dataclass(frozen=True)
class Viewer:
    user: User
    manage: bool
    category_ids: frozenset[int]  # bo'limim javob beradigan turlar

    @classmethod
    async def of(cls, session: AsyncSession, user: User) -> "Viewer":
        ids: frozenset[int] = frozenset()
        if user.employee and user.employee.department_id:
            departments = await department_ancestors(session, user.employee.department_id)
            ids = frozenset(
                await session.scalars(
                    select(HelpdeskCategory.id).where(
                        HelpdeskCategory.department_id.in_(departments)
                    )
                )
            )
        return cls(user, user.can(Perm.HELPDESK_MANAGE), ids)

    @property
    def is_agent(self) -> bool:
        return self.manage or bool(self.category_ids)

    def handles(self, ticket: HelpdeskTicket) -> bool:
        return (
            self.manage
            or ticket.category_id in self.category_ids
            or ticket.assignee_id == self.user.id
        )


# ── Murojaat turlari ──


async def list_categories(session: AsyncSession, include_inactive: bool) -> list[HelpdeskCategory]:
    stmt = (
        select(HelpdeskCategory)
        .options(joinedload(HelpdeskCategory.department))
        .order_by(HelpdeskCategory.name_uz)
        .execution_options(populate_existing=True)
    )
    if not include_inactive:
        stmt = stmt.where(HelpdeskCategory.is_active.is_(True))
    return list(await session.scalars(stmt))


async def save_category(
    session: AsyncSession, data: CategoryIn, category_id: int | None = None
) -> None:
    category = await session.get(HelpdeskCategory, category_id) if category_id else None
    if category_id and category is None:
        raise NotFound()
    if await session.get(Department, data.department_id) is None:
        raise BadRequest("common.invalid_reference", field="department_id")
    category = category or HelpdeskCategory()
    for field, value in data.model_dump().items():
        setattr(category, field, value)
    session.add(category)


async def delete_category(session: AsyncSession, category_id: int) -> None:
    category = await session.get(HelpdeskCategory, category_id)
    if category is None:
        raise NotFound()
    if await session.scalar(
        select(HelpdeskTicket.id).where(HelpdeskTicket.category_id == category_id).limit(1)
    ):
        raise BadRequest("helpdesk.category_in_use")
    await session.delete(category)


async def agents(session: AsyncSession, category: HelpdeskCategory) -> list[User]:
    """Shu turga javob beradiganlar: bo'lim (va ichki bo'limlar) xodimlari."""
    if category.department_id is None:
        return []
    departments = await department_subtree(session, category.department_id)
    rows = await session.scalars(
        select(User)
        .join(Employee, Employee.user_id == User.id)
        .where(
            Employee.department_id.in_(departments),
            Employee.deleted_at.is_(None),
            User.is_active.is_(True),
        )
        .order_by(User.full_name)
    )
    return list(rows)


async def responsible(
    session: AsyncSession, category: HelpdeskCategory, exclude_id: int | None = None
) -> list[User]:
    """Yangi murojaat kimga aytiladi: ijrochilar, ular bo'lmasa — helpdesk boshqaruvchilari."""
    people = [u for u in await agents(session, category) if u.id != exclude_id]
    if people:
        return people
    managers = await users_with_permission(session, Perm.HELPDESK_MANAGE)
    return [u for u in managers if u.id != exclude_id]


# ── O'qish ──


def _overdue(ticket: HelpdeskTicket) -> bool:
    return ticket.due_at is not None and ticket.status in OPEN and ticket.due_at < utcnow()


def _query():
    return select(HelpdeskTicket).options(
        joinedload(HelpdeskTicket.category),
        joinedload(HelpdeskTicket.requester),
        joinedload(HelpdeskTicket.assignee),
        joinedload(HelpdeskTicket.asset),
    )


def _queue(viewer: Viewer):
    """Men ishlaydigan murojaatlar sharti."""
    if viewer.manage:
        return HelpdeskTicket.id.is_not(None)
    return or_(
        HelpdeskTicket.category_id.in_(viewer.category_ids),
        HelpdeskTicket.assignee_id == viewer.user.id,
    )


async def list_tickets(
    session: AsyncSession,
    user: User,
    params: PageParams,
    *,
    scope: Literal["my", "queue"] = "my",
    status: TicketStatus | Literal["open"] | None = None,
    category_id: int | None = None,
    assigned: Literal["me", "none"] | None = None,
    q: str | None = None,
) -> tuple[list[TicketRow], int]:
    """`my` — o'zim yuborganlar; `queue` — bo'limim navbati (shoshilinch va eskisi birinchi)."""
    if scope == "queue":
        viewer = await Viewer.of(session, user)
        if not viewer.is_agent:
            raise Forbidden()
        stmt = _query().where(_queue(viewer))
        order = (
            HelpdeskTicket.status.in_(OPEN).desc(),
            case(PRIORITY_ORDER, value=HelpdeskTicket.priority, else_=9),
            HelpdeskTicket.due_at.nulls_last(),
            HelpdeskTicket.id,
        )
    else:
        stmt = _query().where(HelpdeskTicket.requester_id == user.id)
        order = (HelpdeskTicket.status.in_(OPEN).desc(), HelpdeskTicket.id.desc())
    if status == "open":
        stmt = stmt.where(HelpdeskTicket.status.in_(OPEN))
    elif status:
        stmt = stmt.where(HelpdeskTicket.status == status)
    if category_id:
        stmt = stmt.where(HelpdeskTicket.category_id == category_id)
    if assigned == "me":
        stmt = stmt.where(HelpdeskTicket.assignee_id == user.id)
    elif assigned == "none":
        stmt = stmt.where(HelpdeskTicket.assignee_id.is_(None))
    if q and q.strip().lstrip("#").isdigit():
        stmt = stmt.where(HelpdeskTicket.id == int(q.strip().lstrip("#")[:9]))
    else:
        for word in (q or "").split()[:5]:
            stmt = stmt.where(
                or_(
                    HelpdeskTicket.title.icontains(word, autoescape=True),
                    HelpdeskTicket.description.icontains(word, autoescape=True),
                )
            )
    total = await session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = await session.scalars(
        stmt.order_by(*order).offset((params.page - 1) * params.page_size).limit(params.page_size)
    )
    return [_row(ticket) for ticket in rows], total


def _row(ticket: HelpdeskTicket) -> TicketRow:
    data = TicketRow.model_validate(ticket)
    data.is_overdue = _overdue(ticket)
    return data


async def _load(session: AsyncSession, viewer: Viewer, ticket_id: int, lock: bool = False):
    if lock:
        await session.execute(
            select(HelpdeskTicket.id).where(HelpdeskTicket.id == ticket_id).with_for_update()
        )
    ticket = await session.scalar(
        _query().where(HelpdeskTicket.id == ticket_id).execution_options(populate_existing=True)
    )
    if ticket is None or not (viewer.handles(ticket) or ticket.requester_id == viewer.user.id):
        raise NotFound()
    return ticket


async def get_access(session: AsyncSession, user: User, ticket_id: int) -> tuple[bool, bool]:
    """Fayllar uchun: (yuklay oladimi, boshqaradimi). Ko'rinmasa — 404."""
    viewer = await Viewer.of(session, user)
    ticket = await _load(session, viewer, ticket_id)
    return ticket.status != TicketStatus.CLOSED, viewer.handles(ticket)


async def detail(session: AsyncSession, user: User, ticket_id: int) -> TicketDetail:
    viewer = await Viewer.of(session, user)
    ticket = await _load(session, viewer, ticket_id)
    agent = viewer.handles(ticket)
    stmt = (
        select(HelpdeskEvent)
        .options(joinedload(HelpdeskEvent.author))
        .where(HelpdeskEvent.ticket_id == ticket_id)
        .order_by(HelpdeskEvent.id)
    )
    if not agent:
        stmt = stmt.where(HelpdeskEvent.kind != TicketEventKind.INTERNAL)
    data = TicketDetail.model_validate(ticket)
    data.is_overdue = _overdue(ticket)
    data.events = [EventRead.model_validate(e) for e in await session.scalars(stmt)]
    data.is_agent = agent
    data.can_rate = (
        ticket.requester_id == user.id
        and ticket.rating is None
        and ticket.status in (TicketStatus.RESOLVED, TicketStatus.CLOSED)
    )
    return data


async def queue_count(session: AsyncSession, user: User) -> int:
    """Menyu raqami: ijrochiga — egasiz va o'ziga biriktirilgan ochiq murojaatlar."""
    viewer = await Viewer.of(session, user)
    mine = HelpdeskTicket.assignee_id == user.id
    if viewer.category_ids:
        mine = or_(
            mine,
            and_(
                HelpdeskTicket.assignee_id.is_(None),
                HelpdeskTicket.category_id.in_(viewer.category_ids),
            ),
        )
    return (
        await session.scalar(
            select(func.count(HelpdeskTicket.id)).where(
                mine,
                HelpdeskTicket.status.in_((TicketStatus.NEW, TicketStatus.IN_PROGRESS)),
            )
        )
        or 0
    )


async def stats(session: AsyncSession, user: User) -> HelpdeskStats:
    viewer = await Viewer.of(session, user)
    if not viewer.is_agent:
        raise Forbidden()
    now = utcnow()
    recent = HelpdeskTicket.resolved_at >= now - timedelta(days=30)
    is_open = HelpdeskTicket.status.in_(OPEN)
    seconds = func.extract("epoch", HelpdeskTicket.resolved_at - HelpdeskTicket.created_at)
    row = (
        await session.execute(
            select(
                func.count().filter(is_open),
                func.count().filter(is_open, HelpdeskTicket.assignee_id.is_(None)),
                func.count().filter(is_open, HelpdeskTicket.due_at < now),
                func.count().filter(recent),
                func.avg(seconds).filter(recent),
                func.avg(HelpdeskTicket.rating).filter(recent),
            ).where(_queue(viewer))
        )
    ).one()
    return HelpdeskStats(
        open=row[0],
        unassigned=row[1],
        overdue=row[2],
        resolved_30d=row[3],
        avg_hours=round(float(row[4]) / 3600, 1) if row[4] is not None else None,
        avg_rating=round(float(row[5]), 1) if row[5] is not None else None,
    )


# ── Yozish ──


def _link(ticket_id: int) -> str:
    return f"/helpdesk/{ticket_id}"


async def _active_category(session: AsyncSession, category_id: int) -> HelpdeskCategory:
    category = await session.get(HelpdeskCategory, category_id)
    if category is None or not category.is_active:
        raise BadRequest("common.invalid_reference", field="category_id")
    return category


def _due(category: HelpdeskCategory, since: datetime) -> datetime | None:
    return since + timedelta(hours=category.sla_hours) if category.sla_hours else None


async def create(
    session: AsyncSession, user: User, data: TicketCreate
) -> tuple[HelpdeskTicket, list[Notification]]:
    category = await _active_category(session, data.category_id)
    if data.asset_id:
        asset = await session.get(Asset, data.asset_id)
        held = asset and user.employee and asset.holder_id == user.employee.id
        if not held and not user.can(Perm.ASSETS_MANAGE):
            raise BadRequest("common.invalid_reference", field="asset_id")
    ticket = HelpdeskTicket(
        **data.model_dump(), requester_id=user.id, due_at=_due(category, utcnow())
    )
    session.add(ticket)
    await session.flush()
    urgent = data.priority == TicketPriority.URGENT
    sent = await notifications.notify(
        session,
        await responsible(session, category, user.id),
        "ticket_urgent" if urgent else "ticket_new",
        link=_link(ticket.id),
        id=ticket.id,
        title=ticket.title,
        name=user.full_name,
    )
    return ticket, sent


def _event(ticket: HelpdeskTicket, author: User, kind: TicketEventKind, body: str) -> HelpdeskEvent:
    return HelpdeskEvent(ticket_id=ticket.id, author_id=author.id, kind=kind, body=body)


async def _other_side(
    session: AsyncSession, ticket: HelpdeskTicket, author: User, code: str, **params: object
) -> list[Notification]:
    """Murojaatchi yozsa — ijrochiga, ijrochi yozsa — murojaatchiga."""
    people = {u.id: u for u in (ticket.requester, ticket.assignee) if u and u.id != author.id}
    return await notifications.notify(
        session,
        list(people.values()),
        code,
        link=_link(ticket.id),
        id=ticket.id,
        title=ticket.title,
        name=author.full_name,
        **params,
    )


async def update_ticket(
    session: AsyncSession, user: User, ticket_id: int, data: TicketUpdate
) -> list[Notification]:
    viewer = await Viewer.of(session, user)
    ticket = await _load(session, viewer, ticket_id, lock=True)
    if not viewer.handles(ticket):
        raise Forbidden()
    if ticket.status == TicketStatus.CLOSED:
        raise BadRequest("helpdesk.closed")
    changes = data.model_dump(exclude_unset=True)
    sent: list[Notification] = []
    if changes.get("priority"):
        ticket.priority = changes["priority"]
    category = ticket.category
    if changes.get("category_id") and changes["category_id"] != ticket.category_id:
        # Boshqa bo'limga o'tkazish: ijrochi bo'shaydi, yangi bo'limga xabar boradi
        category = await _active_category(session, changes["category_id"])
        ticket.category_id = category.id
        ticket.due_at = _due(category, ticket.created_at)
        ticket.assignee_id = None
        if ticket.status == TicketStatus.IN_PROGRESS:
            ticket.status = TicketStatus.NEW
        if not changes.get("assignee_id"):
            sent += await notifications.notify(
                session,
                await responsible(session, category, user.id),
                "ticket_new",
                link=_link(ticket.id),
                id=ticket.id,
                title=ticket.title,
                name=ticket.requester.full_name if ticket.requester else "—",
            )
    if "assignee_id" in changes and changes["assignee_id"] != ticket.assignee_id:
        assignee = None
        if changes["assignee_id"]:
            assignee = await session.get(User, changes["assignee_id"])
            allowed = {u.id for u in await agents(session, category)}
            if (
                assignee is None
                or not assignee.is_active
                or (assignee.id not in allowed and assignee.id != user.id)
            ):
                raise BadRequest("helpdesk.not_agent")
        ticket.assignee_id = assignee.id if assignee else None
        name = assignee.full_name if assignee else "—"
        session.add(_event(ticket, user, TicketEventKind.ASSIGNED, name))
        if assignee and ticket.status == TicketStatus.NEW:
            ticket.status = TicketStatus.IN_PROGRESS
        if assignee and assignee.id != user.id:
            sent += await notifications.notify(
                session,
                [assignee],
                "ticket_assigned",
                link=_link(ticket.id),
                id=ticket.id,
                title=ticket.title,
            )
    return sent


async def set_status(
    session: AsyncSession, user: User, ticket_id: int, status: TicketStatus, comment: str | None
) -> list[Notification]:
    """Ijrochi istalgan holatga o'tkazadi. Murojaatchi — yopadi yoki «hal bo'lmadi» deb
    qayta ochadi."""
    viewer = await Viewer.of(session, user)
    ticket = await _load(session, viewer, ticket_id, lock=True)
    if status == ticket.status:
        return []
    if not viewer.handles(ticket):
        reopen = ticket.status == TicketStatus.RESOLVED and status == TicketStatus.IN_PROGRESS
        if status != TicketStatus.CLOSED and not reopen:
            raise Forbidden()
    if status == TicketStatus.NEW:
        raise BadRequest("helpdesk.bad_status")
    if status in (TicketStatus.RESOLVED, TicketStatus.CLOSED):
        ticket.resolved_at = ticket.resolved_at or utcnow()
    else:
        ticket.resolved_at = None
        ticket.rating = ticket.rating_comment = None
    if ticket.assignee_id is None and viewer.handles(ticket):
        ticket.assignee_id = user.id  # holatini o'zgartirgan ijrochi — egasi
    ticket.status = status
    session.add(_event(ticket, user, TicketEventKind.STATUS, status.value))
    if comment:
        session.add(_event(ticket, user, TicketEventKind.COMMENT, comment))
    code = "ticket_resolved" if status == TicketStatus.RESOLVED else "ticket_status"
    sent = []
    people = {u.id: u for u in (ticket.requester, ticket.assignee) if u and u.id != user.id}
    for person in people.values():
        sent += await notifications.notify(
            session,
            [person],
            code,
            link=_link(ticket.id),
            id=ticket.id,
            title=ticket.title,
            status=t(f"helpdesk.status.{status.value}", person.language),
        )
    return sent


async def add_comment(
    session: AsyncSession, user: User, ticket_id: int, body: str, internal: bool
) -> list[Notification]:
    viewer = await Viewer.of(session, user)
    ticket = await _load(session, viewer, ticket_id, lock=True)
    agent = viewer.handles(ticket)
    if ticket.status == TicketStatus.CLOSED:
        raise BadRequest("helpdesk.closed")
    if internal and not agent:
        raise Forbidden()
    kind = TicketEventKind.INTERNAL if internal else TicketEventKind.COMMENT
    session.add(_event(ticket, user, kind, body))
    ticket.updated_at = utcnow()
    if internal:
        if ticket.assignee is None or ticket.assignee.id == user.id:
            return []
        return await notifications.notify(
            session,
            [ticket.assignee],
            "ticket_comment",
            link=_link(ticket.id),
            id=ticket.id,
            title=ticket.title,
            name=user.full_name,
            text=body[:300],
        )
    if ticket.requester_id == user.id and ticket.status == TicketStatus.WAITING:
        ticket.status = TicketStatus.IN_PROGRESS  # kutilgan javob keldi
        session.add(_event(ticket, user, TicketEventKind.STATUS, TicketStatus.IN_PROGRESS.value))
    return await _other_side(session, ticket, user, "ticket_comment", text=body[:300])


async def rate(
    session: AsyncSession, user: User, ticket_id: int, rating: int, comment: str | None
) -> None:
    """Murojaatchi bahosi. Baho qo'yilsa — murojaat yopiladi."""
    viewer = await Viewer.of(session, user)
    ticket = await _load(session, viewer, ticket_id, lock=True)
    if ticket.requester_id != user.id:
        raise Forbidden()
    if ticket.status not in (TicketStatus.RESOLVED, TicketStatus.CLOSED) or ticket.rating:
        raise BadRequest("helpdesk.cannot_rate")
    ticket.rating, ticket.rating_comment = rating, comment
    if ticket.status == TicketStatus.RESOLVED:
        ticket.status = TicketStatus.CLOSED
        session.add(_event(ticket, user, TicketEventKind.STATUS, TicketStatus.CLOSED.value))


async def auto_close(session: AsyncSession, now: datetime) -> None:
    """Hal qilingan va e'tirozsiz qolgan murojaatlarni yopadi (kunlik ishda)."""
    await session.execute(
        update(HelpdeskTicket)
        .where(
            HelpdeskTicket.status == TicketStatus.RESOLVED,
            HelpdeskTicket.resolved_at < now - timedelta(days=AUTO_CLOSE_DAYS),
        )
        .values(status=TicketStatus.CLOSED)
    )
