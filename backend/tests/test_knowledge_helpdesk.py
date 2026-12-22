"""Bilimlar bazasi (qidiruv, versiyalar) va helpdesk (navbat, holatlar, baho)."""

from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.employees.models import Employee
from app.modules.helpdesk.models import HelpdeskTicket, TicketStatus
from app.modules.reminders.service import run_daily
from tests.conftest import login
from tests.test_requests import _notifications, _team


async def test_articles(client: AsyncClient, session: AsyncSession):
    team = await _team(session)
    hr = await login(client, "hr@example.com")
    seller = await login(client, "seller@example.com")
    category = (
        await client.post("/knowledge/categories", json={"name_uz": "IT"}, headers=hr)
    ).json()

    async def add(title: str, body: str, **extra) -> dict:
        response = await client.post(
            "/knowledge/articles", json={"title": title, "body": body, **extra}, headers=hr
        )
        assert response.status_code == 201, response.text
        return response.json()

    vpn = await add(
        "VPN", "Tarmoqqa **ulanish** [havola](https://x.uz)", category_id=category["id"]
    )
    await add("Parol", "VPN paroli 100% maxfiy", is_pinned=True)
    await add("Qoralama", "VPN", is_published=False)
    await add("Sirli", "VPN", audience={"all": False, "users": [team["boss"].id]})

    async def titles(q: str = "", headers=seller) -> list[str]:
        page = await client.get("/knowledge/articles", params={"q": q}, headers=headers)
        return [a["title"] for a in page.json()["items"]]

    assert await titles() == ["Parol", "VPN"]  # mahkamlangani birinchi
    assert await titles("vpn") == ["VPN", "Parol"]  # sarlavhasida bori birinchi
    assert await titles("100%") == ["Parol"]
    assert await titles("0%m") == []  # % — oddiy belgi
    assert len(await titles("vpn", hr)) == 4
    page = await client.get("/knowledge/articles?q=ulanish", headers=seller)
    assert page.json()["items"][0]["snippet"] == "Tarmoqqa ulanish havola"
    [row] = (await client.get("/knowledge/categories", headers=seller)).json()
    assert row["articles_count"] == 1

    # Versiyalar
    url = f"/knowledge/articles/{vpn['id']}"
    data = {"title": "VPN", "body": "Yangi matn", "base_version": 1, "comment": "Yangilandi"}
    assert (await client.put(url, json=data, headers=seller)).status_code == 403
    assert (await client.put(url, json=data, headers=hr)).json()["version"] == 2
    stale = await client.put(url, json={**data, "body": "Boshqa"}, headers=hr)
    assert stale.status_code == 409
    same = {**data, "base_version": 2, "is_pinned": True}
    assert (await client.put(url, json=same, headers=hr)).json()["version"] == 2
    response = await client.post(f"{url}/versions/1/restore", headers=hr)
    assert (response.json()["version"], "ulanish" in response.json()["body"]) == (3, True)
    versions = (await client.get(f"{url}/versions", headers=hr)).json()
    assert [v["version"] for v in versions] == [3, 2, 1]
    assert versions[1]["comment"] == "Yangilandi"
    assert (await client.get(f"{url}/versions", headers=seller)).status_code == 403

    await client.delete(f"/knowledge/categories/{category['id']}", headers=hr)
    assert (await client.get(url, headers=seller)).json()["category"] is None
    assert (await client.delete(url, headers=hr)).status_code == 204
    assert (await client.get(url, headers=seller)).status_code == 404


async def test_helpdesk(client: AsyncClient, session: AsyncSession):
    team = await _team(session)
    hr = await login(client, "hr@example.com")
    seller = await login(client, "seller@example.com")
    coder = await login(client, "coder@example.com")  # IT bo'limi — ijrochi
    boss = await login(client, "boss@example.com")
    it = await session.scalar(select(Employee.department_id).where(Employee.last_name == "Coder"))
    sales = await session.scalar(select(Employee.department_id).where(Employee.last_name == "Boss"))
    for name, department in (("IT", it), ("Savdo", sales)):
        response = await client.post(
            "/helpdesk/categories",
            json={"name_uz": name, "department_id": department, "sla_hours": 4},
            headers=hr,
        )
        assert response.status_code == 204, response.text
    ids = {
        c["name_uz"]: c["id"]
        for c in (await client.get("/helpdesk/categories", headers=seller)).json()
    }

    data = {"category_id": ids["IT"], "title": "Printer", "priority": "urgent"}
    ticket = (await client.post("/helpdesk/tickets", json=data, headers=seller)).json()
    url = f"/helpdesk/tickets/{ticket['id']}"
    assert not ticket["is_agent"] and ticket["due_at"]
    assert await _notifications(session, team["coder"]) == ["ticket_urgent"]
    assert (await client.get("/dashboard/counters", headers=coder)).json()["helpdesk"] == 1
    # Boshqa bo'lim ko'rmaydi, murojaatchi o'zi biriktira olmaydi
    assert (await client.get(url, headers=boss)).status_code == 404
    assert (await client.patch(url, json={"assignee_id": 1}, headers=seller)).status_code == 403
    seller_queue = await client.get("/helpdesk/tickets?scope=queue", headers=seller)
    assert seller_queue.json()["total"] == 0  # savdo navbati bo'sh

    bad = await client.patch(url, json={"assignee_id": team["boss"].id}, headers=coder)
    assert bad.json()["detail"]["code"] == "helpdesk.not_agent"
    assert (
        await client.patch(url, json={"assignee_id": team["coder"].id}, headers=coder)
    ).status_code == 204
    await client.post(
        f"{url}/comments", json={"body": "Ichki gap", "internal": True}, headers=coder
    )
    await client.post(
        f"{url}/status", json={"status": "waiting", "comment": "Qaysi xona?"}, headers=coder
    )
    detail = (await client.get(url, headers=seller)).json()
    assert "Ichki gap" not in [e["body"] for e in detail["events"]]
    hidden = await client.post(
        f"{url}/comments", json={"body": "x", "internal": True}, headers=seller
    )
    assert hidden.status_code == 403
    detail = (await client.post(f"{url}/comments", json={"body": "305"}, headers=seller)).json()
    assert detail["status"] == "in_progress"  # javob keldi

    assert (
        await client.post(f"{url}/status", json={"status": "resolved"}, headers=seller)
    ).status_code == 403
    await client.post(f"{url}/status", json={"status": "resolved"}, headers=coder)
    assert "ticket_resolved" in await _notifications(session, team["seller"])
    reopened = await client.post(f"{url}/status", json={"status": "in_progress"}, headers=seller)
    assert reopened.json()["resolved_at"] is None
    await client.post(f"{url}/status", json={"status": "resolved"}, headers=coder)
    assert (await client.post(f"{url}/rate", json={"rating": 5}, headers=coder)).status_code == 403
    rated = (await client.post(f"{url}/rate", json={"rating": 5}, headers=seller)).json()
    assert (rated["status"], rated["rating"], rated["can_rate"]) == ("closed", 5, False)
    closed = await client.post(f"{url}/comments", json={"body": "x"}, headers=seller)
    assert closed.json()["detail"]["code"] == "helpdesk.closed"
    stats = (await client.get("/helpdesk/stats", headers=coder)).json()
    assert (stats["open"], stats["resolved_30d"], stats["avg_rating"]) == (0, 1, 5.0)

    # Boshqa bo'limga o'tkazish: ijrochi bo'shaydi va endi ko'rmaydi
    ticket = (await client.post("/helpdesk/tickets", json=data, headers=hr)).json()
    url = f"/helpdesk/tickets/{ticket['id']}"
    await client.patch(url, json={"assignee_id": team["coder"].id}, headers=coder)
    await client.patch(url, json={"category_id": ids["Savdo"]}, headers=coder)
    assert (await client.get(url, headers=coder)).status_code == 404
    moved = (await client.get(url, headers=boss)).json()
    assert (moved["assignee"], moved["status"]) == (None, "new")
    assert "ticket_new" in await _notifications(session, team["boss"])
    in_use = await client.delete(f"/helpdesk/categories/{ids['IT']}", headers=hr)
    assert in_use.json()["detail"]["code"] == "helpdesk.category_in_use"

    # Bo'limda boshqa ijrochi yo'q — murojaat egasiz qolmasin, boshqaruvchiga aytiladi
    before = (await _notifications(session, team["hr"])).count("ticket_new")
    await client.post(
        "/helpdesk/tickets", json={"category_id": ids["IT"], "title": "O'zimniki"}, headers=coder
    )
    assert (await _notifications(session, team["hr"])).count("ticket_new") == before + 1

    # Kunlik ish: kechikkani eslatiladi (bir marta), hal qilingani yopiladi
    now = datetime.now(UTC).replace(hour=7)
    await session.execute(
        update(HelpdeskTicket)
        .where(HelpdeskTicket.id == ticket["id"])
        .values(due_at=now - timedelta(hours=1))
    )
    old = HelpdeskTicket(
        category_id=ids["IT"],
        title="Eski",
        status=TicketStatus.RESOLVED,
        resolved_at=now - timedelta(days=9),
    )
    session.add(old)
    await session.commit()
    await run_daily(now)
    await run_daily(now + timedelta(days=1))
    assert (await _notifications(session, team["boss"])).count("tickets_overdue") == 1
    await session.refresh(old)
    assert old.status == TicketStatus.CLOSED
