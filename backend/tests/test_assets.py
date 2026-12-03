"""Aktivlar: hisob, xodimga berish va o'tkazish, holatlar, tarix, kim nimani ko'radi, QR."""

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Role
from app.modules.employees.enums import EmploymentStatus
from app.modules.employees.models import Employee
from app.modules.notifications.models import Notification
from tests.conftest import create_user, login


async def _people(session: AsyncSession) -> dict[str, Employee]:
    alice = Employee(last_name="Aliyeva", first_name="Alisa")
    bob = Employee(last_name="Bobov", first_name="Bobur")
    gone = Employee(
        last_name="Ketgan", first_name="Kamol", employment_status=EmploymentStatus.DISMISSED
    )
    session.add_all([alice, bob, gone])
    await session.commit()
    await create_user(session, Role.EMPLOYEE, "alice@example.com", alice)
    await create_user(session, Role.EMPLOYEE, "bob@example.com", bob)
    return {"alice": alice, "bob": bob, "gone": gone}


async def test_lifecycle_with_history(
    client: AsyncClient, session: AsyncSession, admin_headers: dict[str, str]
):
    people = await _people(session)
    created = await client.post(
        "/assets",
        json={
            "name": "Noutbuk Lenovo T14",
            "category": "laptop",
            "serial_number": "PF-123",
            "purchase_price": "9500000",
            "warranty_until": "2030-01-01",
        },
        headers=admin_headers,
    )
    assert created.status_code == 201, created.text
    asset = created.json()
    assert asset["inventory_number"] == f"INV-{asset['id']:05d}"
    assert asset["status"] == "in_stock" and asset["can_manage"] is True
    asset_id = asset["id"]

    given = await client.post(
        f"/assets/{asset_id}/assign",
        json={"employee_id": people["alice"].id, "note": "Yangi ish joyi"},
        headers=admin_headers,
    )
    assert given.status_code == 200, given.text
    assert given.json()["status"] == "in_use"
    assert given.json()["holder"]["full_name"] == "Aliyeva Alisa"
    alice_user = people["alice"].user_id
    titles = await session.scalars(
        select(Notification.type).where(Notification.user_id == alice_user)
    )
    assert list(titles) == ["asset_assigned"]

    # Boshqa xodimga o'tkazish: avval qaytarildi, keyin berildi
    moved = await client.post(
        f"/assets/{asset_id}/assign", json={"employee_id": people["bob"].id}, headers=admin_headers
    )
    assert moved.json()["holder"]["full_name"] == "Bobov Bobur"
    same = await client.post(
        f"/assets/{asset_id}/assign", json={"employee_id": people["bob"].id}, headers=admin_headers
    )
    assert same.json()["detail"]["code"] == "asset.already_assigned"
    dismissed = await client.post(
        f"/assets/{asset_id}/assign", json={"employee_id": people["gone"].id}, headers=admin_headers
    )
    assert dismissed.json()["detail"]["code"] == "asset.employee_dismissed"

    repair = await client.post(
        f"/assets/{asset_id}/status",
        json={"status": "repair", "note": "Ekran singan"},
        headers=admin_headers,
    )
    body = repair.json()
    assert body["status"] == "repair" and body["holder"] is None
    # Ta'mirdagi aktivni berib bo'lmaydi, «in_use» ni to'g'ridan-to'g'ri qo'yib bo'lmaydi
    blocked = await client.post(
        f"/assets/{asset_id}/assign",
        json={"employee_id": people["alice"].id},
        headers=admin_headers,
    )
    assert blocked.json()["detail"]["code"] == "asset.not_available"
    direct = await client.post(
        f"/assets/{asset_id}/status", json={"status": "in_use"}, headers=admin_headers
    )
    assert direct.json()["detail"]["code"] == "asset.use_assign"

    restored = await client.post(
        f"/assets/{asset_id}/status", json={"status": "in_stock"}, headers=admin_headers
    )
    assert restored.json()["status"] == "in_stock"
    written = await client.post(
        f"/assets/{asset_id}/status", json={"status": "written_off"}, headers=admin_headers
    )
    assert written.json()["status"] == "written_off"
    final = await client.post(
        f"/assets/{asset_id}/status", json={"status": "in_stock"}, headers=admin_headers
    )
    assert final.json()["detail"]["code"] == "asset.invalid_transition"

    history = [e["kind"] for e in written.json()["events"]][::-1]
    assert history == [
        "created",
        "assigned",
        "returned",
        "assigned",
        "returned",
        "repair",
        "restored",
        "written_off",
    ]
    # Tarixi bor aktivni o'chirib bo'lmaydi
    deleted = await client.delete(f"/assets/{asset_id}", headers=admin_headers)
    assert deleted.json()["detail"]["code"] == "asset.has_history"


async def test_employee_sees_own_assets_without_price(
    client: AsyncClient, session: AsyncSession, admin_headers: dict[str, str]
):
    people = await _people(session)
    created = await client.post(
        "/assets",
        json={
            "name": "Monitor",
            "category": "monitor",
            "inventory_number": "MON-1",
            "purchase_price": "2000000",
            "notes": "Ichki izoh",
            "holder_id": people["alice"].id,
        },
        headers=admin_headers,
    )
    assert created.json()["holder"]["id"] == people["alice"].id
    asset_id = created.json()["id"]
    taken = await client.post(
        "/assets",
        json={"name": "X", "category": "other", "inventory_number": "mon-1"},
        headers=admin_headers,
    )
    assert taken.status_code == 409

    alice = await login(client, "alice@example.com")
    mine = (await client.get("/assets/my", headers=alice)).json()
    assert [(a["inventory_number"], a["purchase_price"], a["notes"]) for a in mine] == [
        ("MON-1", None, None)
    ]
    card = (await client.get(f"/assets/{asset_id}", headers=alice)).json()
    assert card["purchase_price"] is None and card["can_manage"] is False
    assert [e["kind"] for e in card["events"]] == ["assigned", "created"]  # egasi tarixni ko'radi

    # Boshqa xodim QR orqali kartani ko'radi, lekin tarixini emas; ro'yxat va amallar yopiq
    bob = await login(client, "bob@example.com")
    seen = (await client.get(f"/assets/{asset_id}", headers=bob)).json()
    assert seen["name"] == "Monitor" and seen["events"] == []
    assert (await client.get("/assets", headers=bob)).status_code == 403
    assign = await client.post(
        f"/assets/{asset_id}/assign", json={"employee_id": people["bob"].id}, headers=bob
    )
    assert assign.status_code == 403
    assert (await client.get("/assets/my", headers=bob)).json() == []


async def test_list_filters_summary_and_labels(
    client: AsyncClient, session: AsyncSession, admin_headers: dict[str, str]
):
    people = await _people(session)
    for name, category, price in (("Stol", "furniture", "500000"), ("Printer HP", "printer", None)):
        await client.post(
            "/assets",
            json={"name": name, "category": category, "purchase_price": price},
            headers=admin_headers,
        )
    await client.post(
        "/assets",
        json={"name": "iPhone", "category": "phone", "holder_id": people["bob"].id},
        headers=admin_headers,
    )
    found = (await client.get("/assets?q=bobov", headers=admin_headers)).json()
    assert [a["name"] for a in found["items"]] == ["iPhone"]
    printers = (await client.get("/assets?category=printer", headers=admin_headers)).json()
    assert printers["total"] == 1
    holder = await client.get(f"/assets?holder_id={people['bob'].id}", headers=admin_headers)
    assert holder.json()["total"] == 1

    summary = (await client.get("/assets/summary", headers=admin_headers)).json()
    assert summary["total"] == 3
    assert summary["by_status"] == {"in_stock": 2, "in_use": 1}
    assert summary["value"] == {"UZS": "500000.00"}

    ids = [a["id"] for a in (await client.get("/assets", headers=admin_headers)).json()["items"]]
    labels = (await client.post("/assets/labels", json={"ids": ids}, headers=admin_headers)).json()
    assert len(labels) == 3
    assert labels[0]["svg"].startswith("<svg") and labels[0]["inventory_number"].startswith("INV-")

    # Hech kimga berilmagan (xato kiritilgan) aktivni o'chirish mumkin
    stol = next(a for a in found["items"] + printers["items"] if a["name"] == "Printer HP")
    assert (await client.delete(f"/assets/{stol['id']}", headers=admin_headers)).status_code == 204


async def test_auto_number_skips_manually_taken(client: AsyncClient, admin_headers: dict[str, str]):
    """Qo'lda «INV-00002» kiritilgan bo'lsa, 2-aktivning avtomatik raqami to'qnashmaydi."""
    manual = await client.post(
        "/assets",
        json={"name": "A", "category": "other", "inventory_number": "INV-00002"},
        headers=admin_headers,
    )
    assert manual.status_code == 201, manual.text
    auto = await client.post(
        "/assets", json={"name": "B", "category": "other"}, headers=admin_headers
    )
    assert auto.status_code == 201, auto.text
    assert auto.json()["inventory_number"] == "INV-00002-2"
