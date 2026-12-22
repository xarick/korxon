"""Arizalar: bosqichma-bosqich tasdiqlash, kim ko'radi va hal qiladi, ta'til qoldig'i, kalendar."""

from datetime import date, timedelta

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Perm, Role
from app.modules.access.models import Effect, UserPermission
from app.modules.access.service import users_with_permission
from app.modules.employees.models import Employee
from app.modules.notifications.models import Notification
from app.modules.organization.models import Department
from app.modules.users.models import User
from tests.conftest import create_user, login

NEXT_YEAR = date.today().year + 1


def _days(start: date, count: int) -> dict[str, str]:
    return {
        "start_date": start.isoformat(),
        "end_date": (start + timedelta(days=count - 1)).isoformat(),
    }


async def _team(session: AsyncSession) -> dict[str, User]:
    """Savdo: boshliq va ikki sotuvchi; IT: dasturchi; HR (admin) va direktor."""
    sales = Department(name_uz="Savdo")
    it = Department(name_uz="IT")
    session.add_all([sales, it])
    await session.flush()
    boss = Employee(last_name="Boss", first_name="A", department_id=sales.id)
    seller = Employee(last_name="Seller", first_name="B", department_id=sales.id)
    seller2 = Employee(last_name="Seller2", first_name="D", department_id=sales.id)
    coder = Employee(last_name="Coder", first_name="C", department_id=it.id)
    session.add_all([boss, seller, seller2, coder])
    await session.flush()
    sales.head_employee_id = boss.id
    await session.commit()
    return {
        "boss": await create_user(session, Role.MANAGER, "boss@example.com", boss),
        "seller": await create_user(session, Role.EMPLOYEE, "seller@example.com", seller),
        "seller2": await create_user(session, Role.EMPLOYEE, "seller2@example.com", seller2),
        "coder": await create_user(session, Role.EMPLOYEE, "coder@example.com", coder),
        "hr": await create_user(session, Role.ADMIN, "hr@example.com"),
        "director": await create_user(session, Role.DIRECTOR, "director@example.com"),
    }


async def _notifications(session: AsyncSession, user: User) -> list[str]:
    rows = await session.scalars(
        select(Notification.type).where(Notification.user_id == user.id).order_by(Notification.id)
    )
    return list(rows)


async def _decide(client, headers, request_id, approve=True, comment=None):
    return await client.post(
        f"/requests/{request_id}/decision",
        json={"approve": approve, "comment": comment},
        headers=headers,
    )


async def test_vacation_goes_through_manager_then_hr(client: AsyncClient, session: AsyncSession):
    team = await _team(session)
    seller = await login(client, "seller@example.com")
    response = await client.post(
        "/requests",
        json={"type": "vacation", "reason": "Dam olish", **_days(date(NEXT_YEAR, 7, 1), 10)},
        headers=seller,
    )
    assert response.status_code == 201, response.text
    body = response.json()
    request_id = body["id"]
    assert body["days"] == 10 and body["status"] == "pending"
    assert body["department"]["name_uz"] == "Savdo"
    assert [(a["stage"], a["status"]) for a in body["approvals"]] == [
        ("manager", "pending"),
        ("hr", "waiting"),
    ]
    assert body["approvals"][0]["approver"]["id"] == team["boss"].id
    assert body["current_stage"] == "manager" and body["can_cancel"] is True
    assert await _notifications(session, team["boss"]) == ["request_pending"]
    assert await _notifications(session, team["hr"]) == []  # navbati hali kelmagan

    # Rahbar menyuda raqamni va «tasdiqlash uchun» ro'yxatida arizani ko'radi
    boss = await login(client, "boss@example.com")
    assert (await client.get("/dashboard/counters", headers=boss)).json()["requests"] == 1
    awaiting = (await client.get("/requests?scope=approvals", headers=boss)).json()
    assert [r["id"] for r in awaiting["items"]] == [request_id]
    assert awaiting["items"][0]["can_decide"] is True

    # Boshqa bo'lim xodimi arizani ko'rmaydi va hal qila olmaydi
    coder = await login(client, "coder@example.com")
    assert (await client.get(f"/requests/{request_id}", headers=coder)).status_code == 404
    assert (await _decide(client, coder, request_id)).status_code == 404

    approved = await _decide(client, boss, request_id, comment="Mayli")
    assert approved.status_code == 200, approved.text
    assert [a["status"] for a in approved.json()["approvals"]] == ["approved", "pending"]
    assert approved.json()["current_stage"] == "hr"
    # Rahbar endi ikkinchi marta hal qila olmaydi (HR bosqichi)
    assert (await _decide(client, boss, request_id)).status_code == 403
    assert "request_pending" in await _notifications(session, team["hr"])
    # HR bosqichi asl egalari bor bo'lsa, super admin bezovta qilinmaydi
    assert "request_pending" in await _notifications(session, team["director"])

    hr = await login(client, "hr@example.com")
    final = await _decide(client, hr, request_id)
    assert final.status_code == 200, final.text
    assert final.json()["status"] == "approved" and final.json()["decided_at"]
    assert final.json()["current_stage"] is None
    assert await _notifications(session, team["seller"]) == ["request_approved"]
    assert (await _decide(client, hr, request_id)).status_code == 400  # allaqachon hal qilingan

    balance = (await client.get(f"/requests/balance?year={NEXT_YEAR}", headers=seller)).json()
    assert balance == {
        "year": NEXT_YEAR,
        "entitled": 21,
        "base": 21,
        "carried": 0,
        "used": 10,
        "pending": 0,
        "remaining": 11,
    }


async def test_reject_needs_comment_and_skips_remaining_steps(
    client: AsyncClient, session: AsyncSession
):
    team = await _team(session)
    seller = await login(client, "seller@example.com")
    created = await client.post(
        "/requests",
        json={"type": "unpaid_leave", **_days(date(NEXT_YEAR, 3, 2), 2)},
        headers=seller,
    )
    request_id = created.json()["id"]
    boss = await login(client, "boss@example.com")
    assert (await _decide(client, boss, request_id, approve=False)).status_code == 400
    rejected = await _decide(client, boss, request_id, approve=False, comment="Hisobot davri")
    assert rejected.status_code == 200
    body = rejected.json()
    assert body["status"] == "rejected"
    assert [a["status"] for a in body["approvals"]] == ["rejected", "skipped"]
    assert body["approvals"][0]["comment"] == "Hisobot davri"
    assert await _notifications(session, team["seller"]) == ["request_rejected"]
    message = await session.scalar(
        select(Notification.message).where(Notification.user_id == team["seller"].id)
    )
    assert message == "Test manager: Hisobot davri"


async def test_money_requests_go_to_finance_and_no_manager_step(
    client: AsyncClient, session: AsyncSession
):
    team = await _team(session)
    hr = await login(client, "hr@example.com")  # xodim emas — rahbari yo'q
    created = await client.post(
        "/requests", json={"type": "expense", "amount": "250000.50", "reason": "Taksi"}, headers=hr
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["amount"] == "250000.50" and body["currency"] == "UZS"
    assert body["start_date"] is None and body["days"] is None
    assert [(a["stage"], a["status"]) for a in body["approvals"]] == [("finance", "pending")]
    # O'z arizasini o'zi tasdiqlay olmaydi, garchi moliya ruxsati bo'lsa ham
    assert (await _decide(client, hr, body["id"])).status_code == 403
    director = await login(client, "director@example.com")
    assert (await _decide(client, director, body["id"])).json()["status"] == "approved"

    # Summasiz xarajat — xato
    seller = await login(client, "seller@example.com")
    missing = await client.post("/requests", json={"type": "advance"}, headers=seller)
    assert missing.json()["detail"]["code"] == "request.amount_required"
    # Oddiy xodim moliya bosqichini hal qila olmaydi
    advance = await client.post(
        "/requests", json={"type": "advance", "amount": 1000000}, headers=seller
    )
    stages = [a["stage"] for a in advance.json()["approvals"]]
    assert stages == ["manager", "finance"]
    coder = await login(client, "coder@example.com")
    assert (await _decide(client, coder, advance.json()["id"])).status_code == 404
    assert team["seller"].id == advance.json()["requester"]["id"]


async def test_validation_overlap_and_vacation_limit(client: AsyncClient, session: AsyncSession):
    await _team(session)
    seller = await login(client, "seller@example.com")
    start = date(NEXT_YEAR, 5, 4)
    bad_period = await client.post(
        "/requests",
        json={"type": "vacation", "start_date": "2027-05-10", "end_date": "2027-05-01"},
        headers=seller,
    )
    assert bad_period.json()["detail"]["code"] == "request.invalid_period"
    no_dates = await client.post("/requests", json={"type": "sick_leave"}, headers=seller)
    assert no_dates.json()["detail"]["code"] == "request.dates_required"
    no_reason = await client.post("/requests", json={"type": "other"}, headers=seller)
    assert no_reason.json()["detail"]["code"] == "request.reason_required"

    first = await client.post(
        "/requests", json={"type": "vacation", **_days(start, 14)}, headers=seller
    )
    assert first.status_code == 201
    overlap = await client.post(
        "/requests",
        json={"type": "business_trip", **_days(start + timedelta(days=13), 3)},
        headers=seller,
    )
    assert overlap.json()["detail"]["code"] == "request.overlap"
    # 14 kun ko'rib chiqilmoqda: yana 8 kun so'rab bo'lmaydi (21 − 14 = 7)
    too_many = await client.post(
        "/requests",
        json={"type": "vacation", **_days(date(NEXT_YEAR, 9, 1), 8)},
        headers=seller,
    )
    assert too_many.json()["detail"]["code"] == "request.vacation_exceeds"
    assert too_many.json()["detail"]["params"]["remaining"] == 7

    # Qaytarib olingan ariza kunlarni bo'shatadi
    cancelled = await client.post(f"/requests/{first.json()['id']}/cancel", headers=seller)
    assert cancelled.json()["status"] == "cancelled"
    assert [a["status"] for a in cancelled.json()["approvals"]] == ["skipped", "skipped"]
    again = await client.post(
        "/requests", json={"type": "vacation", **_days(start, 21)}, headers=seller
    )
    assert again.status_code == 201
    # Boshqa birovning arizasini bekor qilib bo'lmaydi
    coder = await login(client, "coder@example.com")
    assert (
        await client.post(f"/requests/{again.json()['id']}/cancel", headers=coder)
    ).status_code == 404


async def test_hr_can_decide_manager_step_and_sees_all(client: AsyncClient, session: AsyncSession):
    await _team(session)
    seller = await login(client, "seller@example.com")
    created = await client.post(
        "/requests", json={"type": "remote", **_days(date(NEXT_YEAR, 2, 1), 1)}, headers=seller
    )
    hr = await login(client, "hr@example.com")
    everything = (await client.get("/requests?scope=all", headers=hr)).json()
    assert everything["total"] == 1
    # Rahbar yo'q paytda HR uning bosqichini ham hal qiladi, keyin o'z bosqichini
    assert (await _decide(client, hr, created.json()["id"])).json()["current_stage"] == "hr"
    assert (await _decide(client, hr, created.json()["id"])).json()["status"] == "approved"
    # Rahbar o'z bo'limi arizasini «hammasi» ro'yxatida ko'radi (u tasdiqlovchi edi)
    boss = await login(client, "boss@example.com")
    assert (await client.get("/requests?scope=all", headers=boss)).json()["total"] == 1
    assert (await client.get("/dashboard/counters", headers=boss)).json()["requests"] == 0


async def test_calendar_hides_reason_from_colleagues(client: AsyncClient, session: AsyncSession):
    team = await _team(session)
    seller = await login(client, "seller@example.com")
    created = await client.post(
        "/requests", json={"type": "sick_leave", **_days(date(NEXT_YEAR, 4, 10), 3)}, headers=seller
    )
    hr = await login(client, "hr@example.com")
    for _ in range(2):
        await _decide(client, hr, created.json()["id"])
    period = f"start={NEXT_YEAR}-04-01&end={NEXT_YEAR}-04-30"

    own = (await client.get(f"/requests/calendar?{period}", headers=seller)).json()
    assert [(e["user"]["id"], e["type"]) for e in own] == [(team["seller"].id, "sick_leave")]
    colleague = await login(client, "seller2@example.com")
    seen = (await client.get(f"/requests/calendar?{period}", headers=colleague)).json()
    assert [(e["user"]["id"], e["type"]) for e in seen] == [(team["seller"].id, None)]
    boss = await login(client, "boss@example.com")
    assert (await client.get(f"/requests/calendar?{period}", headers=boss)).json()[0]["type"] == (
        "sick_leave"
    )
    other_department = await login(client, "coder@example.com")
    assert (await client.get(f"/requests/calendar?{period}", headers=other_department)).json() == []
    too_wide = await client.get(
        f"/requests/calendar?start={NEXT_YEAR}-01-01&end={NEXT_YEAR}-12-31", headers=hr
    )
    assert too_wide.status_code == 400


async def test_users_with_permission_respects_groups_and_denies(session: AsyncSession):
    team = await _team(session)
    session.add_all(
        [
            UserPermission(
                user_id=team["coder"].id, permission=Perm.REQUESTS_FINANCE, effect=Effect.ALLOW
            ),
            UserPermission(
                user_id=team["director"].id, permission=Perm.REQUESTS_FINANCE, effect=Effect.DENY
            ),
        ]
    )
    await session.commit()
    holders = {u.email for u in await users_with_permission(session, Perm.REQUESTS_FINANCE)}
    assert holders == {"hr@example.com", "coder@example.com"}


def test_telegram_buttons_for_request_notifications():
    from app.modules.notifications.telegram import action_buttons

    assert action_buttons("request:15", "uz") == [
        ("✅ Tasdiqlash", "req:approve:15"),
        ("❌ Rad etish", "req:reject:15"),
    ]
    assert action_buttons(None, "uz") == []
    assert action_buttons("request:abc", "ru") == []
