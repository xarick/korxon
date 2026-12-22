"""Modullarni yoqish va o'chirish: API, menyu ma'lumoti, dashboard."""

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.modules import Module
from app.core.permissions import Role
from app.modules.organization.models import Organization
from tests.conftest import create_user, login


async def _save(client: AsyncClient, headers, off: set[str]):
    enabled = [m.value for m in Module if m.value not in off]
    return await client.put("/organization/modules", json={"enabled": enabled}, headers=headers)


async def test_toggle_modules(client: AsyncClient, session: AsyncSession, admin_headers):
    session.add(Organization(id=1, name_uz="Test", settings={"reminder_hour": 8}))
    await session.commit()
    await create_user(session, Role.EMPLOYEE)
    employee = await login(client, "employee@example.com")
    assert len((await client.get("/meta")).json()["modules"]) == len(Module)

    assert (await _save(client, employee, {"tasks"})).status_code == 403
    # Kurslar testlarsiz ishlamaydi
    response = await _save(client, admin_headers, {"assessments"})
    assert response.json()["detail"]["code"] == "module.requires"

    off = {"tasks", "attendance", "helpdesk", "documents", "surveys"}
    assert (await _save(client, admin_headers, off)).status_code == 204
    assert not off & set((await client.get("/meta")).json()["modules"])
    for url in ("/tasks", "/projects", "/attendance/today", "/helpdesk/tickets", "/documents"):
        response = await client.get(url, headers=admin_headers)
        assert response.status_code == 403, url
        assert response.json()["detail"]["code"] == "module.disabled"
    # Fayllar ham egasining moduli bilan yopiladi
    params = {"owner_type": "task", "owner_id": 1}
    response = await client.get("/attachments", params=params, headers=admin_headers)
    assert response.json()["detail"]["code"] == "module.disabled"
    # Arizalar uchun ish kalendari ochiq qoladi, bosh sahifa ham ishlaydi
    for url in (
        "/attendance/calendar?year=2026",
        "/dashboard/me",
        "/dashboard/counters",
        "/announcements",
    ):
        assert (await client.get(url, headers=employee)).status_code == 200, url

    assert (await _save(client, admin_headers, set())).status_code == 204
    assert (await client.get("/tasks", headers=admin_headers)).status_code == 200
    settings = (await client.get("/reminders/settings", headers=admin_headers)).json()
    assert settings["hour"] == 8  # boshqa sozlamalarga tegilmaydi
