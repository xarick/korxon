"""Ombor API. Hammasi `warehouse.manage` ruxsati bilan."""

from datetime import date

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request, Response

from app.core import files
from app.core.deps import SessionDep, require
from app.core.i18n import request_lang
from app.core.permissions import Perm
from app.core.schemas import Page, PageParams, make_page
from app.modules.employees.import_export import XLSX_MIME
from app.modules.notifications import service as notifications
from app.modules.users.models import User
from app.modules.warehouse import service
from app.modules.warehouse.models import MovementKind
from app.modules.warehouse.schemas import (
    LabelsIn,
    MovementIn,
    MovementRead,
    ProductDetail,
    ProductIn,
    ProductLabel,
    ProductRead,
    WarehouseIn,
    WarehouseRead,
    WarehouseSummary,
)

MANAGE = require(Perm.WAREHOUSE_MANAGE)

router = APIRouter(prefix="/warehouse", tags=["warehouse"], dependencies=[MANAGE])


@router.get("/summary", response_model=WarehouseSummary)
async def summary(session: SessionDep):
    return await service.summary(session)


@router.get("/warehouses", response_model=list[WarehouseRead])
async def list_warehouses(session: SessionDep):
    return await service.list_warehouses(session)


@router.post("/warehouses", response_model=WarehouseRead, status_code=201)
async def create_warehouse(data: WarehouseIn, session: SessionDep):
    warehouse = await service.save_warehouse(session, data)
    await session.commit()
    return warehouse


@router.put("/warehouses/{warehouse_id}", response_model=WarehouseRead)
async def update_warehouse(warehouse_id: int, data: WarehouseIn, session: SessionDep):
    warehouse = await service.save_warehouse(session, data, warehouse_id)
    await session.commit()
    return warehouse


@router.delete("/warehouses/{warehouse_id}", status_code=204)
async def delete_warehouse(warehouse_id: int, session: SessionDep):
    await service.delete_warehouse(session, warehouse_id)
    await session.commit()
    return Response(status_code=204)


@router.get("/products", response_model=Page[ProductRead])
async def list_products(
    session: SessionDep,
    params: PageParams = Depends(),
    q: str | None = Query(None, max_length=100),
    category: str | None = None,
    warehouse_id: int | None = None,
    low: bool = False,
    include_inactive: bool = False,
):
    """Mahsulotlar va qoldiq. `low=true` — tugab borayotganlari."""
    items, total = await service.list_products(
        session, params, q, category, warehouse_id, low, include_inactive
    )
    return make_page(items, total, params)


@router.post("/products", response_model=ProductDetail, status_code=201)
async def create_product(data: ProductIn, session: SessionDep):
    product = await service.save_product(session, data)
    await session.commit()
    return await service.product_detail(session, product.id)


@router.get("/products/{product_id}", response_model=ProductDetail)
async def get_product(product_id: int, session: SessionDep):
    return await service.product_detail(session, product_id)


@router.put("/products/{product_id}", response_model=ProductDetail)
async def update_product(product_id: int, data: ProductIn, session: SessionDep):
    await service.save_product(session, data, product_id)
    await session.commit()
    return await service.product_detail(session, product_id)


@router.delete("/products/{product_id}", status_code=204)
async def delete_product(product_id: int, session: SessionDep):
    await service.delete_product(session, product_id)
    await session.commit()
    return Response(status_code=204)


@router.get("/movements", response_model=Page[MovementRead])
async def list_movements(
    session: SessionDep,
    params: PageParams = Depends(),
    product_id: int | None = None,
    warehouse_id: int | None = None,
    kind: MovementKind | None = None,
    start: date | None = None,
    end: date | None = None,
):
    items, total = await service.list_movements(
        session,
        params,
        product_id=product_id,
        warehouse_id=warehouse_id,
        kind=kind,
        start=start,
        end=end,
    )
    return make_page(list(items), total, params)


@router.post("/movements", response_model=ProductDetail, status_code=201)
async def create_movement(
    data: MovementIn, session: SessionDep, background: BackgroundTasks, actor: User = MANAGE
):
    """Kirim, chiqim, ko'chirish yoki tuzatish. Javob — mahsulotning yangi qoldig'i."""
    movement, sent = await service.move(session, actor, data)
    await session.commit()
    notifications.schedule_delivery(background, sent)
    return await service.product_detail(session, movement.product_id)


@router.get("/export")
async def export(
    request: Request, session: SessionDep, start: date | None = None, end: date | None = None
):
    """Excel: qoldiqlar va davr harakatlari."""
    content = await service.export(session, request_lang(request), start, end)
    return files.download(content, "ombor.xlsx", XLSX_MIME)


@router.post("/labels", response_model=list[ProductLabel])
async def labels(data: LabelsIn, session: SessionDep):
    """Chop etish uchun QR yorliqlar (QR — mahsulot kartasiga havola)."""
    return await service.labels(session, data.ids)
