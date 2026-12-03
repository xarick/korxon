"""E'lonlar: auditoriya, o'qilganlik, bildirishnomalar, muddat."""

from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Role
from app.modules.employees.models import Employee
from app.modules.notifications.models import Notification
from app.modules.organization.models import Department
from tests.conftest import create_user, login


async def test_audience_and_reads(client: AsyncClient, session: AsyncSession, admin_headers):
    root = Department(name_uz="Savdo")
    session.add(root)
    await session.flush()
    sub = Department(name_uz="Savdo-1", parent_id=root.id)
    other = Department(name_uz="IT")
    session.add_all([sub, other])
    await session.flush()
    seller_emp = Employee(last_name="S", first_name="A", department_id=sub.id)
    coder_emp = Employee(last_name="C", first_name="B", department_id=other.id)
    session.add_all([seller_emp, coder_emp])
    await session.commit()
    seller = await create_user(session, Role.EMPLOYEE, "seller@example.com", seller_emp)
    await create_user(session, Role.EMPLOYEE, "coder@example.com", coder_emp)

    created = await client.post(
        "/announcements",
        json={
            "title": "Savdo yig'ilishi",
            "body": "Ertaga 9:00",
            "is_important": True,
            "audience": {"all": False, "departments": [root.id]},
        },
        headers=admin_headers,
    )
    assert created.status_code == 201, created.text
    ann = created.json()
    assert ann["audience"]["departments"] == [root.id]
    general = await client.post(
        "/announcements",
        json={"title": "Hammaga", "body": "Salom", "is_pinned": True},
        headers=admin_headers,
    )
    assert general.status_code == 201

    # Ichki bo'lim xodimi ko'radi, boshqa bo'lim ko'rmaydi
    s = await login(client, "seller@example.com")
    c = await login(client, "coder@example.com")
    feed = (await client.get("/announcements", headers=s)).json()
    assert [a["title"] for a in feed["items"]] == [
        "Hammaga",
        "Savdo yig'ilishi",
    ]  # mahkamlangan birinchi
    assert "audience" not in feed["items"][0] or feed["items"][0]["audience"] is None
    assert [
        a["title"] for a in (await client.get("/announcements", headers=c)).json()["items"]
    ] == ["Hammaga"]
    assert (await client.get(f"/announcements/{ann['id']}", headers=c)).status_code == 404

    notes = await session.scalars(
        select(Notification.type).where(Notification.user_id == seller.id)
    )
    assert sorted(notes) == ["announcement_important", "announcement_new"]

    assert (await client.get("/announcements/unread-count", headers=s)).json()["count"] == 2
    assert (await client.post(f"/announcements/{ann['id']}/read", headers=s)).status_code == 204
    assert (await client.get("/announcements/unread-count", headers=s)).json()["count"] == 1
    stats = (await client.get(f"/announcements/{ann['id']}/stats", headers=admin_headers)).json()
    assert stats["audience_count"] == 1 and stats["read_count"] == 1 and stats["not_read"] == []
    await client.post("/announcements/read-all", headers=c)
    assert (await client.get("/announcements/unread-count", headers=c)).json()["count"] == 0

    # Oddiy xodim e'lon yarata olmaydi; muddati o'tgan e'lon lentadan yo'qoladi
    assert (
        await client.post("/announcements", json={"title": "x", "body": "y"}, headers=s)
    ).status_code == 403
    past = (datetime.now(UTC) - timedelta(hours=1)).isoformat()
    await client.patch(
        f"/announcements/{general.json()['id']}", json={"expires_at": past}, headers=admin_headers
    )
    assert [
        a["title"] for a in (await client.get("/announcements", headers=c)).json()["items"]
    ] == []
    managed = (await client.get("/announcements?manage=true", headers=admin_headers)).json()
    assert managed["total"] == 2

    empty = await client.post(
        "/announcements",
        json={"title": "x", "body": "y", "audience": {"all": False}},
        headers=admin_headers,
    )
    assert empty.json()["detail"]["code"] == "audience.empty"
