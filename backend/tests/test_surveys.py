"""So'rovnomalar: anonimlik, bir marta ovoz berish, natijalar, majburiy savollar."""

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Role
from app.modules.notifications.models import Notification
from app.modules.surveys.models import SurveyResponse
from tests.conftest import create_user, login

SURVEY = {
    "title": "Ofis haqida",
    "is_anonymous": True,
    "results_visible": True,
    "questions": [
        {"kind": "single", "text": "Ofis qulaymi?", "options": ["Ha", "Yo'q", " "]},
        {"kind": "rating", "text": "Oshxona bahosi"},
        {"kind": "text", "text": "Taklif", "required": False},
    ],
}


async def test_anonymous_survey(client: AsyncClient, session: AsyncSession, admin_headers):
    worker = await create_user(session, Role.EMPLOYEE, "worker@example.com")
    created = await client.post("/surveys", json=SURVEY, headers=admin_headers)
    assert created.status_code == 201, created.text
    survey = created.json()
    assert survey["status"] == "draft" and len(survey["questions"][0]["options"]) == 2

    h = await login(client, "worker@example.com")
    assert (await client.get("/surveys", headers=h)).json() == []  # qoralama ko'rinmaydi
    started = await client.post(
        f"/surveys/{survey['id']}/status", json={"status": "active"}, headers=admin_headers
    )
    assert started.json()["is_open"] is True
    notes = list(
        await session.scalars(select(Notification.type).where(Notification.user_id == worker.id))
    )
    assert notes == ["survey_new"]

    detail = (await client.get(f"/surveys/{survey['id']}", headers=h)).json()
    q1, q2, q3 = detail["questions"]
    missing = await client.post(
        f"/surveys/{survey['id']}/responses",
        json={"answers": [{"question_id": q1["id"], "option_ids": [q1["options"][0]["id"]]}]},
        headers=h,
    )
    assert missing.json()["detail"]["code"] == "survey.answer_required"
    answers = {
        "answers": [
            {"question_id": q1["id"], "option_ids": [q1["options"][0]["id"]]},
            {"question_id": q2["id"], "rating": 4},
            {"question_id": q3["id"], "text": "Ko'proq choy"},
        ]
    }
    assert (
        await client.post(f"/surveys/{survey['id']}/responses", json=answers, headers=h)
    ).status_code == 204
    twice = await client.post(f"/surveys/{survey['id']}/responses", json=answers, headers=h)
    assert twice.status_code == 409

    # Anonim: javob foydalanuvchiga bog'lanmagan
    response = await session.scalar(select(SurveyResponse))
    assert response.user_id is None and response.created_at is None

    results = (await client.get(f"/surveys/{survey['id']}/results", headers=admin_headers)).json()
    assert results["responses"] == 1 and results["audience_count"] == 2
    r1, r2, r3 = results["questions"]
    assert [o["count"] for o in r1["options"]] == [1, 0]
    assert r2["rating_avg"] == 4
    assert r3["texts"] == [{"text": "Ko'proq choy", "author": None}]

    # Ovoz bergan xodim natijani ko'radi (matnli javoblarsiz)
    mine = (await client.get(f"/surveys/{survey['id']}/results", headers=h)).json()
    assert mine["questions"][2]["texts"] == [] and mine["audience_count"] is None

    locked = await client.patch(
        f"/surveys/{survey['id']}", json={"questions": []}, headers=admin_headers
    )
    assert locked.json()["detail"]["code"] == "survey.not_draft"
    closed = await client.post(
        f"/surveys/{survey['id']}/status", json={"status": "closed"}, headers=admin_headers
    )
    assert closed.json()["is_open"] is False


async def test_named_survey_and_audience(client: AsyncClient, session: AsyncSession, admin_headers):
    worker = await create_user(session, Role.EMPLOYEE, "worker@example.com")
    await create_user(session, Role.MANAGER, "boss@example.com")
    data = {
        **SURVEY,
        "is_anonymous": False,
        "results_visible": False,
        "audience": {"all": False, "roles": ["manager"]},
    }
    survey = (await client.post("/surveys", json=data, headers=admin_headers)).json()
    await client.post(
        f"/surveys/{survey['id']}/status", json={"status": "active"}, headers=admin_headers
    )

    h = await login(client, "worker@example.com")
    assert (await client.get(f"/surveys/{survey['id']}", headers=h)).status_code == 404
    b = await login(client, "boss@example.com")
    q = (await client.get(f"/surveys/{survey['id']}", headers=b)).json()["questions"]
    answers = {
        "answers": [
            {"question_id": q[0]["id"], "option_ids": [q[0]["options"][1]["id"]]},
            {"question_id": q[1]["id"], "rating": 5},
            {"question_id": q[2]["id"], "text": "Yaxshi"},
        ]
    }
    assert (
        await client.post(f"/surveys/{survey['id']}/responses", json=answers, headers=b)
    ).status_code == 204
    assert (
        await client.get(f"/surveys/{survey['id']}/results", headers=b)
    ).status_code == 404  # results_visible=false
    results = (await client.get(f"/surveys/{survey['id']}/results", headers=admin_headers)).json()
    assert results["questions"][2]["texts"][0]["author"]["full_name"] == "Test manager"
    assert worker.id
