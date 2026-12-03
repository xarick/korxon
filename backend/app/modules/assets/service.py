"""Aktivlar biznes logikasi: hisob, xodimga berish, qaytarish, holatlar va tarix.

Holatlar:
- `in_stock` → `in_use` faqat «berish» orqali (xodim tanlanadi);
- `in_use` → boshqa xodimga «berish» (o'tkazish) yoki `in_stock`/`repair`/`lost`/`written_off`;
- `repair`, `lost` → `in_stock` (tiklash) yoki `written_off`;
- `written_off` — yakuniy holat.
"""

import io
from datetime import date, timedelta
from decimal import Decimal

import segno
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.config import settings
from app.core.exceptions import BadRequest, Conflict, NotFound
from app.core.schemas import PageParams, make_page, paginate
from app.modules.assets.models import Asset, AssetCategory, AssetEvent, AssetEventKind, AssetStatus
from app.modules.assets.schemas import (
    AssetCreate,
    AssetDetail,
    AssetRead,
    AssetSummary,
    AssetUpdate,
    Label,
)
from app.modules.employees.enums import EmploymentStatus
from app.modules.employees.models import Employee
from app.modules.notifications import service as notifications
from app.modules.notifications.models import Notification
from app.modules.organization.models import Branch, Department
from app.modules.users.models import User

LOAD = (joinedload(Asset.holder), joinedload(Asset.branch), joinedload(Asset.department))

# Qaysi holatdan qaysi holatga «holat» amali bilan o'tish mumkin
TRANSITIONS: dict[AssetStatus, frozenset[AssetStatus]] = {
    AssetStatus.IN_STOCK: frozenset(
        {AssetStatus.REPAIR, AssetStatus.LOST, AssetStatus.WRITTEN_OFF}
    ),
    AssetStatus.IN_USE: frozenset(
        {AssetStatus.IN_STOCK, AssetStatus.REPAIR, AssetStatus.LOST, AssetStatus.WRITTEN_OFF}
    ),
    AssetStatus.REPAIR: frozenset({AssetStatus.IN_STOCK, AssetStatus.WRITTEN_OFF}),
    AssetStatus.LOST: frozenset({AssetStatus.IN_STOCK, AssetStatus.WRITTEN_OFF}),
    AssetStatus.WRITTEN_OFF: frozenset(),
}
EVENT_FOR_STATUS = {
    AssetStatus.REPAIR: AssetEventKind.REPAIR,
    AssetStatus.LOST: AssetEventKind.LOST,
    AssetStatus.WRITTEN_OFF: AssetEventKind.WRITTEN_OFF,
}


def serialize(asset: Asset, full: bool) -> AssetRead:
    data = AssetRead.model_validate(asset)
    if not full:
        data.purchase_price = None
        data.notes = None
    return data


# ── O'qish ──


async def list_assets(
    session: AsyncSession,
    params: PageParams,
    *,
    q: str | None = None,
    category: AssetCategory | None = None,
    status: AssetStatus | None = None,
    holder_id: int | None = None,
    department_id: int | None = None,
) -> dict:
    stmt = select(Asset).options(*LOAD)
    for word in (q or "").split()[:5]:
        pattern = f"%{word}%"
        stmt = stmt.where(
            or_(
                Asset.name.ilike(pattern),
                Asset.inventory_number.ilike(pattern),
                Asset.serial_number.ilike(pattern),
                Asset.brand.ilike(pattern),
                Asset.model.ilike(pattern),
                Asset.holder_id.in_(
                    select(Employee.id).where(
                        or_(Employee.last_name.ilike(pattern), Employee.first_name.ilike(pattern))
                    )
                ),
            )
        )
    if category:
        stmt = stmt.where(Asset.category == category)
    if status:
        stmt = stmt.where(Asset.status == status)
    if holder_id:
        stmt = stmt.where(Asset.holder_id == holder_id)
    if department_id:
        stmt = stmt.where(Asset.department_id == department_id)
    items, total = await paginate(session, stmt.order_by(Asset.id.desc()), params)
    return make_page([serialize(a, full=True) for a in items], total, params)


async def my_assets(session: AsyncSession, user: User) -> list[AssetRead]:
    if user.employee_id is None:
        return []
    rows = await session.scalars(
        select(Asset).options(*LOAD).where(Asset.holder_id == user.employee_id).order_by(Asset.name)
    )
    return [serialize(a, full=False) for a in rows]


async def _get(session: AsyncSession, asset_id: int, lock: bool = False) -> Asset:
    stmt = (
        select(Asset)
        .options(*LOAD)
        .where(Asset.id == asset_id)
        .execution_options(populate_existing=True)
    )
    if lock:
        # Ikki kishi bir vaqtda bersa yoki holatini o'zgartirsa — navbat bilan
        stmt = stmt.with_for_update(of=Asset)
    asset = await session.scalar(stmt)
    if asset is None:
        raise NotFound()
    return asset


async def get_detail(session: AsyncSession, user: User, asset_id: int, manage: bool) -> AssetDetail:
    """QR kodni skanerlagan har bir xodim aktivni ko'radi; narx, izoh va tarix — boshqaruvchi
    va aktiv egasiga."""
    asset = await _get(session, asset_id)
    holder = asset.holder_id is not None and asset.holder_id == user.employee_id
    data = AssetDetail(**serialize(asset, full=manage).model_dump())
    if manage or holder:
        events = await session.scalars(
            select(AssetEvent)
            .options(joinedload(AssetEvent.employee), joinedload(AssetEvent.actor))
            .where(AssetEvent.asset_id == asset.id)
            .order_by(AssetEvent.created_at.desc(), AssetEvent.id.desc())
        )
        data.events = [e for e in events]  # type: ignore[misc]
    data.can_manage = manage
    return data


async def summary(session: AsyncSession) -> AssetSummary:
    by_status = dict(
        (await session.execute(select(Asset.status, func.count()).group_by(Asset.status))).all()
    )
    by_category = dict(
        (await session.execute(select(Asset.category, func.count()).group_by(Asset.category))).all()
    )
    value_rows = await session.execute(
        select(Asset.currency, func.coalesce(func.sum(Asset.purchase_price), 0))
        .where(Asset.status != AssetStatus.WRITTEN_OFF)
        .group_by(Asset.currency)
    )
    soon = date.today() + timedelta(days=30)
    expiring = await session.scalar(
        select(func.count())
        .select_from(Asset)
        .where(
            Asset.warranty_until.between(date.today(), soon),
            Asset.status != AssetStatus.WRITTEN_OFF,
        )
    )
    return AssetSummary(
        total=sum(by_status.values()),
        by_status=by_status,
        by_category=by_category,
        value={currency: Decimal(total) for currency, total in value_rows.all() if total},
        warranty_expiring=expiring or 0,
    )


# ── Yozish ──


async def _check_refs(session: AsyncSession, data: AssetCreate | AssetUpdate) -> None:
    for field, model in (("branch_id", Branch), ("department_id", Department)):
        value = getattr(data, field, None)
        if value is not None and await session.get(model, value) is None:
            raise BadRequest("common.invalid_reference", field=field)


async def _number_taken(session: AsyncSession, number: str, exclude: int | None = None) -> bool:
    stmt = select(Asset.id).where(func.lower(Asset.inventory_number) == number.lower())
    if exclude:
        stmt = stmt.where(Asset.id != exclude)
    return await session.scalar(stmt) is not None


def _event(asset: Asset, kind: AssetEventKind, actor: User, **fields) -> AssetEvent:
    return AssetEvent(asset_id=asset.id, kind=kind, actor_id=actor.id, **fields)


async def create_asset(
    session: AsyncSession, actor: User, data: AssetCreate
) -> tuple[Asset, list[Notification]]:
    await _check_refs(session, data)
    if data.inventory_number and await _number_taken(session, data.inventory_number):
        raise Conflict("asset.number_taken")
    fields = data.model_dump(exclude={"holder_id"}, exclude_none=True)
    asset = Asset(**{**fields, "inventory_number": data.inventory_number or "-"})
    session.add(asset)
    await session.flush()
    if not data.inventory_number:
        number, suffix = f"INV-{asset.id:05d}", 1
        # Qo'lda shu ko'rinishdagi raqam kiritilgan bo'lishi mumkin
        while await _number_taken(session, number, exclude=asset.id):
            suffix += 1
            number = f"INV-{asset.id:05d}-{suffix}"
        asset.inventory_number = number
    session.add(_event(asset, AssetEventKind.CREATED, actor))
    sent: list[Notification] = []
    if data.holder_id:
        sent = await assign(session, actor, asset.id, data.holder_id, None)
    await session.flush()
    return await _get(session, asset.id), sent


async def update_asset(session: AsyncSession, asset_id: int, data: AssetUpdate) -> Asset:
    asset = await _get(session, asset_id)
    await _check_refs(session, data)
    changes = data.model_dump(exclude_unset=True)
    number = changes.get("inventory_number")
    if "inventory_number" in changes and not number:
        raise BadRequest("common.field_required", field="inventory_number")
    if number and await _number_taken(session, number, exclude=asset.id):
        raise Conflict("asset.number_taken")
    for field in ("name", "category", "currency"):
        if field in changes and changes[field] is None:
            raise BadRequest("common.field_required", field=field)
    for field, value in changes.items():
        setattr(asset, field, value)
    await session.flush()
    return await _get(session, asset.id)


async def delete_asset(session: AsyncSession, asset_id: int) -> None:
    """Faqat hech kimga berilmagan (xato kiritilgan) aktiv o'chiriladi. Qolganlari —
    hisobdan chiqariladi, tarixi saqlanadi."""
    asset = await _get(session, asset_id)
    used = await session.scalar(
        select(AssetEvent.id).where(
            AssetEvent.asset_id == asset.id, AssetEvent.kind != AssetEventKind.CREATED
        )
    )
    if used or asset.status != AssetStatus.IN_STOCK:
        raise BadRequest("asset.has_history")
    await session.delete(asset)


async def assign(
    session: AsyncSession, actor: User, asset_id: int, employee_id: int, note: str | None
) -> list[Notification]:
    """Aktivni xodimga berish. Boshqa xodimda bo'lsa — undan qaytarilib, yangisiga beriladi."""
    asset = await _get(session, asset_id, lock=True)
    if asset.status not in (AssetStatus.IN_STOCK, AssetStatus.IN_USE):
        raise BadRequest("asset.not_available")
    employee = await session.get(Employee, employee_id)
    if employee is None:
        raise BadRequest("common.invalid_reference", field="employee_id")
    if employee.employment_status == EmploymentStatus.DISMISSED:
        raise BadRequest("asset.employee_dismissed")
    if asset.holder_id == employee.id:
        raise BadRequest("asset.already_assigned")
    if asset.holder_id:
        session.add(_event(asset, AssetEventKind.RETURNED, actor, employee_id=asset.holder_id))
    asset.holder_id = employee.id
    asset.assigned_at = date.today()
    asset.status = AssetStatus.IN_USE
    session.add(_event(asset, AssetEventKind.ASSIGNED, actor, employee_id=employee.id, note=note))
    await session.flush()
    recipient = await session.get(User, employee.user_id) if employee.user_id else None
    if recipient is None or recipient.id == actor.id:
        return []
    return await notifications.notify(
        session,
        [recipient],
        "asset_assigned",
        link=f"/assets/{asset.id}",
        name=asset.name,
        number=asset.inventory_number,
    )


async def change_status(
    session: AsyncSession, actor: User, asset_id: int, status: AssetStatus, note: str | None
) -> Asset:
    asset = await _get(session, asset_id, lock=True)
    if status == AssetStatus.IN_USE:
        raise BadRequest("asset.use_assign")
    if status not in TRANSITIONS[asset.status]:
        raise BadRequest("asset.invalid_transition")
    holder = asset.holder_id
    if holder:
        # Qaytarish voqeasi (omborga qaytarilsa izoh shu yerga yoziladi)
        returned_note = note if status == AssetStatus.IN_STOCK else None
        session.add(
            _event(asset, AssetEventKind.RETURNED, actor, employee_id=holder, note=returned_note)
        )
    if status == AssetStatus.IN_STOCK and asset.status in (AssetStatus.REPAIR, AssetStatus.LOST):
        session.add(_event(asset, AssetEventKind.RESTORED, actor, note=note))
    elif status in EVENT_FOR_STATUS:
        session.add(_event(asset, EVENT_FOR_STATUS[status], actor, employee_id=holder, note=note))
    asset.status = status
    asset.holder_id = None
    asset.assigned_at = None
    await session.flush()
    return await _get(session, asset.id)


# ── QR yorliqlar ──


def asset_url(asset_id: int) -> str:
    return f"{settings.public_url.rstrip('/')}/assets/{asset_id}"


def qr_svg(text: str) -> str:
    qr = segno.make(text, error="m")
    buffer = io.BytesIO()
    qr.save(buffer, kind="svg", scale=4, border=1, xmldecl=False, svgclass=None, lineclass=None)
    return buffer.getvalue().decode()


async def labels(session: AsyncSession, ids: list[int]) -> list[Label]:
    rows = await session.scalars(select(Asset).where(Asset.id.in_(ids)).order_by(Asset.id))
    return [
        Label(
            id=a.id, inventory_number=a.inventory_number, name=a.name, svg=qr_svg(asset_url(a.id))
        )
        for a in rows
    ]
