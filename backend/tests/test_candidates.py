"""Nomzodlar: vaqtinchalik kirish, alohida token, test topshirish, kirishning yopilishi."""

from datetime import timedelta

from httpx import AsyncClient
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import utcnow
from app.modules.candidates.models import Candidate
from tests.test_assessments import _published


async def _candidate_with_access(client: AsyncClient, admin_headers) -> tuple[dict, dict, dict]:
    test = await _published(client, admin_headers)
    created = await client.post(
        "/candidates",
        json={
            "full_name": "Aliyev Vali",
            "position_title": "Dasturchi",
            "assessment_ids": [test["id"]],
        },
        headers=admin_headers,
    )
    assert created.status_code == 201, created.text
    candidate = created.json()
    assert candidate["status"] == "new" and candidate["assigned_count"] == 1
    access = await client.post(
        f"/candidates/{candidate['id']}/access", json={"days": 3}, headers=admin_headers
    )
    assert access.status_code == 200, access.text
    return test, candidate, access.json()


async def test_candidate_full_flow(client: AsyncClient, session: AsyncSession, admin_headers):
    test, candidate, creds = await _candidate_with_access(client, admin_headers)
    assert creds["login"].startswith("n-") and len(creds["password"]) == 8
    assert creds["url"].endswith("/exam")

    # Nomzod paroli oddiy kirishda ishlamaydi va aksincha
    plain = await client.post(
        "/auth/login", json={"login": creds["login"], "password": creds["password"]}
    )
    assert plain.status_code in (401, 422)
    wrong = await client.post("/exam/login", json={"login": creds["login"], "password": "xxxxxxxx"})
    assert wrong.status_code == 401
    token = (
        await client.post(
            "/exam/login", json={"login": creds["login"].upper(), "password": creds["password"]}
        )
    ).json()
    h = {"Authorization": f"Bearer {token['access_token']}"}
    assert (await client.get("/exam/me", headers=h)).json()["full_name"] == "Aliyev Vali"
    # Nomzod tokeni xodim API'siga o'tmaydi, xodim tokeni nomzod API'siga o'tmaydi
    assert (await client.get("/auth/me", headers=h)).status_code == 401
    assert (await client.get("/tasks", headers=h)).status_code == 401
    assert (await client.get("/exam/assessments", headers=admin_headers)).status_code == 401

    mine = (await client.get("/exam/assessments", headers=h)).json()
    assert [m["title"] for m in mine] == ["Kirish testi"]
    attempt = (await client.post(f"/exam/assessments/{test['id']}/start", headers=h)).json()
    q = next(x for x in attempt["questions"] if x["kind"] == "single")
    correct = next(o["id"] for o in q["options"] if o["text"] == "4")
    await client.put(
        f"/exam/attempts/{attempt['id']}/answers/{q['id']}",
        json={"option_ids": [correct]},
        headers=h,
    )
    done = await client.post(f"/exam/attempts/{attempt['id']}/submit", headers=h)
    assert done.status_code == 200
    assert done.json()["result"] is None  # nomzod natijani ko'rmaydi

    # Hamma test topshirildi — kirish yopildi
    closed = await client.get("/exam/me", headers=h)
    assert closed.status_code == 403
    assert closed.json()["detail"]["code"] == "candidate.access_closed"
    again = await client.post(
        "/exam/login", json={"login": creds["login"], "password": creds["password"]}
    )
    assert again.status_code == 403

    detail = (await client.get(f"/candidates/{candidate['id']}", headers=admin_headers)).json()
    assert detail["status"] == "completed" and detail["access_active"] is False
    assert detail["finished_count"] == 1 and detail["attempts"][0]["score"] == 2
    assert detail["attempts"][0]["candidate"]["full_name"] == "Aliyev Vali"

    hired = await client.patch(
        f"/candidates/{candidate['id']}", json={"status": "hired"}, headers=admin_headers
    )
    assert hired.json()["status"] == "hired"
    reissue = await client.post(
        f"/candidates/{candidate['id']}/access", json={}, headers=admin_headers
    )
    assert reissue.json()["detail"]["code"] == "candidate.closed_status"


async def test_access_expiry_and_revoke(client: AsyncClient, session: AsyncSession, admin_headers):
    _, candidate, creds = await _candidate_with_access(client, admin_headers)
    await session.execute(
        update(Candidate)
        .where(Candidate.id == candidate["id"])
        .values(access_expires_at=utcnow() - timedelta(minutes=1))
    )
    await session.commit()
    expired = await client.post(
        "/exam/login", json={"login": creds["login"], "password": creds["password"]}
    )
    assert expired.status_code == 403

    # Yangi parol berilsa — eski parol ishlamaydi
    fresh = (
        await client.post(
            f"/candidates/{candidate['id']}/access", json={"days": 1}, headers=admin_headers
        )
    ).json()
    assert fresh["login"] == creds["login"]
    assert (
        await client.post(
            "/exam/login", json={"login": creds["login"], "password": creds["password"]}
        )
    ).status_code == 401
    token = (
        await client.post(
            "/exam/login", json={"login": fresh["login"], "password": fresh["password"]}
        )
    ).json()
    h = {"Authorization": f"Bearer {token['access_token']}"}
    assert (await client.get("/exam/me", headers=h)).status_code == 200
    assert (
        await client.delete(f"/candidates/{candidate['id']}/access", headers=admin_headers)
    ).status_code == 204
    assert (await client.get("/exam/me", headers=h)).status_code == 403


async def test_access_requires_assessment(client: AsyncClient, admin_headers):
    candidate = (
        await client.post("/candidates", json={"full_name": "X"}, headers=admin_headers)
    ).json()
    response = await client.post(
        f"/candidates/{candidate['id']}/access", json={}, headers=admin_headers
    )
    assert response.json()["detail"]["code"] == "candidate.no_assessments"
    listed = (await client.get("/candidates?q=x", headers=admin_headers)).json()
    assert listed["total"] == 1


async def test_abandoned_attempt_finished_by_background_job(
    client: AsyncClient, session: AsyncSession, admin_headers
):
    """Nomzod testni boshlab, brauzerni yopib ketdi: muddat o'tgach fon vazifasi urinishni
    yakunlaydi, HR'ga xabar boradi va nomzod kirishi yopiladi."""
    from app.modules.assessments.jobs import expire_overdue
    from app.modules.assessments.models import Attempt

    test, candidate, creds = await _candidate_with_access(client, admin_headers)
    token = (
        await client.post(
            "/exam/login", json={"login": creds["login"], "password": creds["password"]}
        )
    ).json()["access_token"]
    h = {"Authorization": f"Bearer {token}"}
    attempt = (await client.post(f"/exam/assessments/{test['id']}/start", headers=h)).json()
    text_q = next(q for q in attempt["questions"] if q["kind"] == "text")
    await client.put(
        f"/exam/attempts/{attempt['id']}/answers/{text_q['id']}",
        json={"text": "Javob"},
        headers=h,
    )
    assert await expire_overdue() == 0  # muddati hali o'tmagan

    await session.execute(
        update(Attempt)
        .where(Attempt.id == attempt["id"])
        .values(deadline_at=utcnow() - timedelta(minutes=5))
    )
    await session.commit()
    assert await expire_overdue() == 1
    assert await expire_overdue() == 0  # ikkinchi marta tegilmaydi

    detail = (await client.get(f"/candidates/{candidate['id']}", headers=admin_headers)).json()
    assert detail["status"] == "completed" and detail["access_active"] is False
    assert detail["attempts"][0]["status"] == "pending_review"
    notes = (await client.get("/notifications", headers=admin_headers)).json()["items"]
    assert [n["type"] for n in notes].count("assessment_review") == 1
    assert (await client.get("/exam/me", headers=h)).status_code == 403


async def test_candidate_login_rate_limit(client: AsyncClient, admin_headers):
    _, _, creds = await _candidate_with_access(client, admin_headers)
    for _ in range(5):
        wrong = await client.post("/exam/login", json={"login": creds["login"], "password": "x"})
        assert wrong.status_code == 401
    blocked = await client.post(
        "/exam/login", json={"login": creds["login"], "password": creds["password"]}
    )
    assert blocked.status_code == 429
