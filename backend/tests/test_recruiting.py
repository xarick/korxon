"""Ishga qabul qilish: vakansiyalar, suhbatlar, nomzoddan xodim yaratish."""

from datetime import timedelta

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import utcnow
from app.core.permissions import Role
from tests.conftest import create_user, login
from tests.test_tasks import _notifications


async def _candidate(client: AsyncClient, headers, **data) -> dict:
    response = await client.post(
        "/candidates", json={"full_name": "Aliyev Vali", **data}, headers=headers
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_vacancy_counts(client: AsyncClient, session: AsyncSession, admin_headers):
    created = await client.post(
        "/vacancies", json={"title": "Buxgalter", "headcount": 2}, headers=admin_headers
    )
    assert created.status_code == 204, created.text
    vacancy = (await client.get("/vacancies", headers=admin_headers)).json()[0]
    candidate = await _candidate(client, admin_headers, vacancy_id=vacancy["id"])
    assert candidate["position_title"] == "Buxgalter"
    assert candidate["vacancy"]["id"] == vacancy["id"]
    await _candidate(client, admin_headers)
    listed = await client.get(f"/candidates?vacancy_id={vacancy['id']}", headers=admin_headers)
    assert listed.json()["total"] == 1
    assert (await client.get("/vacancies", headers=admin_headers)).json()[0][
        "candidates_active"
    ] == 1
    url = f"/vacancies/{vacancy['id']}"
    assert (
        await client.patch(url, json={"status": "closed"}, headers=admin_headers)
    ).status_code == 204
    assert (await client.get("/vacancies?status=open", headers=admin_headers)).json() == []
    assert (await client.delete(url, headers=admin_headers)).status_code == 204
    left = await client.get(f"/candidates/{candidate['id']}", headers=admin_headers)
    assert left.json()["vacancy"] is None
    await create_user(session)
    employee = await login(client, "employee@example.com")
    assert (await client.get("/vacancies", headers=employee)).status_code == 403


async def test_interview_feedback(client: AsyncClient, session: AsyncSession, admin_headers):
    lead = await create_user(session, email="lead@example.com")
    await create_user(session, email="other@example.com")
    candidate = await _candidate(client, admin_headers, phone="+998000000001")
    when = (utcnow() + timedelta(days=1)).isoformat()
    scheduled = await client.post(
        f"/candidates/{candidate['id']}/interviews",
        json={"scheduled_at": when, "interviewer_id": lead.id, "location": "204-xona"},
        headers=admin_headers,
    )
    assert scheduled.status_code == 201, scheduled.text
    assert scheduled.json()["status"] == "interview"
    interview_id = scheduled.json()["interviews"][0]["id"]
    assert await _notifications(session, lead) == ["interview_scheduled"]

    h = await login(client, "lead@example.com")
    mine = (await client.get("/interviews/mine", headers=h)).json()
    assert mine[0]["candidate"]["full_name"] == "Aliyev Vali"
    assert "phone" not in mine[0]["candidate"]
    assert (await client.get("/dashboard/counters", headers=h)).json()["interviews"] == 1
    url = f"/interviews/{interview_id}/feedback"
    other = await login(client, "other@example.com")
    good = {"result": "passed", "rating": 5, "feedback": "Zo'r"}
    assert (await client.post(url, json=good, headers=other)).status_code == 404
    assert (await client.post(url, json={"result": "planned"}, headers=h)).status_code == 400
    assert (await client.post(url, json=good, headers=h)).status_code == 204
    detail = (await client.get(f"/candidates/{candidate['id']}", headers=admin_headers)).json()
    assert detail["interviews"][0]["rating"] == 5
    assert (await client.get("/dashboard/counters", headers=h)).json()["interviews"] == 0


async def test_hire_creates_employee_once(
    client: AsyncClient, session: AsyncSession, admin_headers
):
    candidate = await _candidate(
        client, admin_headers, phone="+998000000001", email="vali@example.com"
    )
    url = f"/candidates/{candidate['id']}/hire"
    body = {
        "last_name": "Aliyev",
        "first_name": "Vali",
        "hire_date": "2027-01-11",
        "probation_end_date": "2027-04-11",
    }
    # Direktor nomzodlarni boshqaradi, lekin xodim qo'sha olmaydi
    await create_user(session, Role.DIRECTOR)
    director = await login(client, "director@example.com")
    assert (await client.post(url, json=body, headers=director)).status_code == 403
    hired = await client.post(url, json=body, headers=admin_headers)
    assert hired.status_code == 200, hired.text
    assert hired.json()["status"] == "hired"
    card = (
        await client.get(f"/employees/{hired.json()['employee_id']}", headers=admin_headers)
    ).json()
    assert card["employment_status"] == "probation" and card["phone"] == "+998000000001"
    assert card["personal_email"] == "vali@example.com"
    assert (await client.post(url, json=body, headers=admin_headers)).status_code == 400
    back = await client.patch(
        f"/candidates/{candidate['id']}", json={"status": "new"}, headers=admin_headers
    )
    assert back.status_code == 400
