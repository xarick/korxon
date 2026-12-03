"""Audit jurnali API (faqat o'qish)."""

from datetime import date, datetime, time, timedelta
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import SessionDep, require
from app.core.permissions import Perm
from app.core.schemas import Page, PageParams, ReadSchema, make_page, paginate
from app.modules.audit.models import AuditLog
from app.modules.users.models import User

router = APIRouter(prefix="/audit", tags=["audit"])


class AuditRead(ReadSchema):
    id: int
    created_at: datetime
    actor_id: int | None
    actor_name: str | None
    action: str
    entity_type: str | None
    entity_id: int | None
    entity_label: str | None
    changes: dict[str, Any] | None
    ip: str | None
    user_agent: str | None


async def _list(
    session: AsyncSession,
    params: PageParams,
    *,
    q: str | None,
    action: str | None,
    entity_type: str | None,
    entity_id: int | None,
    actor_id: int | None,
    date_from: date | None,
    date_to: date | None,
) -> dict:
    stmt = select(AuditLog)
    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                AuditLog.entity_label.ilike(pattern),
                AuditLog.actor_name.ilike(pattern),
                AuditLog.ip.ilike(pattern),
            )
        )
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type)
    if entity_id:
        stmt = stmt.where(AuditLog.entity_id == entity_id)
    if actor_id:
        stmt = stmt.where(AuditLog.actor_id == actor_id)
    # Sanalar — UTC bo'yicha butun kunlar
    if date_from:
        stmt = stmt.where(AuditLog.created_at >= datetime.combine(date_from, time.min))
    if date_to:
        end = datetime.combine(date_to + timedelta(days=1), time.min)
        stmt = stmt.where(AuditLog.created_at < end)
    items, total = await paginate(session, stmt.order_by(AuditLog.id.desc()), params)
    return make_page(items, total, params)


@router.get("", response_model=Page[AuditRead])
async def list_audit(
    session: SessionDep,
    params: PageParams = Depends(),
    q: str | None = None,
    action: str | None = None,
    entity_type: str | None = None,
    entity_id: int | None = None,
    actor_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    _: User = require(Perm.AUDIT_READ),
):
    """Kim, qachon, nimani o'zgartirdi. Yangilari birinchi."""
    return await _list(
        session,
        params,
        q=q,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        actor_id=actor_id,
        date_from=date_from,
        date_to=date_to,
    )
