"""Ombor mantig'i: qoldiqni harakat bilan birga, qulf ostida yangilash."""

import io
from collections.abc import Sequence
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from openpyxl import Workbook
from openpyxl.styles import Font
from sqlalchemy import Select, and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.config import settings
from app.core.exceptions import BadRequest, Conflict, NotFound
from app.core.i18n import t
from app.core.permissions import Perm
from app.core.schemas import PageParams, paginate
from app.modules.access.service import users_with_permission
from app.modules.assets.service import qr_svg
from app.modules.attendance.calendar import load_rules
from app.modules.employees.models import Employee
from app.modules.notifications import service as notifications
from app.modules.notifications.models import Notification
from app.modules.organization.models import Department
from app.modules.users.models import User
from app.modules.warehouse.models import (
    MovementKind,
    StockBalance,
    StockMovement,
    Warehouse,
    WarehouseProduct,
)
from app.modules.warehouse.schemas import (
    BalanceRead,
    MovementIn,
    ProductDetail,
    ProductIn,
    ProductLabel,
    ProductRead,
    WarehouseIn,
    WarehouseMini,
    WarehouseSummary,
)

EXPORT_LIMIT = 20_000

# ── Omborlar ──


async def list_warehouses(session: AsyncSession) -> list[Warehouse]:
    return list(
        await session.scalars(
            select(Warehouse).order_by(Warehouse.is_active.desc(), Warehouse.name)
        )
    )


async def _get(session: AsyncSession, model, item_id: int):
    item = await session.get(model, item_id)
    if item is None:
        raise NotFound()
    return item


async def save_warehouse(
    session: AsyncSession, data: WarehouseIn, warehouse_id: int | None = None
) -> Warehouse:
    warehouse = await _get(session, Warehouse, warehouse_id) if warehouse_id else Warehouse()
    # Yopiq ombordan mol chiqarib bo'lmaydi — avval bo'shatilsin
    closing = bool(warehouse_id) and warehouse.is_active and not data.is_active
    stock = select(StockBalance.product_id).where(
        StockBalance.warehouse_id == warehouse_id, StockBalance.quantity > 0
    )
    if closing and await session.scalar(stock.limit(1)):
        raise BadRequest("warehouse.has_stock")
    for field, value in data.model_dump().items():
        setattr(warehouse, field, value)
    session.add(warehouse)
    await session.flush()
    return warehouse


async def delete_warehouse(session: AsyncSession, warehouse_id: int) -> None:
    warehouse = await _get(session, Warehouse, warehouse_id)
    used = select(StockMovement.id).where(
        or_(
            StockMovement.warehouse_id == warehouse_id,
            StockMovement.to_warehouse_id == warehouse_id,
        )
    )
    if await session.scalar(used.limit(1)):
        raise BadRequest("warehouse.in_use")
    await session.delete(warehouse)


# ── Mahsulotlar ──


def _quantity(warehouse_id: int | None = None):
    stmt = select(func.coalesce(func.sum(StockBalance.quantity), 0)).where(
        StockBalance.product_id == WarehouseProduct.id
    )
    if warehouse_id:
        stmt = stmt.where(StockBalance.warehouse_id == warehouse_id)
    return stmt.correlate(WarehouseProduct).scalar_subquery()


def _low():
    """Umumiy qoldiq belgilangan eng kam miqdordan oz."""
    return and_(
        WarehouseProduct.is_active.is_(True),
        WarehouseProduct.min_quantity.is_not(None),
        _quantity() < WarehouseProduct.min_quantity,
    )


def _products(
    q: str | None,
    category: str | None,
    warehouse_id: int | None,
    low: bool,
    include_inactive: bool,
) -> Select:
    stmt = select(WarehouseProduct, _quantity(warehouse_id), func.coalesce(_low(), False))
    for word in (q or "").split()[:5]:
        stmt = stmt.where(
            or_(
                WarehouseProduct.name.icontains(word, autoescape=True),
                WarehouseProduct.sku.icontains(word, autoescape=True),
            )
        )
    if category:
        stmt = stmt.where(WarehouseProduct.category == category)
    if warehouse_id:
        stmt = stmt.where(_quantity(warehouse_id) > 0)
    if low:
        stmt = stmt.where(_low())
    if not include_inactive:
        stmt = stmt.where(WarehouseProduct.is_active.is_(True))
    return stmt.order_by(WarehouseProduct.name, WarehouseProduct.id)


def _read(product: WarehouseProduct, quantity: Decimal, low: bool) -> ProductRead:
    data = ProductRead.model_validate(product)
    data.quantity, data.is_low = quantity, bool(low)
    return data


async def list_products(
    session: AsyncSession,
    params: PageParams,
    q: str | None = None,
    category: str | None = None,
    warehouse_id: int | None = None,
    low: bool = False,
    include_inactive: bool = False,
) -> tuple[list[ProductRead], int]:
    stmt = _products(q, category, warehouse_id, low, include_inactive)
    total = await session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = await session.execute(
        stmt.offset((params.page - 1) * params.page_size).limit(params.page_size)
    )
    return [_read(*row) for row in rows.all()], total


async def product_detail(session: AsyncSession, product_id: int) -> ProductDetail:
    row = (
        await session.execute(
            select(WarehouseProduct, _quantity(), func.coalesce(_low(), False)).where(
                WarehouseProduct.id == product_id
            )
        )
    ).one_or_none()
    if row is None:
        raise NotFound()
    balances = await session.execute(
        select(Warehouse, StockBalance.quantity)
        .join(StockBalance, StockBalance.warehouse_id == Warehouse.id)
        .where(StockBalance.product_id == product_id, StockBalance.quantity > 0)
        .order_by(Warehouse.name)
    )
    return ProductDetail(
        **_read(*row).model_dump(),
        balances=[
            BalanceRead(warehouse=WarehouseMini.model_validate(w), quantity=quantity)
            for w, quantity in balances.all()
        ],
    )


async def save_product(
    session: AsyncSession, data: ProductIn, product_id: int | None = None
) -> WarehouseProduct:
    product = await _get(session, WarehouseProduct, product_id) if product_id else None
    changes = data.model_dump()
    sku = changes.pop("sku")
    if sku and await session.scalar(
        select(WarehouseProduct.id).where(
            WarehouseProduct.sku == sku, WarehouseProduct.id != (product_id or 0)
        )
    ):
        raise Conflict("warehouse.sku_taken", sku=sku)
    if product is None:
        product = WarehouseProduct(sku=sku or "")
    elif sku:
        product.sku = sku
    for field, value in changes.items():
        setattr(product, field, value)
    if not product.sku:
        product.sku = await _next_sku(session)
    session.add(product)
    await session.flush()
    return product


async def _next_sku(session: AsyncSession) -> str:
    number = (await session.scalar(select(func.max(WarehouseProduct.id))) or 0) + 1
    while await session.scalar(
        select(WarehouseProduct.id).where(WarehouseProduct.sku == f"M-{number:05d}")
    ):
        number += 1
    return f"M-{number:05d}"


async def delete_product(session: AsyncSession, product_id: int) -> None:
    """Harakati bor mahsulot o'chirilmaydi — faolsizlantiriladi (tarix saqlanadi)."""
    product = await _get(session, WarehouseProduct, product_id)
    if await session.scalar(
        select(StockMovement.id).where(StockMovement.product_id == product_id).limit(1)
    ):
        raise BadRequest("warehouse.product_in_use")
    await session.delete(product)


async def summary(session: AsyncSession) -> WarehouseSummary:
    products = await session.scalar(
        select(func.count(WarehouseProduct.id)).where(WarehouseProduct.is_active.is_(True))
    )
    value = await session.scalar(
        select(func.sum(StockBalance.quantity * WarehouseProduct.price)).join(
            WarehouseProduct, WarehouseProduct.id == StockBalance.product_id
        )
    )

    async def distinct(column) -> list[str]:
        return list(
            await session.scalars(
                select(column).where(column.is_not(None)).distinct().order_by(column)
            )
        )

    return WarehouseSummary(
        products=products or 0,
        low=await low_count(session),
        value=(value or Decimal(0)).quantize(Decimal("0.01")),
        categories=await distinct(WarehouseProduct.category),
        units=await distinct(WarehouseProduct.unit),
    )


async def low_count(session: AsyncSession) -> int:
    return await session.scalar(select(func.count(WarehouseProduct.id)).where(_low())) or 0


async def low_products(session: AsyncSession) -> list[tuple[WarehouseProduct, Decimal]]:
    rows = await session.execute(
        select(WarehouseProduct, _quantity()).where(_low()).order_by(WarehouseProduct.name)
    )
    return [(product, quantity) for product, quantity in rows.all()]


# ── Harakatlar ──


async def _balance(session: AsyncSession, product_id: int, warehouse_id: int) -> StockBalance:
    balance = await session.get(StockBalance, (product_id, warehouse_id), populate_existing=True)
    if balance is None:
        balance = StockBalance(
            product_id=product_id, warehouse_id=warehouse_id, quantity=Decimal(0)
        )
        session.add(balance)
    return balance


async def _active_warehouse(session: AsyncSession, warehouse_id: int, field: str) -> None:
    warehouse = await session.get(Warehouse, warehouse_id)
    if warehouse is None or not warehouse.is_active:
        raise BadRequest("common.invalid_reference", field=field)


def number(value: Decimal) -> str:
    """12.500 → "12.5", 3.000 → "3"."""
    return f"{value:f}".rstrip("0").rstrip(".") if "." in f"{value:f}" else f"{value:f}"


async def move(
    session: AsyncSession, actor: User, data: MovementIn
) -> tuple[StockMovement, list[Notification]]:
    """Harakat yozadi. Mahsulot qatori qulflanadi: parallel chiqimlar navbat bilan tekshiriladi,
    qoldiq manfiy bo'lib qolmaydi."""
    product = await session.scalar(
        select(WarehouseProduct)
        .where(WarehouseProduct.id == data.product_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if product is None or (not product.is_active and data.kind == MovementKind.IN):
        raise BadRequest("common.invalid_reference", field="product_id")
    if data.kind != MovementKind.ADJUST and data.quantity <= 0:
        raise BadRequest("warehouse.quantity_required")
    await _active_warehouse(session, data.warehouse_id, "warehouse_id")
    for field, model in (("employee_id", Employee), ("department_id", Department)):
        value = getattr(data, field)
        if value and await session.get(model, value) is None:
            raise BadRequest("common.invalid_reference", field=field)

    was = await session.scalar(select(_quantity()).where(WarehouseProduct.id == product.id))
    balance = await _balance(session, product.id, data.warehouse_id)
    quantity = data.quantity
    if data.kind == MovementKind.IN:
        balance.quantity += quantity
        if data.price is not None:
            product.price = data.price
    elif data.kind == MovementKind.ADJUST:
        quantity = data.quantity - balance.quantity
        if quantity == 0:
            raise BadRequest("warehouse.nothing_changed")
        balance.quantity = data.quantity
    else:
        if balance.quantity < quantity:
            raise BadRequest(
                "warehouse.not_enough", available=number(balance.quantity), unit=product.unit
            )
        balance.quantity -= quantity
    target_id = None
    if data.kind == MovementKind.TRANSFER:
        target_id = data.to_warehouse_id
        if target_id is None or target_id == data.warehouse_id:
            raise BadRequest("warehouse.target_required")
        await _active_warehouse(session, target_id, "to_warehouse_id")
        (await _balance(session, product.id, target_id)).quantity += quantity
    movement = StockMovement(
        **data.model_dump(exclude={"quantity", "to_warehouse_id"}),
        to_warehouse_id=target_id,
        quantity=quantity,
        balance_after=balance.quantity,
        actor_id=actor.id,
    )
    session.add(movement)
    await session.flush()
    return movement, await _warn_low(session, actor, product, was or Decimal(0))


async def _warn_low(
    session: AsyncSession, actor: User, product: WarehouseProduct, was: Decimal
) -> list[Notification]:
    """Qoldiq aynan shu harakat bilan chegaradan tushganda bir marta xabar beriladi."""
    limit = product.min_quantity
    if limit is None or was < limit:
        return []
    left = await session.scalar(select(_quantity()).where(WarehouseProduct.id == product.id))
    if left is None or left >= limit:
        return []
    users = await users_with_permission(session, Perm.WAREHOUSE_MANAGE)
    return await notifications.notify(
        session,
        [u for u in users if u.id != actor.id],
        "stock_low",
        link=f"/warehouse?product={product.id}",
        name=product.name,
        left=number(left),
        unit=product.unit,
    )


async def _movements(
    session: AsyncSession,
    product_id: int | None,
    warehouse_id: int | None,
    kind: MovementKind | None,
    start: date | None,
    end: date | None,
) -> Select:
    stmt = (
        select(StockMovement)
        .options(
            joinedload(StockMovement.product),
            joinedload(StockMovement.warehouse),
            joinedload(StockMovement.to_warehouse),
            joinedload(StockMovement.employee),
            joinedload(StockMovement.department),
            joinedload(StockMovement.actor),
        )
        .order_by(StockMovement.id.desc())
    )
    if product_id:
        stmt = stmt.where(StockMovement.product_id == product_id)
    if warehouse_id:
        stmt = stmt.where(
            or_(
                StockMovement.warehouse_id == warehouse_id,
                StockMovement.to_warehouse_id == warehouse_id,
            )
        )
    if kind:
        stmt = stmt.where(StockMovement.kind == kind)
    if start or end:
        tz = (await load_rules(session)).tz
        if start:
            stmt = stmt.where(StockMovement.created_at >= datetime.combine(start, time(), tz))
        if end:
            until = datetime.combine(end + timedelta(days=1), time(), tz)
            stmt = stmt.where(StockMovement.created_at < until)
    return stmt


async def list_movements(
    session: AsyncSession, params: PageParams, **filters
) -> tuple[Sequence[StockMovement], int]:
    return await paginate(session, await _movements(session, **filters), params)


# ── Excel va yorliqlar ──


def _sheet(wb: Workbook, title: str, header: list[str], rows: list[list], widths: list[int]):
    ws = wb.create_sheet(title)
    ws.append(header)
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for row in rows:
        # Formula sifatida o'qilib ketmasin: foydalanuvchi matni «=...» bilan boshlanishi mumkin
        ws.append(row)
        for cell in ws[ws.max_row]:
            if cell.data_type == "f":
                cell.data_type = "s"
    for index, width in enumerate(widths):
        ws.column_dimensions[chr(ord("A") + index)].width = width
    ws.freeze_panes = "A2"


async def export(session: AsyncSession, lang: str, start: date | None, end: date | None) -> bytes:
    """Ikki varaqli Excel: joriy qoldiqlar va davr harakatlari."""

    def col(*keys: str) -> list[str]:
        return [t(f"warehouse.col.{k}", lang) for k in keys]

    tz = (await load_rules(session)).tz
    products = await session.execute(_products(None, None, None, False, False))
    stock = [
        [
            p.sku,
            p.name,
            p.category or "",
            p.unit,
            float(quantity),
            float(p.min_quantity) if p.min_quantity is not None else None,
            float(p.price) if p.price is not None else None,
            float(quantity * p.price) if p.price is not None else None,
        ]
        for p, quantity, _low_flag in products.all()
    ]
    stmt = await _movements(session, None, None, None, start, end)
    moves = [
        [
            f"{m.created_at.astimezone(tz):%d.%m.%Y %H:%M}",
            t(f"warehouse.kind.{m.kind.value}", lang),
            m.product.sku,
            m.product.name,
            float(m.quantity),
            m.product.unit,
            m.warehouse.name + (f" → {m.to_warehouse.name}" if m.to_warehouse else ""),
            m.partner
            or (m.employee.full_name if m.employee else "")
            or (m.department.name_uz if m.department else ""),
            m.document_no or "",
            m.actor.full_name if m.actor else "",
            m.note or "",
        ]
        for m in await session.scalars(stmt.limit(EXPORT_LIMIT))
    ]
    wb = Workbook()
    wb.remove(wb.active)
    _sheet(
        wb,
        t("warehouse.sheet.stock", lang),
        col("sku", "name", "category", "unit", "quantity", "min", "price", "value"),
        stock,
        [12, 40, 20, 10, 12, 12, 14, 16],
    )
    _sheet(
        wb,
        t("warehouse.sheet.moves", lang),
        col(
            *("date", "kind", "sku", "name", "quantity", "unit"),
            *("warehouse", "partner", "document", "actor", "note"),
        ),
        moves,
        [18, 14, 12, 40, 12, 10, 28, 30, 16, 28, 30],
    )
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


async def labels(session: AsyncSession, ids: list[int]) -> list[ProductLabel]:
    rows = await session.scalars(
        select(WarehouseProduct).where(WarehouseProduct.id.in_(ids)).order_by(WarehouseProduct.id)
    )
    base = settings.public_url.rstrip("/")
    return [
        ProductLabel(
            id=p.id, sku=p.sku, name=p.name, svg=qr_svg(f"{base}/warehouse?product={p.id}")
        )
        for p in rows
    ]
