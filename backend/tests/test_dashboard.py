"""Dashboard: shaxsiy vidjetlar hamma uchun, tashkilot statistikasi faqat ruxsat bilan."""

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Role
from tests.conftest import create_user, login


async def test_personal_and_org_dashboard(
    client: AsyncClient, session: AsyncSession, admin_headers
):
    worker = await create_user(session, Role.EMPLOYEE, "worker@example.com")
    await client.post(
        "/tasks",
        json={"title": "Hisobot", "assignee_id": worker.id, "due_date": "2020-01-01"},
        headers=admin_headers,
    )
    await client.post("/announcements", json={"title": "Salom", "body": "!"}, headers=admin_headers)
    survey = (
        await client.post(
            "/surveys",
            json={"title": "S", "questions": [{"kind": "rating", "text": "?"}]},
            headers=admin_headers,
        )
    ).json()
    await client.post(
        f"/surveys/{survey['id']}/status", json={"status": "active"}, headers=admin_headers
    )

    h = await login(client, "worker@example.com")
    me = (await client.get("/dashboard/me", headers=h)).json()
    assert me["tasks_by_status"] == {"todo": 1} and me["tasks_overdue"] == 1
    assert me["my_tasks"][0]["title"] == "Hisobot"
    assert me["announcements_unread"] == 1 and me["announcements"][0]["is_read"] is False
    assert [s["title"] for s in me["surveys"]] == ["S"]
    counters = (await client.get("/dashboard/counters", headers=h)).json()
    assert counters == {
        "tasks": 1,
        "announcements": 1,
        "assessments": 0,
        "surveys": 1,
        "review": 0,
        "requests": 0,
        "interviews": 0,
        "documents": 0,
        "onboarding": 0,
        "helpdesk": 0,
        "courses": 0,
    }

    assert (await client.get("/dashboard/stats", headers=h)).status_code == 403
    stats = (await client.get("/dashboard/stats", headers=admin_headers)).json()
    assert stats["tasks_open"] == 1 and stats["tasks_overdue"] == 1 and stats["surveys_active"] == 1
