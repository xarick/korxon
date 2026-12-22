"""Arizalar: tasdiqlanganini bekor qilish, o'rinbosar, shaxsiy ta'til hisobi."""

from datetime import date, timedelta

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.employees.models import Employee
from app.modules.requests.models import EmployeeRequest, RequestStatus, RequestType
from tests.conftest import login
from tests.test_requests import NEXT_YEAR, _days, _decide, _notifications, _team


async def _approved(client, seller, boss, hr) -> int:
    body = {"type": "vacation", **_days(date(NEXT_YEAR, 7, 1), 10)}
    request_id = (await client.post("/requests", json=body, headers=seller)).json()["id"]
    await _decide(client, boss, request_id)
    assert (await _decide(client, hr, request_id)).json()["status"] == "approved"
    return request_id


async def test_cancel_approved_vacation(client: AsyncClient, session: AsyncSession):
    team = await _team(session)
    seller, boss, hr, coder = [
        await login(client, f"{n}@example.com") for n in ("seller", "boss", "hr", "coder")
    ]
    balance_url = f"/requests/balance?year={NEXT_YEAR}"

    # Egasi boshlanishidan oldin bekor qiladi: kunlar qaytadi, tasdiqlaganlarga xabar boradi
    first = await _approved(client, seller, boss, hr)
    assert (await client.post(f"/requests/{first}/cancel", headers=coder)).status_code == 404
    assert (await client.post(f"/requests/{first}/cancel", headers=boss)).status_code == 403
    cancelled = await client.post(f"/requests/{first}/cancel", headers=seller)
    assert cancelled.status_code == 200 and cancelled.json()["status"] == "cancelled"
    assert (await client.get(balance_url, headers=seller)).json()["remaining"] == 21
    assert "request_cancelled" in await _notifications(session, team["boss"])

    # HR faqat sababi bilan
    second = await _approved(client, seller, boss, hr)
    assert (await client.post(f"/requests/{second}/cancel", headers=hr)).status_code == 400
    by_hr = await client.post(f"/requests/{second}/cancel", json={"reason": "Ish ko'p"}, headers=hr)
    assert by_hr.status_code == 200, by_hr.text
    assert by_hr.json()["cancel_reason"] == "Ish ko'p"
    assert by_hr.json()["cancelled_by"]["id"] == team["hr"].id
    assert "request_cancelled" in await _notifications(session, team["seller"])
    assert (
        await client.post(f"/requests/{second}/cancel", json={"reason": "x"}, headers=hr)
    ).status_code == 400


async def test_started_vacation_is_cancelled_only_by_hr(client: AsyncClient, session: AsyncSession):
    team = await _team(session)
    today = date.today()
    req = EmployeeRequest(
        type=RequestType.VACATION,
        status=RequestStatus.APPROVED,
        requester_id=team["seller"].id,
        start_date=today - timedelta(days=2),
        end_date=today + timedelta(days=5),
        days=8,
    )
    session.add(req)
    await session.commit()
    seller = await login(client, "seller@example.com")
    assert (await client.post(f"/requests/{req.id}/cancel", headers=seller)).status_code == 400
    hr = await login(client, "hr@example.com")
    ok = await client.post(f"/requests/{req.id}/cancel", json={"reason": "Chaqirildi"}, headers=hr)
    assert ok.status_code == 200


async def test_deputy_decides_manager_stage_only(client: AsyncClient, session: AsyncSession):
    team = await _team(session)
    seller, boss, coder = [
        await login(client, f"{n}@example.com") for n in ("seller", "boss", "coder")
    ]
    today = date.today()
    period = {
        "start_date": (today - timedelta(days=1)).isoformat(),
        "end_date": (today + timedelta(days=3)).isoformat(),
    }
    self_deputy = {"deputy_id": team["boss"].id, **period}
    assert (
        await client.post("/requests/delegations", json=self_deputy, headers=boss)
    ).status_code == 400
    created = await client.post(
        "/requests/delegations", json={"deputy_id": team["coder"].id, **period}, headers=boss
    )
    assert created.status_code == 204, created.text
    assert await _notifications(session, team["coder"]) == ["delegation_created"]

    body = {"type": "vacation", **_days(date(NEXT_YEAR, 7, 1), 5)}
    request_id = (await client.post("/requests", json=body, headers=seller)).json()["id"]
    assert "request_pending" in await _notifications(session, team["coder"])
    awaiting = (await client.get("/requests?scope=approvals", headers=coder)).json()
    assert [r["id"] for r in awaiting["items"]] == [request_id]
    decided = await _decide(client, coder, request_id)
    assert decided.status_code == 200
    assert decided.json()["approvals"][0]["decided_by"]["id"] == team["coder"].id
    # HR bosqichi o'rinbosarga o'tmaydi
    assert (await _decide(client, coder, request_id)).status_code == 403

    # O'rinbosar o'z arizasini o'zi tasdiqlay olmaydi
    delegations = (await client.get("/requests/delegations", headers=coder)).json()
    url = f"/requests/delegations/{delegations[0]['id']}"
    assert (await client.delete(url, headers=coder)).status_code == 404
    assert (await client.delete(url, headers=boss)).status_code == 204
    body = {"type": "remote", **_days(date(NEXT_YEAR, 8, 1), 1)}
    second = (await client.post("/requests", json=body, headers=seller)).json()["id"]
    assert (await _decide(client, coder, second)).status_code == 404


async def test_deputy_cannot_approve_own_request(client: AsyncClient, session: AsyncSession):
    team = await _team(session)
    boss, seller = [await login(client, f"{n}@example.com") for n in ("boss", "seller")]
    today = date.today().isoformat()
    data = {"deputy_id": team["seller"].id, "start_date": today, "end_date": today}
    await client.post("/requests/delegations", json=data, headers=boss)
    body = {"type": "remote", **_days(date(NEXT_YEAR, 8, 1), 1)}
    request_id = (await client.post("/requests", json=body, headers=seller)).json()["id"]
    assert (await _decide(client, seller, request_id)).status_code == 403


async def test_personal_vacation_balance(client: AsyncClient, session: AsyncSession):
    team = await _team(session)
    seller, hr = [await login(client, f"{n}@example.com") for n in ("seller", "hr")]
    seller_id = team["seller"].id
    employee_id = await session.scalar(select(Employee.id).where(Employee.user_id == seller_id))
    url = f"/requests/balance/{employee_id}"
    data = {"year": NEXT_YEAR, "vacation_days": 30, "carried": 5, "note": "Qoldiq"}
    assert (await client.put(url, json=data, headers=seller)).status_code == 403
    saved = await client.put(url, json=data, headers=hr)
    assert saved.status_code == 200, saved.text
    assert saved.json()["entitled"] == 35 and saved.json()["note"] == "Qoldiq"
    assert saved.json()["previous_remaining"] == 30
    mine = (await client.get(f"/requests/balance?year={NEXT_YEAR}", headers=seller)).json()
    assert (mine["base"], mine["carried"], mine["remaining"]) == (30, 5, 35)
    body = {"type": "vacation", **_days(date(NEXT_YEAR, 7, 1), 34)}
    assert (await client.post("/requests", json=body, headers=seller)).status_code == 201
    # Qayta saqlash yozuvni ikkilantirmaydi; norma umumiyga qaytadi
    data = {"year": NEXT_YEAR, "vacation_days": None, "carried": 0}
    again = (await client.put(url, json=data, headers=hr)).json()
    assert again["entitled"] == 21 and again["remaining"] == 0
