"""Vazifalar: kim ko'radi va o'zgartiradi, doskada ko'chirish, izohlar, bildirishnomalar."""

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Role
from app.modules.employees.models import Employee
from app.modules.notifications.models import Notification
from app.modules.organization.models import Department
from app.modules.users.models import User
from tests.conftest import create_user, login


async def _team(session: AsyncSession) -> dict[str, User]:
    """Savdo bo'limi (rahbar + sotuvchi), IT bo'limi (dasturchi) va direktor."""
    sales = Department(name_uz="Savdo")
    it = Department(name_uz="IT")
    session.add_all([sales, it])
    await session.flush()
    boss = Employee(last_name="Boss", first_name="A", department_id=sales.id)
    seller = Employee(last_name="Seller", first_name="B", department_id=sales.id)
    coder = Employee(last_name="Coder", first_name="C", department_id=it.id)
    session.add_all([boss, seller, coder])
    await session.commit()
    return {
        "boss": await create_user(session, Role.MANAGER, "boss@example.com", boss),
        "seller": await create_user(session, Role.EMPLOYEE, "seller@example.com", seller),
        "coder": await create_user(session, Role.EMPLOYEE, "coder@example.com", coder),
        "director": await create_user(session, Role.DIRECTOR, "director@example.com"),
    }


async def _notifications(session: AsyncSession, user: User) -> list[str]:
    rows = await session.scalars(
        select(Notification.type).where(Notification.user_id == user.id).order_by(Notification.id)
    )
    return list(rows)


async def test_create_notifies_assignee_and_takes_department(
    client: AsyncClient, session: AsyncSession
):
    team = await _team(session)
    coder = await login(client, "coder@example.com")
    response = await client.post(
        "/tasks",
        json={"title": "  Hisobot  ", "assignee_id": team["seller"].id, "due_date": "2026-12-31"},
        headers=coder,
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["title"] == "Hisobot"
    assert body["status"] == "todo"
    assert body["creator"]["id"] == team["coder"].id
    assert body["department"]["name_uz"] == "Savdo"  # ijrochining bo'limi
    assert body["can_edit"] is True and body["comments"] == []
    assert await _notifications(session, team["seller"]) == ["task_assigned"]
    assert await _notifications(session, team["coder"]) == []  # o'ziga xabar bormaydi

    bad = await client.post("/tasks", json={"title": "X", "assignee_id": 9999}, headers=coder)
    assert bad.status_code == 400
    assert bad.json()["detail"]["code"] == "task.invalid_assignee"


async def test_visibility(client: AsyncClient, session: AsyncSession):
    team = await _team(session)
    coder = await login(client, "coder@example.com")
    own = (await client.post("/tasks", json={"title": "Shaxsiy"}, headers=coder)).json()
    sales_task = (
        await client.post(
            "/tasks", json={"title": "Savdo", "assignee_id": team["seller"].id}, headers=coder
        )
    ).json()

    seller = await login(client, "seller@example.com")
    titles = [t["title"] for t in (await client.get("/tasks", headers=seller)).json()]
    assert titles == ["Savdo"]
    assert (await client.get(f"/tasks/{own['id']}", headers=seller)).status_code == 404

    # Bo'lim rahbari o'z bo'limidagi vazifani ko'radi va tahrirlay oladi, boshqasini yo'q
    boss = await login(client, "boss@example.com")
    listed = (await client.get("/tasks", headers=boss)).json()
    assert [t["title"] for t in listed] == ["Savdo"]
    assert listed[0]["can_edit"] is True
    assert (await client.get(f"/tasks/{own['id']}", headers=boss)).status_code == 404

    director = await login(client, "director@example.com")
    assert len((await client.get("/tasks", headers=director)).json()) == 2

    # Filtrlar
    created = (await client.get("/tasks?scope=created", headers=coder)).json()
    assert len(created) == 2
    assigned = (await client.get("/tasks?scope=assigned", headers=coder)).json()
    assert assigned == []
    found = (await client.get("/tasks?q=savd", headers=director)).json()
    assert [t["id"] for t in found] == [sales_task["id"]]


async def test_assignee_moves_but_cannot_edit(client: AsyncClient, session: AsyncSession):
    team = await _team(session)
    coder = await login(client, "coder@example.com")
    task = (
        await client.post(
            "/tasks", json={"title": "Sotish", "assignee_id": team["seller"].id}, headers=coder
        )
    ).json()
    url = f"/tasks/{task['id']}"

    seller = await login(client, "seller@example.com")
    detail = (await client.get(url, headers=seller)).json()
    assert detail["can_edit"] is False and detail["can_move"] is True
    assert (await client.patch(url, json={"title": "Boshqa"}, headers=seller)).status_code == 403
    assert (await client.delete(url, headers=seller)).status_code == 403

    moved = await client.post(
        f"{url}/move", json={"status": "review", "sort_order": 5}, headers=seller
    )
    assert moved.status_code == 200, moved.text
    assert moved.json()["status"] == "review"
    assert await _notifications(session, team["coder"]) == ["task_review"]

    done = (
        await client.post(f"{url}/move", json={"status": "done", "sort_order": 1}, headers=seller)
    ).json()
    assert done["completed_at"] is not None
    reopened = (await client.patch(url, json={"status": "in_progress"}, headers=coder)).json()
    assert reopened["completed_at"] is None

    # Ijrochini almashtirish — yangi ijrochiga xabar, eskisi ko'rishdan qoladi
    changed = await client.patch(url, json={"assignee_id": team["boss"].id}, headers=coder)
    assert changed.json()["assignee"]["id"] == team["boss"].id
    assert await _notifications(session, team["boss"]) == ["task_assigned"]
    assert (await client.get(url, headers=seller)).status_code == 404

    cleared = await client.patch(url, json={"due_date": None, "title": ""}, headers=coder)
    assert cleared.status_code == 400
    assert (await client.delete(url, headers=coder)).status_code == 204
    assert (await client.get(url, headers=coder)).status_code == 404


async def test_comments(client: AsyncClient, session: AsyncSession):
    team = await _team(session)
    coder = await login(client, "coder@example.com")
    task = (
        await client.post(
            "/tasks", json={"title": "Izohli", "assignee_id": team["seller"].id}, headers=coder
        )
    ).json()
    url = f"/tasks/{task['id']}/comments"

    seller = await login(client, "seller@example.com")
    response = await client.post(url, json={"body": "Boshladim"}, headers=seller)
    assert response.status_code == 201, response.text
    comment = response.json()
    assert comment["author"]["id"] == team["seller"].id
    assert await _notifications(session, team["coder"]) == ["task_comment"]

    detail = (await client.get(f"/tasks/{task['id']}", headers=coder)).json()
    assert detail["comments_count"] == 1
    assert [c["body"] for c in detail["comments"]] == ["Boshladim"]
    listed = (await client.get("/tasks", headers=coder)).json()
    assert listed[0]["comments_count"] == 1

    # Boshqa birovning izohini o'chirib bo'lmaydi, o'zinikini — mumkin
    assert (await client.delete(f"{url}/{comment['id']}", headers=coder)).status_code == 403
    assert (await client.delete(f"{url}/{comment['id']}", headers=seller)).status_code == 204

    # Vazifani ko'ra olmaydigan foydalanuvchi izoh yoza olmaydi
    boss = await login(client, "boss@example.com")
    other = (await client.post("/tasks", json={"title": "IT"}, headers=coder)).json()
    denied = await client.post(f"/tasks/{other['id']}/comments", json={"body": "?"}, headers=boss)
    assert denied.status_code == 404
