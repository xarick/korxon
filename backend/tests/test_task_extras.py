"""Vazifalar: loyihalar, checklist, kuzatuvchilar, takroriy vazifalar."""

from datetime import date, timedelta

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.tasks.models import Recurrence
from app.modules.tasks.service import next_due
from tests.conftest import login
from tests.test_tasks import _notifications, _team


async def test_project_members_see_tasks(client: AsyncClient, session: AsyncSession):
    team = await _team(session)
    boss = await login(client, "boss@example.com")
    seller = await login(client, "seller@example.com")
    coder = await login(client, "coder@example.com")

    body = {"name": "Sayt", "member_ids": [team["coder"].id]}
    assert (await client.post("/projects", json=body, headers=seller)).status_code == 403
    created = await client.post("/projects", json=body, headers=boss)
    assert created.status_code == 201, created.text
    project = created.json()["items"][0]
    assert project["can_edit"] is True and project["members"][0]["id"] == team["coder"].id

    task = (
        await client.post(
            "/tasks", json={"title": "Dizayn", "project_id": project["id"]}, headers=boss
        )
    ).json()
    listed = (await client.get(f"/tasks?project_id={project['id']}", headers=coder)).json()
    assert [t["id"] for t in listed] == [task["id"]]
    assert listed[0]["can_edit"] is False and listed[0]["can_move"] is False
    assert (await client.get(f"/tasks/{task['id']}", headers=seller)).status_code == 404
    assert (await client.get("/projects", headers=seller)).json()["items"] == []
    # A'zo bo'lmagan loyihaga vazifa qo'shib bo'lmaydi
    alien = {"title": "X", "project_id": project["id"]}
    assert (await client.post("/tasks", json=alien, headers=seller)).status_code == 400
    # A'zo tahrirlay olmaydi, egasi o'chirsa vazifa qoladi
    url = f"/projects/{project['id']}"
    assert (await client.patch(url, json={"name": "Y"}, headers=coder)).status_code == 403
    assert (await client.delete(url, headers=seller)).status_code == 404
    assert (await client.delete(url, headers=boss)).status_code == 204
    left = (await client.get(f"/tasks/{task['id']}", headers=boss)).json()
    assert left["project"] is None


async def test_checklist(client: AsyncClient, session: AsyncSession):
    team = await _team(session)
    boss = await login(client, "boss@example.com")
    seller = await login(client, "seller@example.com")
    task = (
        await client.post(
            "/tasks",
            json={"title": "A", "assignee_id": team["seller"].id, "checklist": ["Bir", "Ikki"]},
            headers=boss,
        )
    ).json()
    assert [i["text"] for i in task["checklist"]] == ["Bir", "Ikki"]
    url = f"/tasks/{task['id']}/checklist"
    first = task["checklist"][0]["id"]
    done = await client.patch(f"{url}/{first}", json={"is_done": True}, headers=seller)
    assert done.json()["checklist_done"] == 1 and done.json()["checklist_total"] == 2
    assert (await client.post(url, json={"text": "Uch"}, headers=seller)).status_code == 201
    card = (await client.get("/tasks", headers=seller)).json()[0]
    assert (card["checklist_done"], card["checklist_total"]) == (1, 3)
    coder = await login(client, "coder@example.com")
    assert (await client.post(url, json={"text": "X"}, headers=coder)).status_code == 404
    assert (await client.delete(f"{url}/{first}", headers=boss)).json()["checklist_total"] == 2


async def test_watchers(client: AsyncClient, session: AsyncSession):
    team = await _team(session)
    seller = await login(client, "seller@example.com")
    coder = await login(client, "coder@example.com")
    task = (
        await client.post(
            "/tasks", json={"title": "A", "watcher_ids": [team["coder"].id]}, headers=seller
        )
    ).json()
    assert await _notifications(session, team["coder"]) == ["task_watching"]
    url = f"/tasks/{task['id']}"
    watching = (await client.get("/tasks?scope=watching", headers=coder)).json()
    assert [t["id"] for t in watching] == [task["id"]]
    assert (await client.patch(url, json={"title": "B"}, headers=coder)).status_code == 403
    comment = await client.post(f"{url}/comments", json={"body": "Salom"}, headers=coder)
    assert comment.status_code == 201
    await client.post(f"{url}/move", json={"status": "done", "sort_order": 0}, headers=seller)
    assert await _notifications(session, team["coder"]) == ["task_watching", "task_done"]
    assert (await client.delete(f"{url}/watch", headers=coder)).status_code == 204
    assert (await client.get(url, headers=coder)).status_code == 404


async def test_recurring_task_spawns_once(client: AsyncClient, session: AsyncSession):
    team = await _team(session)
    boss = await login(client, "boss@example.com")
    seller = await login(client, "seller@example.com")
    assert (
        await client.post("/tasks", json={"title": "A", "recurrence": "weekly"}, headers=boss)
    ).status_code == 400
    today = date.today()
    task = (
        await client.post(
            "/tasks",
            json={
                "title": "Haftalik hisobot",
                "recurrence": "weekly",
                "due_date": today.isoformat(),
                "assignee_id": team["seller"].id,
                "watcher_ids": [team["coder"].id],
                "checklist": ["Yig'ish"],
            },
            headers=boss,
        )
    ).json()
    url = f"/tasks/{task['id']}"
    for status in ("done", "in_progress", "done"):
        moved = await client.post(
            f"{url}/move", json={"status": status, "sort_order": 0}, headers=seller
        )
        assert moved.status_code == 200, moved.text
    tasks = (await client.get("/tasks", headers=boss)).json()
    assert len(tasks) == 2
    following = next(t for t in tasks if t["id"] != task["id"])
    assert following["due_date"] == (today + timedelta(days=7)).isoformat()
    assert following["status"] == "todo" and following["recurrence"] == "weekly"
    assert following["assignee"]["id"] == team["seller"].id
    assert following["checklist_total"] == 1 and following["checklist_done"] == 0
    assert [w["id"] for w in following["watchers"]] == [team["coder"].id]


def test_next_due_dates():
    jan31 = date(2027, 1, 31)
    feb = next_due(jan31, Recurrence.MONTHLY, 31, date(2027, 1, 20))
    assert feb == date(2027, 2, 28)
    assert next_due(feb, Recurrence.MONTHLY, 31, feb) == date(2027, 3, 31)
    # Kechikib bajarilsa, o'tib ketgan sanalar yig'ilmaydi
    assert next_due(date(2027, 1, 1), Recurrence.WEEKLY, 1, date(2027, 1, 20)) == date(2027, 1, 22)
    assert next_due(date(2027, 1, 1), Recurrence.DAILY, 1, date(2027, 1, 5)) == date(2027, 1, 6)
    assert next_due(date(2027, 1, 9), Recurrence.DAILY, 9, date(2027, 1, 5)) == date(2027, 1, 10)
