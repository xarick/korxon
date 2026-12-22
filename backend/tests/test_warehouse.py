"""Ombor: kirim, chiqim, ko'chirish, tuzatish, ogohlantirish va Excel."""

import asyncio
import io

from httpx import AsyncClient
from openpyxl import load_workbook
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Role
from tests.conftest import create_user, login
from tests.test_requests import _notifications


async def test_stock(client: AsyncClient, session: AsyncSession, admin_headers):
    keeper = await create_user(session, Role.SUPER_ADMIN, "keeper@example.com")
    await create_user(session, Role.EMPLOYEE)
    employee = await login(client, "employee@example.com")
    assert (await client.get("/warehouse/products", headers=employee)).status_code == 403

    async def post(url: str, **data):
        return await client.post(f"/warehouse/{url}", json=data, headers=admin_headers)

    main = (await post("warehouses", name="Asosiy")).json()["id"]
    second = (await post("warehouses", name="Filial")).json()["id"]
    product = (await post("products", name="=Qog'oz", unit="pachka", min_quantity=5)).json()
    assert product["sku"] == "M-00001" and product["is_low"]
    pid = product["id"]
    taken = await post("products", name="Boshqa", sku="M-00001")
    assert taken.status_code == 409

    async def move(kind: str, quantity, warehouse_id: int = main, **extra):
        return await post(
            "movements",
            kind=kind,
            product_id=pid,
            warehouse_id=warehouse_id,
            quantity=quantity,
            **extra,
        )

    assert (await move("in", 10.5, price=50000)).json()["quantity"] == "10.500"
    too_many = await move("out", 11)
    assert too_many.json()["detail"]["code"] == "warehouse.not_enough"
    assert "10.5 pachka" in too_many.json()["detail"]["message"]
    assert (await move("in", 0)).status_code == 400
    assert (await move("transfer", 4)).status_code == 400
    moved = (await move("transfer", 4, to_warehouse_id=second)).json()
    assert moved["quantity"] == "10.500"
    assert [b["quantity"] for b in moved["balances"]] == ["6.500", "4.000"]

    # Parallel chiqimlar qoldiqni manfiy qilmaydi
    results = await asyncio.gather(*(move("out", 3) for _ in range(4)))
    assert sorted(r.status_code for r in results) == [201, 201, 400, 400]
    # Chegaradan aynan bir marta o'tdi: 4.5 < 5
    assert await _notifications(session, keeper) == ["stock_low"]
    adjusted = await move("adjust", 2, second)
    assert adjusted.json()["quantity"] == "2.500"
    assert (await move("adjust", 2, second)).status_code == 400
    assert await _notifications(session, keeper) == ["stock_low"]

    page = (await client.get("/warehouse/movements", headers=admin_headers)).json()
    assert page["total"] == 5
    assert (page["items"][0]["quantity"], page["items"][0]["balance_after"]) == ("-2.000", "2.000")
    low = await client.get("/warehouse/products?low=true", headers=admin_headers)
    assert low.json()["total"] == 1
    summary = (await client.get("/warehouse/summary", headers=admin_headers)).json()
    assert (summary["low"], summary["value"]) == (1, "125000.00")

    # Ichida mahsulot bor ombor yopilmaydi
    closing = await client.put(
        f"/warehouse/warehouses/{second}",
        json={"name": "Filial", "is_active": False},
        headers=admin_headers,
    )
    assert closing.json()["detail"]["code"] == "warehouse.has_stock"

    for url in (f"products/{pid}", f"warehouses/{second}"):
        response = await client.delete(f"/warehouse/{url}", headers=admin_headers)
        assert response.status_code == 400
    export = await client.get("/warehouse/export", headers=admin_headers)
    book = load_workbook(io.BytesIO(export.content))
    assert book.worksheets[0]["B2"].value == "=Qog'oz"
    assert book.worksheets[0]["B2"].data_type == "s"
    assert book.worksheets[1].max_row == 6
    labels = await post("labels", ids=[pid])
    assert "<svg" in labels.json()[0]["svg"]
