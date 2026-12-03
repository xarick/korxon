"""Testlar: yaratish, tayinlash, topshirish, avtomatik va qo'lda baholash, vaqt chegarasi."""

import asyncio
from datetime import timedelta

from httpx import AsyncClient
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import utcnow
from app.core.permissions import Role
from app.modules.assessments.models import Attempt
from tests.conftest import create_user, login

QUESTIONS = [
    {
        "kind": "single",
        "text": "2+2?",
        "points": 2,
        "options": [{"text": "3"}, {"text": "4", "is_correct": True}],
    },
    {
        "kind": "multiple",
        "text": "Juft sonlar?",
        "points": 2,
        "options": [
            {"text": "2", "is_correct": True},
            {"text": "3"},
            {"text": "4", "is_correct": True},
        ],
    },
    {"kind": "text", "text": "O'zingiz haqingizda", "points": 6},
]


async def _published(client: AsyncClient, headers, **settings) -> dict:
    created = await client.post(
        "/assessments",
        json={"title": "Kirish testi", "pass_percent": 50, **settings},
        headers=headers,
    )
    assert created.status_code == 201, created.text
    test_id = created.json()["id"]
    saved = await client.put(
        f"/assessments/{test_id}/questions", json={"questions": QUESTIONS}, headers=headers
    )
    assert saved.status_code == 200, saved.text
    published = await client.patch(
        f"/assessments/{test_id}", json={"status": "published"}, headers=headers
    )
    assert published.json()["status"] == "published"
    return published.json()


async def test_question_validation(client: AsyncClient, admin_headers):
    test_id = (
        await client.post("/assessments", json={"title": "T"}, headers=admin_headers)
    ).json()["id"]
    bad = await client.put(
        f"/assessments/{test_id}/questions",
        json={
            "questions": [
                {
                    "kind": "single",
                    "text": "?",
                    "options": [
                        {"text": "a", "is_correct": True},
                        {"text": "b", "is_correct": True},
                    ],
                }
            ]
        },
        headers=admin_headers,
    )
    assert bad.json()["detail"]["code"] == "assessment.correct_required"
    empty = await client.patch(
        f"/assessments/{test_id}", json={"status": "published"}, headers=admin_headers
    )
    assert empty.json()["detail"]["code"] == "assessment.no_questions"
    assign = await client.post(
        f"/assessments/{test_id}/assign", json={"user_ids": [1]}, headers=admin_headers
    )
    assert assign.json()["detail"]["code"] == "assessment.not_published"


async def test_employee_flow_with_manual_review(
    client: AsyncClient, session: AsyncSession, admin_headers
):
    test = await _published(client, admin_headers)
    assert test["questions_count"] == 3 and test["total_points"] == 10
    worker = await create_user(session, Role.EMPLOYEE, "worker@example.com")
    assigned = await client.post(
        f"/assessments/{test['id']}/assign", json={"user_ids": [worker.id]}, headers=admin_headers
    )
    assert assigned.json() == {"created": 1, "skipped": 0}
    again = await client.post(
        f"/assessments/{test['id']}/assign", json={"user_ids": [worker.id]}, headers=admin_headers
    )
    assert again.json() == {"created": 0, "skipped": 1}

    h = await login(client, "worker@example.com")
    mine = (await client.get("/testing/assessments", headers=h)).json()
    assert mine[0]["can_start"] is True and mine[0]["questions_count"] == 3

    attempt = (await client.post(f"/testing/assessments/{test['id']}/start", headers=h)).json()
    assert all("is_correct" not in o for q in attempt["questions"] for o in q["options"])
    q = {x["text"]: x for x in attempt["questions"]}
    four = next(o["id"] for o in q["2+2?"]["options"] if o["text"] == "4")
    evens = [o["id"] for o in q["Juft sonlar?"]["options"] if o["text"] in ("2", "3")]  # xato
    url = f"/testing/attempts/{attempt['id']}"
    assert (
        await client.put(f"{url}/answers/{q['2+2?']['id']}", json={"option_ids": [four]}, headers=h)
    ).status_code == 204
    await client.put(
        f"{url}/answers/{q['Juft sonlar?']['id']}", json={"option_ids": evens}, headers=h
    )
    await client.put(
        f"{url}/answers/{q[chr(79) + chr(39) + 'zingiz haqingizda']['id']}",
        json={"text": "Men dasturchiman"},
        headers=h,
    )
    # Qayta boshlash — o'sha urinish qaytadi
    assert (await client.post(f"/testing/assessments/{test['id']}/start", headers=h)).json()[
        "id"
    ] == attempt["id"]

    submitted = (await client.post(f"{url}/submit", headers=h)).json()
    assert submitted["status"] == "pending_review" and submitted["result"] is None
    assert (
        await client.put(f"{url}/answers/{q['2+2?']['id']}", json={"option_ids": []}, headers=h)
    ).status_code == 400
    again = await client.post(f"/testing/assessments/{test['id']}/start", headers=h)
    assert again.json()["detail"]["code"] == "assessment.no_attempts_left"

    pending = (
        await client.get("/assessments/attempts?status=pending_review", headers=admin_headers)
    ).json()
    assert len(pending) == 1 and pending[0]["user"]["id"] == worker.id
    review = (
        await client.get(f"/assessments/attempts/{attempt['id']}", headers=admin_headers)
    ).json()
    points = {a["question"]["text"]: a["points"] for a in review["answers"]}
    assert (
        points["2+2?"] == 2
        and points["Juft sonlar?"] == 0
        and points["O'zingiz haqingizda"] is None
    )

    text_q = q["O'zingiz haqingizda"]["id"]
    too_much = await client.post(
        f"/assessments/attempts/{attempt['id']}/grade",
        json={"grades": [{"question_id": text_q, "points": 7}]},
        headers=admin_headers,
    )
    assert too_much.status_code == 400
    graded = await client.post(
        f"/assessments/attempts/{attempt['id']}/grade",
        json={"grades": [{"question_id": text_q, "points": 4}]},
        headers=admin_headers,
    )
    body = graded.json()
    assert (
        body["status"] == "graded"
        and body["score"] == 6
        and body["percent"] == 60
        and body["passed"] is True
    )

    mine = (await client.get("/testing/assessments", headers=h)).json()
    assert mine[0]["result"]["percent"] == 60 and mine[0]["can_start"] is False

    # Topshirilgan testning savollarini o'zgartirib bo'lmaydi — nusxa olinadi
    locked = await client.put(
        f"/assessments/{test['id']}/questions", json={"questions": QUESTIONS}, headers=admin_headers
    )
    assert locked.json()["detail"]["code"] == "assessment.has_attempts"
    copy = (await client.post(f"/assessments/{test['id']}/duplicate", headers=admin_headers)).json()
    assert copy["status"] == "draft" and copy["questions_count"] == 3 and copy["editable"] is True
    assert (
        await client.delete(f"/assessments/{test['id']}", headers=admin_headers)
    ).status_code == 400


async def test_time_limit_auto_submits(client: AsyncClient, session: AsyncSession, admin_headers):
    test = await _published(client, admin_headers, time_limit_minutes=5)
    worker = await create_user(session, Role.EMPLOYEE, "worker@example.com")
    await client.post(
        f"/assessments/{test['id']}/assign", json={"user_ids": [worker.id]}, headers=admin_headers
    )
    h = await login(client, "worker@example.com")
    attempt = (await client.post(f"/testing/assessments/{test['id']}/start", headers=h)).json()
    assert attempt["deadline_at"] is not None

    await session.execute(
        update(Attempt)
        .where(Attempt.id == attempt["id"])
        .values(deadline_at=utcnow() - timedelta(minutes=1))
    )
    await session.commit()
    first_q = attempt["questions"][0]["id"]
    late = await client.put(
        f"/testing/attempts/{attempt['id']}/answers/{first_q}", json={"option_ids": []}, headers=h
    )
    assert late.json()["detail"]["code"] == "assessment.attempt_closed"
    view = (await client.get(f"/testing/attempts/{attempt['id']}", headers=h)).json()
    assert view["status"] == "graded" and view["result"]["score"] == 0


async def test_employee_cannot_manage(client: AsyncClient, session: AsyncSession):
    await create_user(session, Role.EMPLOYEE, "worker@example.com")
    h = await login(client, "worker@example.com")
    assert (await client.get("/assessments", headers=h)).status_code == 403
    assert (await client.get("/testing/assessments", headers=h)).json() == []


async def test_submit_is_idempotent_and_answers_validated(
    client: AsyncClient, session: AsyncSession, admin_headers
):
    test = await _published(client, admin_headers)
    user = await create_user(session, Role.EMPLOYEE, "worker@example.com")
    await client.post(
        f"/assessments/{test['id']}/assign", json={"user_ids": [user.id]}, headers=admin_headers
    )
    h = await login(client, "worker@example.com")
    attempt = (await client.post(f"/testing/assessments/{test['id']}/start", headers=h)).json()
    url = f"/testing/attempts/{attempt['id']}"
    single = next(q for q in attempt["questions"] if q["kind"] == "single")
    text_q = next(q for q in attempt["questions"] if q["kind"] == "text")

    # Bitta javobli savolga ikki variant yuborib bo'lmaydi
    both = [o["id"] for o in single["options"]]
    bad = await client.put(f"{url}/answers/{single['id']}", json={"option_ids": both}, headers=h)
    assert bad.status_code == 400 and bad.json()["detail"]["code"] == "assessment.single_choice"

    # Bir savolga qayta-qayta saqlash — bitta javob, oxirgisi qoladi
    for option in both:
        saved = await client.put(
            f"{url}/answers/{single['id']}", json={"option_ids": [option]}, headers=h
        )
        assert saved.status_code == 204
    await client.put(f"{url}/answers/{text_q['id']}", json={"text": "Men haqimda"}, headers=h)
    view = (await client.get(url, headers=h)).json()
    assert [a["option_ids"] for a in view["answers"] if a["question_id"] == single["id"]] == [
        [both[-1]]
    ]

    # Ikki marta «Yakunlash» — muallifga bitta bildirishnoma
    assert (await client.post(f"{url}/submit", headers=h)).json()["status"] == "pending_review"
    assert (await client.post(f"{url}/submit", headers=h)).json()["status"] == "pending_review"
    notes = (await client.get("/notifications", headers=admin_headers)).json()
    items = notes["items"] if isinstance(notes, dict) else notes
    assert sum(1 for n in items if n["type"] == "assessment_review") == 1


async def test_parallel_answer_saves(client: AsyncClient, session: AsyncSession, admin_headers):
    test = await _published(client, admin_headers)
    user = await create_user(session, Role.EMPLOYEE, "worker@example.com")
    await client.post(
        f"/assessments/{test['id']}/assign", json={"user_ids": [user.id]}, headers=admin_headers
    )
    h = await login(client, "worker@example.com")
    attempt = (await client.post(f"/testing/assessments/{test['id']}/start", headers=h)).json()
    multiple = next(q for q in attempt["questions"] if q["kind"] == "multiple")
    ids = [o["id"] for o in multiple["options"]]
    url = f"/testing/attempts/{attempt['id']}/answers/{multiple['id']}"
    # Tez-tez bosish: bir savolga bir vaqtda bir nechta so'rov — hech biri 500 bermasin
    results = await asyncio.gather(
        *(client.put(url, json={"option_ids": ids[: i + 1]}, headers=h) for i in range(len(ids)))
    )
    assert [r.status_code for r in results] == [204] * len(ids)
    view = (await client.get(f"/testing/attempts/{attempt['id']}", headers=h)).json()
    assert len([a for a in view["answers"] if a["question_id"] == multiple["id"]]) == 1
