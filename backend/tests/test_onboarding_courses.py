"""Onboarding/offboarding bosqichlari, kurslar, yakuniy test va sertifikat."""

from datetime import date, timedelta

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.assets.models import Asset, AssetCategory, AssetStatus
from app.modules.employees.models import Employee
from app.modules.users.models import User
from tests.conftest import login
from tests.test_requests import _notifications, _team

TODAY = date.today()


async def _employee(session: AsyncSession, last_name: str) -> int:
    return await session.scalar(select(Employee.id).where(Employee.last_name == last_name))


async def _assessment(client: AsyncClient, headers) -> dict:
    test = (await client.post("/assessments", json={"title": "Yakuniy"}, headers=headers)).json()
    questions = [
        {
            "kind": "single",
            "text": "2+2?",
            "points": 1,
            "options": [{"text": "4", "is_correct": True}, {"text": "5", "is_correct": False}],
        }
    ]
    url = f"/assessments/{test['id']}"
    response = await client.put(f"{url}/questions", json={"questions": questions}, headers=headers)
    assert response.status_code == 200, response.text
    response = await client.patch(
        url, json={"status": "published", "max_attempts": 3}, headers=headers
    )
    assert response.status_code == 200, response.text
    return response.json()


async def _course(client: AsyncClient, headers, **extra) -> dict:
    data = {
        "title": "Xavfsizlik",
        "lessons": [{"title": "Bir", "body": "Matn 1"}, {"title": "Ikki", "body": "Matn 2"}],
        **extra,
    }
    course = (await client.post("/courses", json=data, headers=headers)).json()
    response = await client.post(f"/courses/{course['id']}/status/published", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


async def _take(client: AsyncClient, headers, assessment_id: int, answer: str) -> None:
    attempt = (
        await client.post(f"/testing/assessments/{assessment_id}/start", headers=headers)
    ).json()
    question = attempt["questions"][0]
    option = next(o["id"] for o in question["options"] if o["text"] == answer)
    url = f"/testing/attempts/{attempt['id']}"
    response = await client.put(
        f"{url}/answers/{question['id']}", json={"option_ids": [option]}, headers=headers
    )
    assert response.status_code < 300, response.text
    response = await client.post(f"{url}/submit", headers=headers)
    assert response.status_code == 200, response.text


async def test_onboarding_with_course(client: AsyncClient, session: AsyncSession):
    team = await _team(session)
    hr = await login(client, "hr@example.com")
    test = await _assessment(client, hr)
    course = await _course(client, hr, assessment_id=test["id"])
    steps = [
        {"title": "Kurs", "assignee_kind": "employee", "action": "course", "due_days": 5},
        {"title": "Tanishtirish", "assignee_kind": "manager"},
        {"title": "Hujjatlar", "assignee_kind": "initiator", "due_days": -1},
    ]
    template = {"kind": "onboarding", "name": "Yangi xodim", "steps": steps}
    response = await client.post("/onboarding/templates", json=template, headers=hr)
    assert response.json()["detail"]["code"] == "onboarding.course_required"
    steps[0]["course_id"] = course["id"]
    template_id = (await client.post("/onboarding/templates", json=template, headers=hr)).json()[
        "id"
    ]

    start = {
        "template_id": template_id,
        "employee_id": await _employee(session, "Seller"),
        "start_date": TODAY.isoformat(),
    }
    process = (await client.post("/onboarding/processes", json=start, headers=hr)).json()
    owners = [s["assignee"]["id"] for s in process["steps"]]
    assert owners == [team["seller"].id, team["boss"].id, team["hr"].id]
    assert process["steps"][0]["due_date"] == (TODAY + timedelta(days=5)).isoformat()
    assert process["overdue"] == 1
    again = await client.post("/onboarding/processes", json=start, headers=hr)
    assert again.json()["detail"]["code"] == "onboarding.already_active"
    assert await _notifications(session, team["seller"]) == [
        "course_assigned",
        "onboarding_started",
    ]

    seller = await login(client, "seller@example.com")
    boss = await login(client, "boss@example.com")
    coder = await login(client, "coder@example.com")
    url = f"/onboarding/processes/{process['id']}"
    assert (await client.get(url, headers=coder)).status_code == 404
    assert (await client.get("/onboarding/processes", headers=seller)).status_code == 403
    course_step, boss_step, hr_step = (s["id"] for s in process["steps"])
    # Birovning bosqichi va tugamagan kurs
    response = await client.post(f"/onboarding/steps/{boss_step}/complete", json={}, headers=seller)
    assert response.status_code == 403
    response = await client.post(
        f"/onboarding/steps/{course_step}/complete", json={}, headers=seller
    )
    assert response.json()["detail"]["code"] == "onboarding.course_not_finished"
    response = await client.post(
        f"/onboarding/steps/{boss_step}/complete", json={"note": "Zo'r"}, headers=boss
    )
    assert response.json()["steps_done"] == 1
    await client.post(f"/onboarding/steps/{hr_step}/complete", json={}, headers=hr)

    # Kurs: ikkinchi dars birinchisidan oldin yopiq
    detail = (await client.get(f"/courses/{course['id']}", headers=seller)).json()
    first, second = detail["lessons"]
    assert (first["body"], second["body"], second["locked"]) == ("Matn 1", None, True)
    lessons = f"/courses/{course['id']}/lessons"
    response = await client.post(f"{lessons}/{second['id']}/complete", headers=seller)
    assert response.json()["detail"]["code"] == "course.lesson_locked"
    await client.post(f"{lessons}/{first['id']}/complete", headers=seller)
    detail = (await client.post(f"{lessons}/{second['id']}/complete", headers=seller)).json()
    assert detail["test_pending"] and detail["completed_at"] is None

    # Testdan yiqilsa kurs yakunlanmaydi, o'tsa — sertifikat va onboarding bosqichi
    await _take(client, seller, test["id"], "5")
    detail = (await client.get(f"/courses/{course['id']}", headers=seller)).json()
    assert detail["completed_at"] is None
    await _take(client, seller, test["id"], "4")
    detail = (await client.get(f"/courses/{course['id']}", headers=seller)).json()
    assert detail["completed_at"] and not detail["test_pending"]
    process = (await client.get(url, headers=hr)).json()
    assert process["status"] == "completed"
    assert "onboarding_finished" in await _notifications(session, team["hr"])

    code = detail["certificate_code"]
    check = (await client.get(f"/courses/certificates/{code}")).json()  # kirmasdan
    assert check["course"] == "Xavfsizlik"
    assert (await client.get("/courses/certificates/yoq")).status_code == 404
    pdf = await client.get(f"/courses/certificates/{code}/pdf", headers=seller)
    assert pdf.content.startswith(b"%PDF")
    assert (await client.get(f"/courses/certificates/{code}/pdf", headers=coder)).status_code == 404
    rows = (await client.get(f"/courses/{course['id']}/enrollments", headers=hr)).json()
    assert (rows[0]["lessons_done"], rows[0]["test_percent"]) == (2, 100)
    assert (await client.delete(f"/courses/{course['id']}", headers=hr)).status_code == 400


async def test_course_visibility_and_editing(client: AsyncClient, session: AsyncSession):
    await _team(session)
    hr = await login(client, "hr@example.com")
    seller = await login(client, "seller@example.com")
    closed = await _course(client, hr, title="Yopiq")
    opened = await _course(client, hr, title="Ochiq", is_open=True, is_sequential=False)
    assert [c["title"] for c in (await client.get("/courses", headers=seller)).json()] == ["Ochiq"]
    assert (await client.get(f"/courses/{closed['id']}", headers=seller)).status_code == 404
    assert (await client.post(f"/courses/{closed['id']}/enroll", headers=seller)).status_code == 404
    url = f"/courses/{opened['id']}"
    detail = (await client.get(url, headers=seller)).json()
    assert all(x["locked"] and x["body"] is None for x in detail["lessons"])
    await client.post(f"{url}/enroll", headers=seller)
    first, second = (x["id"] for x in opened["lessons"])
    await client.post(f"{url}/lessons/{second}/complete", headers=seller)

    # Darslarni almashtirish: progress id bo'yicha saqlanadi
    data = {
        "title": "Ochiq",
        "is_open": True,
        "is_sequential": False,
        "lessons": [{"id": second, "title": "Ikki"}, {"title": "Uch"}],
    }
    response = await client.put(url, json=data, headers=hr)
    assert [x["title"] for x in response.json()["lessons"]] == ["Ikki", "Uch"]
    detail = (await client.get(url, headers=seller)).json()
    assert [x["done"] for x in detail["lessons"]] == [True, False]
    assert (await client.post(f"{url}/lessons/{first}/complete", headers=seller)).status_code == 404
    third = detail["lessons"][1]["id"]
    detail = (await client.post(f"{url}/lessons/{third}/complete", headers=seller)).json()
    assert detail["certificate_code"]
    bad = {**data, "lessons": [{"title": "x", "video_url": "javascript:alert(1)"}]}
    assert (await client.put(url, json=bad, headers=hr)).status_code == 422


async def test_offboarding_starts_on_dismissal(client: AsyncClient, session: AsyncSession):
    team = await _team(session)
    hr = await login(client, "hr@example.com")
    seller_id = await _employee(session, "Seller")
    asset = Asset(
        inventory_number="A-1",
        name="Noutbuk",
        category=AssetCategory.LAPTOP,
        status=AssetStatus.IN_USE,
        holder_id=seller_id,
    )
    session.add(asset)
    await session.commit()
    template = {
        "kind": "offboarding",
        "name": "Bo'shash",
        "auto_start": True,
        "steps": [
            {"title": "Aktivlar", "action": "return_assets"},
            {"title": "Hisob", "action": "close_account"},
        ],
    }
    await client.post("/onboarding/templates", json=template, headers=hr)
    response = await client.patch(
        f"/employees/{seller_id}", json={"employment_status": "dismissed"}, headers=hr
    )
    assert response.status_code == 200, response.text
    # Qayta saqlash ikkinchi jarayonni boshlamaydi
    await client.patch(f"/employees/{seller_id}", json={"notes": "x"}, headers=hr)
    [row] = (await client.get("/onboarding/processes", headers=hr)).json()
    detail = (await client.get(f"/onboarding/processes/{row['id']}", headers=hr)).json()
    assert detail["assets_left"] == 1
    assets_step, account_step = (s["id"] for s in detail["steps"])
    response = await client.post(f"/onboarding/steps/{assets_step}/complete", json={}, headers=hr)
    assert response.json()["detail"]["code"] == "onboarding.assets_left"
    asset.holder_id = None
    await session.commit()
    await client.post(f"/onboarding/steps/{assets_step}/complete", json={}, headers=hr)
    response = await client.post(f"/onboarding/steps/{account_step}/complete", json={}, headers=hr)
    assert response.json()["status"] == "completed"
    active = await session.scalar(
        select(User.is_active)
        .where(User.id == team["seller"].id)
        .execution_options(populate_existing=True)
    )
    assert active is False
    response = await client.post(f"/onboarding/steps/{account_step}/reopen", headers=hr)
    assert response.json()["status"] == "active"


async def test_account_opened_after_onboarding_started(client: AsyncClient, session: AsyncSession):
    """Hisobi keyin ochilgan xodimga bosqichlari va kursi o'tadi, qo'lda berilgani — yo'q."""
    team = await _team(session)
    hr = await login(client, "hr@example.com")
    course = await _course(client, hr)
    steps = [
        {"title": "Kurs", "assignee_kind": "employee", "action": "course"},
        {"title": "Qoidalar", "assignee_kind": "employee"},
        {"title": "Rasm", "assignee_kind": "employee"},
        {"title": "Hujjat", "assignee_kind": "initiator"},
    ]
    steps[0]["course_id"] = course["id"]
    template = {"kind": "onboarding", "name": "Yangi", "auto_start": True, "steps": steps}
    response = await client.post("/onboarding/templates", json=template, headers=hr)
    assert response.status_code == 201, response.text
    employee = (
        await client.post(
            "/employees", json={"last_name": "Yangi", "first_name": "Xodim"}, headers=hr
        )
    ).json()
    [row] = (await client.get("/onboarding/processes", headers=hr)).json()
    url = f"/onboarding/processes/{row['id']}"
    detail = (await client.get(url, headers=hr)).json()
    assert {s["assignee"]["id"] for s in detail["steps"]} == {team["hr"].id}
    await client.patch(
        f"/onboarding/steps/{detail['steps'][2]['id']}",
        json={"assignee_id": team["boss"].id},
        headers=hr,
    )

    user = {
        "email": "new@example.com",
        "password": "Parol12345!",
        "role": "employee",
        "employee_id": employee["id"],
        "is_active": False,
    }
    response = await client.post("/users", json=user, headers=hr)
    assert response.status_code == 201, response.text
    user_id = response.json()["id"]
    detail = (await client.get(url, headers=hr)).json()
    assert detail["steps"][0]["assignee"]["id"] == team["hr"].id  # hisob hali yopiq
    response = await client.patch(f"/users/{user_id}", json={"is_active": True}, headers=hr)
    assert response.status_code == 200, response.text
    detail = (await client.get(url, headers=hr)).json()
    assert [s["assignee"]["id"] for s in detail["steps"]] == [
        *(user_id, user_id, team["boss"].id, team["hr"].id)
    ]
    rows = (await client.get(f"/courses/{course['id']}/enrollments", headers=hr)).json()
    assert [r["user"]["id"] for r in rows] == [user_id]

    # Karta o'chirilsa — jarayon ham to'xtaydi
    assert (await client.delete(f"/employees/{employee['id']}", headers=hr)).status_code == 204
    [row] = (await client.get("/onboarding/processes", headers=hr)).json()
    assert row["status"] == "cancelled"


async def test_dismissal_cancels_onboarding_and_skips_closed_account(
    client: AsyncClient, session: AsyncSession
):
    team = await _team(session)
    hr = await login(client, "hr@example.com")
    ids = {}
    for kind in ("onboarding", "offboarding"):
        template = {
            "kind": kind,
            "name": kind,
            "auto_start": kind == "offboarding",
            "steps": [{"title": "Topshirish", "assignee_kind": "employee"}],
        }
        response = await client.post("/onboarding/templates", json=template, headers=hr)
        ids[kind] = response.json()["id"]
    seller_id = await _employee(session, "Seller")
    start = {
        "template_id": ids["onboarding"],
        "employee_id": seller_id,
        "start_date": TODAY.isoformat(),
    }
    assert (await client.post("/onboarding/processes", json=start, headers=hr)).status_code == 201
    await client.patch(
        f"/employees/{seller_id}", json={"employment_status": "dismissed"}, headers=hr
    )
    rows = {p["kind"]: p for p in (await client.get("/onboarding/processes", headers=hr)).json()}
    assert rows["onboarding"]["status"] == "cancelled"
    assert rows["offboarding"]["status"] == "active"
    detail = await client.get(f"/onboarding/processes/{rows['offboarding']['id']}", headers=hr)
    # Xodimning hisobi yopildi — bosqich bajarib bo'lmaydigan odamda qolmaydi
    assert detail.json()["steps"][0]["assignee"]["id"] == team["hr"].id


async def test_course_changes_do_not_strand_students(client: AsyncClient, session: AsyncSession):
    team = await _team(session)
    hr = await login(client, "hr@example.com")
    seller = await login(client, "seller@example.com")
    test = await _assessment(client, hr)
    course = await _course(client, hr, is_open=True, assessment_id=test["id"])
    url = f"/courses/{course['id']}"
    first = course["lessons"][0]["id"]
    await client.post(f"{url}/enroll", headers=seller)
    await client.post(f"{url}/lessons/{first}/complete", headers=seller)

    # Yakuniy testni kursdan uzmasdan arxivlab ham, o'chirib ham bo'lmaydi
    test_url = f"/assessments/{test['id']}"
    archived = await client.patch(test_url, json={"status": "archived"}, headers=hr)
    assert archived.json()["detail"]["code"] == "assessment.used_by_course"
    deleted = await client.delete(test_url, headers=hr)
    assert deleted.json()["detail"]["code"] == "assessment.used_by_course"
    draft = (await client.post("/assessments", json={"title": "Q"}, headers=hr)).json()
    data = {"title": "X", "is_open": True, "lessons": [{"id": first, "title": "Bir"}]}
    bad = await client.put(url, json={**data, "assessment_id": draft["id"]}, headers=hr)
    assert bad.json()["detail"]["code"] == "course.test_not_published"

    # Qolgan dars olib tashlandi: test tayinlanadi; test ham olib tashlansa — kurs yakunlanadi
    await client.put(url, json={**data, "assessment_id": test["id"]}, headers=hr)
    detail = (await client.get(url, headers=seller)).json()
    assert detail["test_pending"] and not detail["completed_at"]
    assert "course_test" in await _notifications(session, team["seller"])
    await client.put(url, json=data, headers=hr)
    assert (await client.get(url, headers=seller)).json()["completed_at"]
