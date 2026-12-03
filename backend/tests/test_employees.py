"""Xodimlar: CRUD, ko'rish huquqlari (to'liq / ma'lumotnoma), filtrlar."""

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Role
from app.modules.employees.models import Employee
from app.modules.organization.models import Department
from tests.conftest import create_user, login


async def _department(
    session: AsyncSession, name: str, parent: Department | None = None
) -> Department:
    dep = Department(name_uz=name, parent_id=parent.id if parent else None)
    session.add(dep)
    await session.commit()
    return dep


async def test_create_assigns_number_and_validates(client: AsyncClient, admin_headers):
    response = await client.post(
        "/employees",
        json={"last_name": "Karimov", "first_name": "Aziz", "pinfl": "", "salary": "5000000"},
        headers=admin_headers,
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["employee_number"] == "00001"
    assert body["full_name"] == "Karimov Aziz"
    assert body["employment_status"] == "active"
    assert body["is_full"] is True

    bad = await client.post(
        "/employees",
        json={"last_name": "X", "first_name": "Y", "pinfl": "123"},
        headers=admin_headers,
    )
    assert bad.status_code == 422
    assert bad.json()["detail"]["errors"][0]["field"] == "pinfl"


async def test_duplicate_pinfl_conflict(client: AsyncClient, admin_headers):
    data = {"last_name": "A", "first_name": "B", "pinfl": "31234567890123"}
    assert (await client.post("/employees", json=data, headers=admin_headers)).status_code == 201
    response = await client.post("/employees", json=data, headers=admin_headers)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "employee.pinfl_taken"


async def test_update_and_soft_delete(client: AsyncClient, admin_headers, session: AsyncSession):
    dep = await _department(session, "IT")
    created = (
        await client.post(
            "/employees", json={"last_name": "A", "first_name": "B"}, headers=admin_headers
        )
    ).json()
    response = await client.patch(
        f"/employees/{created['id']}",
        json={"department_id": dep.id, "employment_status": "dismissed"},
        headers=admin_headers,
    )
    assert response.status_code == 200
    assert response.json()["department"]["name_uz"] == "IT"
    assert response.json()["dismissal_date"] is not None  # avtomatik qo'yiladi

    cleared = await client.patch(
        f"/employees/{created['id']}", json={"first_name": ""}, headers=admin_headers
    )
    assert cleared.status_code == 400
    assert cleared.json()["detail"]["code"] == "common.field_required"

    assert (
        await client.delete(f"/employees/{created['id']}", headers=admin_headers)
    ).status_code == 204
    assert (
        await client.get(f"/employees/{created['id']}", headers=admin_headers)
    ).status_code == 404


async def test_employee_sees_directory_only(client: AsyncClient, session: AsyncSession):
    own = Employee(last_name="Own", first_name="Me", pinfl="30000000000001", salary=100)
    other = Employee(last_name="Other", first_name="Person", pinfl="30000000000002", salary=200)
    session.add_all([own, other])
    await session.flush()
    user = await create_user(session, Role.EMPLOYEE, employee=own)
    headers = await login(client, user.email or "")

    items = {
        e["last_name"]: e for e in (await client.get("/employees", headers=headers)).json()["items"]
    }
    assert items["Own"]["is_full"] is True and items["Own"]["pinfl"] == "30000000000001"
    assert items["Other"]["is_full"] is False
    assert items["Other"]["pinfl"] is None and items["Other"]["salary"] is None

    forbidden = await client.post(
        "/employees", json={"last_name": "A", "first_name": "B"}, headers=headers
    )
    assert forbidden.status_code == 403


async def test_manager_sees_own_department_in_full(client: AsyncClient, session: AsyncSession):
    sales, it = Department(name_uz="Savdo"), Department(name_uz="IT")
    session.add_all([sales, it])
    await session.flush()
    boss = Employee(last_name="Boss", first_name="A", department_id=sales.id)
    seller = Employee(last_name="Seller", first_name="B", department_id=sales.id, salary=1)
    coder = Employee(last_name="Coder", first_name="C", department_id=it.id, salary=1)
    session.add_all([boss, seller, coder])
    await session.flush()
    user = await create_user(session, Role.MANAGER, employee=boss)
    headers = await login(client, user.email or "")

    seller_resp = (await client.get(f"/employees/{seller.id}", headers=headers)).json()
    coder_resp = (await client.get(f"/employees/{coder.id}", headers=headers)).json()
    assert seller_resp["is_full"] is True
    assert coder_resp["is_full"] is False


async def test_filters_include_subdepartments(
    client: AsyncClient, admin_headers, session: AsyncSession
):
    it = await _department(session, "IT")
    dev = await _department(session, "Dev", parent=it)
    session.add_all(
        [
            Employee(last_name="Top", first_name="A", department_id=it.id),
            Employee(last_name="Sub", first_name="B", department_id=dev.id),
            Employee(
                last_name="Gone",
                first_name="C",
                department_id=dev.id,
                employment_status="dismissed",
            ),
        ]
    )
    await session.commit()

    nested = (await client.get(f"/employees?department_id={it.id}", headers=admin_headers)).json()
    assert {e["last_name"] for e in nested["items"]} == {"Top", "Sub"}

    flat = await client.get(
        f"/employees?department_id={it.id}&include_subdepartments=false", headers=admin_headers
    )
    assert flat.json()["total"] == 1

    with_dismissed = await client.get(
        f"/employees?department_id={dev.id}&include_dismissed=true", headers=admin_headers
    )
    assert with_dismissed.json()["total"] == 2

    search = await client.get("/employees?q=sub", headers=admin_headers)
    assert [e["last_name"] for e in search.json()["items"]] == ["Sub"]
