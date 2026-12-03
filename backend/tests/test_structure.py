"""Tashkilot, bo'limlar, lavozimlar, filiallar, foydalanuvchilar va bildirishnomalar."""

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Role
from app.modules.employees.models import Employee
from tests.conftest import create_user, login


async def test_organization_upsert(client: AsyncClient, admin_headers):
    empty = await client.get("/organization", headers=admin_headers)
    assert empty.status_code == 200 and empty.json()["id"] is None

    saved = await client.put(
        "/organization",
        json={"name_uz": "Test MChJ", "inn": "123456789", "email": ""},
        headers=admin_headers,
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["name_uz"] == "Test MChJ"

    bad_inn = await client.put(
        "/organization", json={"name_uz": "X", "inn": "12"}, headers=admin_headers
    )
    assert bad_inn.status_code == 422

    meta = (await client.get("/meta")).json()
    assert meta["organization_name"] == "Test MChJ"
    assert meta["demo_accounts"] == []


async def test_department_tree_rules(client: AsyncClient, admin_headers, session: AsyncSession):
    root = (
        await client.post("/departments", json={"name_uz": "Root"}, headers=admin_headers)
    ).json()
    child = (
        await client.post(
            "/departments",
            json={"name_uz": "Child", "parent_id": root["id"]},
            headers=admin_headers,
        )
    ).json()

    cycle = await client.patch(
        f"/departments/{root['id']}", json={"parent_id": child["id"]}, headers=admin_headers
    )
    assert cycle.status_code == 400
    assert cycle.json()["detail"]["code"] == "department.cycle"

    has_children = await client.delete(f"/departments/{root['id']}", headers=admin_headers)
    assert has_children.status_code == 409

    session.add(Employee(last_name="A", first_name="B", department_id=child["id"]))
    await session.commit()
    listed = (await client.get("/departments", headers=admin_headers)).json()
    assert {d["name_uz"]: d["employees_count"] for d in listed} == {"Root": 0, "Child": 1}
    assert (
        await client.delete(f"/departments/{child['id']}", headers=admin_headers)
    ).status_code == 409


async def test_code_unique_and_positions(client: AsyncClient, admin_headers):
    first = await client.post(
        "/positions", json={"title_uz": "Dasturchi", "code": "DEV"}, headers=admin_headers
    )
    assert first.status_code == 201
    dup = await client.post(
        "/positions", json={"title_uz": "Boshqa", "code": "DEV"}, headers=admin_headers
    )
    assert dup.status_code == 409
    branch = await client.post(
        "/branches", json={"name_uz": "Bosh ofis", "is_main": True}, headers=admin_headers
    )
    assert branch.status_code == 201 and branch.json()["employees_count"] == 0


async def test_employee_role_cannot_manage_structure(client: AsyncClient, session: AsyncSession):
    user = await create_user(session, Role.EMPLOYEE)
    headers = await login(client, user.email or "")
    assert (await client.get("/departments", headers=headers)).status_code == 200
    assert (
        await client.post("/departments", json={"name_uz": "X"}, headers=headers)
    ).status_code == 403
    assert (await client.get("/users", headers=headers)).status_code == 403


async def test_user_management_rules(client: AsyncClient, session: AsyncSession):
    admin = await create_user(session, Role.ADMIN)
    headers = await login(client, admin.email or "")
    employee = Employee(last_name="Karimov", first_name="Aziz")
    session.add(employee)
    await session.commit()

    created = await client.post(
        "/users",
        json={"phone": "00 111 22 33", "password": "password-1", "employee_id": employee.id},
        headers=headers,
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["phone"] == "+998001112233"
    assert body["full_name"] == "Karimov Aziz"
    assert body["employee_id"] == employee.id

    no_login = await client.post(
        "/users", json={"full_name": "X", "password": "password-1"}, headers=headers
    )
    assert no_login.json()["detail"]["code"] == "user.login_required"

    super_attempt = await client.post(
        "/users",
        json={
            "email": "s@example.com",
            "full_name": "S",
            "password": "password-1",
            "role": "super_admin",
        },
        headers=headers,
    )
    assert super_attempt.status_code == 403

    self_demote = await client.patch(
        f"/users/{admin.id}", json={"role": "employee"}, headers=headers
    )
    assert self_demote.status_code == 400

    # Yangi hisobga xush kelibsiz bildirishnomasi
    new_headers = {
        "Authorization": (
            await client.post(
                "/auth/login", json={"login": "+998001112233", "password": "password-1"}
            )
        ).json()["access_token"]
    }
    new_headers["Authorization"] = "Bearer " + new_headers["Authorization"]
    unread = await client.get("/notifications/unread-count", headers=new_headers)
    assert unread.json() == {"count": 1}
    assert (await client.post("/notifications/read-all", headers=new_headers)).status_code == 204
    assert (await client.get("/notifications/unread-count", headers=new_headers)).json() == {
        "count": 0
    }


async def test_telegram_link_disabled_without_token(client: AsyncClient, admin_headers):
    response = await client.post("/telegram/link", headers=admin_headers)
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "telegram.disabled"


async def test_dashboard(client: AsyncClient, admin_headers, session: AsyncSession):
    session.add(Employee(last_name="A", first_name="B"))
    await session.commit()
    stats = (await client.get("/dashboard/stats", headers=admin_headers)).json()
    assert stats["employees_total"] == 1
    assert stats["by_department"][0]["count"] == 1
