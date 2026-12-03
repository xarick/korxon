"""Davomat va ishlab chiqarish kalendari: belgilash, tarmoq cheklovi, tabel, ta'til kunlari."""

import io
from datetime import date, timedelta

from httpx import AsyncClient
from openpyxl import load_workbook
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Role
from app.modules.attendance.calendar import WorkCalendar, load_rules
from app.modules.employees.models import Employee
from app.modules.organization.models import Department, Organization
from tests.conftest import create_user, login

LAST_YEAR = date.today().year - 1
NEXT_YEAR = date.today().year + 1


def _first_weekday(year: int, month: int, weekday: int) -> date:
    day = date(year, month, 1)
    while day.weekday() != weekday:
        day += timedelta(days=1)
    return day


async def _staff(session: AsyncSession) -> dict:
    sales, it = Department(name_uz="Savdo"), Department(name_uz="IT")
    session.add_all([sales, it, Organization(id=1, name_uz="Test MChJ", work_week="5/2")])
    await session.flush()
    boss = Employee(last_name="Boss", first_name="A", department_id=sales.id)
    seller = Employee(last_name="Seller", first_name="B", department_id=sales.id)
    coder = Employee(last_name="Coder", first_name="C", department_id=it.id)
    session.add_all([boss, seller, coder])
    await session.flush()
    sales.head_employee_id = boss.id
    await session.commit()
    await create_user(session, Role.MANAGER, "boss@example.com", boss)
    await create_user(session, Role.EMPLOYEE, "seller@example.com", seller)
    await create_user(session, Role.EMPLOYEE, "coder@example.com", coder)
    return {"seller": seller.id, "coder": coder.id, "boss": boss.id}


async def test_check_in_out_and_network(
    client: AsyncClient, session: AsyncSession, admin_headers: dict[str, str]
):
    await _staff(session)
    seller = await login(client, "seller@example.com")

    today = (await client.get("/attendance/today", headers=seller)).json()
    assert today["has_employee"] is True and today["can_check_in"] is True

    # Ketishni kelishdan oldin belgilab bo'lmaydi
    assert (await client.post("/attendance/check-out", headers=seller)).status_code == 400
    came = await client.post("/attendance/check-in", headers=seller)
    assert came.status_code == 200, came.text
    assert came.json()["record"]["in_source"] == "web"
    assert came.json()["can_check_in"] is False
    again = await client.post("/attendance/check-in", headers=seller)
    assert again.json()["detail"]["code"] == "attendance.already_in"
    left = await client.post("/attendance/check-out", headers=seller)
    assert left.json()["record"]["check_out_at"] is not None

    # Xodim kartochkasiz admin belgilay olmaydi
    no_card = await client.post("/attendance/check-in", headers=admin_headers)
    assert no_card.json()["detail"]["code"] == "attendance.no_employee"

    # Faqat ofis tarmog'idan: test mijozi 127.0.0.1 dan keladi
    rules = (await client.get("/attendance/rules", headers=admin_headers)).json()
    saved = await client.put(
        "/attendance/rules",
        json={**rules, "attendance_networks": ["10.0.0.0/8"]},
        headers=admin_headers,
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["attendance_networks"] == ["10.0.0.0/8"]
    coder = await login(client, "coder@example.com")
    assert (await client.get("/attendance/today", headers=coder)).json()["web_allowed"] is False
    blocked = await client.post("/attendance/check-in", headers=coder)
    assert blocked.status_code == 403
    assert blocked.json()["detail"]["code"] == "attendance.network"

    # Oddiy xodim ish tartibini o'zgartira olmaydi
    denied = await client.put("/attendance/rules", json=rules, headers=coder)
    assert denied.status_code == 403


async def test_timesheet_scope_edit_and_export(
    client: AsyncClient, session: AsyncSession, admin_headers: dict[str, str]
):
    ids = await _staff(session)
    monday = _first_weekday(LAST_YEAR, 11, 0)
    tuesday = monday + timedelta(days=1)

    # HR qo'lda kiritadi: 09:30 da kelgan (kechikish 30 daq.), 18:00 da ketgan
    edit = await client.put(
        "/attendance/records",
        json={
            "employee_id": ids["seller"],
            "date": monday.isoformat(),
            "check_in": "09:30",
            "check_out": "18:00",
        },
        headers=admin_headers,
    )
    assert edit.status_code == 204, edit.text
    bad = await client.put(
        "/attendance/records",
        json={"employee_id": ids["seller"], "date": monday.isoformat(), "check_out": "18:00"},
        headers=admin_headers,
    )
    assert bad.json()["detail"]["code"] == "attendance.out_without_in"

    sheet = await client.get(
        "/attendance/timesheet", params={"year": LAST_YEAR, "month": 11}, headers=admin_headers
    )
    assert sheet.status_code == 200, sheet.text
    data = sheet.json()
    assert data["can_edit"] is True
    row = next(r for r in data["rows"] if r["employee"]["id"] == ids["seller"])
    cells = {c["date"]: c for c in row["cells"]}
    assert cells[monday.isoformat()]["status"] == "present"
    assert cells[monday.isoformat()]["late_minutes"] == 30
    assert cells[monday.isoformat()]["hours"] == 8.5
    assert cells[tuesday.isoformat()]["status"] == "absent"
    assert cells[(monday - timedelta(days=1)).isoformat()]["status"] in ("weekend", "none")
    assert row["totals"]["worked_days"] == 1 and row["totals"]["late"] == 1
    # Hisobi yo'q va yozuvi bo'lmagan xodim (Boss emas — unda hisob bor) sababsiz hisoblanmaydi
    session.add(Employee(last_name="Worker", first_name="D"))
    await session.commit()
    sheet = await client.get(
        "/attendance/timesheet", params={"year": LAST_YEAR, "month": 11}, headers=admin_headers
    )
    worker = next(r for r in sheet.json()["rows"] if r["employee"]["full_name"] == "Worker D")
    assert worker["totals"]["absent"] == 0
    # Davomat yuritilishidan oldingi oy — hech kim sababsiz emas
    october = await client.get(
        "/attendance/timesheet", params={"year": LAST_YEAR, "month": 10}, headers=admin_headers
    )
    assert all(r["totals"]["absent"] == 0 for r in october.json()["rows"])

    # O'zgarishsiz qayta saqlash jurnalga yozilmaydi va asl manba saqlanadi
    from app.modules.audit.models import AuditLog

    logs_before = await session.scalar(select(func.count()).select_from(AuditLog))
    same = await client.put(
        "/attendance/records",
        json={
            "employee_id": ids["seller"],
            "date": monday.isoformat(),
            "check_in": "09:30",
            "check_out": "18:00",
        },
        headers=admin_headers,
    )
    assert same.status_code == 204
    assert await session.scalar(select(func.count()).select_from(AuditLog)) == logs_before

    # Bo'lim boshlig'i faqat o'z bo'limini ko'radi, tahrirlay olmaydi; xodim — umuman yo'q
    boss = await login(client, "boss@example.com")
    team = await client.get(
        "/attendance/timesheet", params={"year": LAST_YEAR, "month": 11}, headers=boss
    )
    assert {r["employee"]["id"] for r in team.json()["rows"]} == {ids["boss"], ids["seller"]}
    assert team.json()["can_edit"] is False
    seller = await login(client, "seller@example.com")
    assert (
        await client.get(
            "/attendance/timesheet", params={"year": LAST_YEAR, "month": 11}, headers=seller
        )
    ).status_code == 403
    assert (
        await client.put(
            "/attendance/records",
            json={"employee_id": ids["seller"], "date": monday.isoformat(), "check_in": "09:00"},
            headers=boss,
        )
    ).status_code == 403

    exported = await client.get(
        "/attendance/timesheet/export",
        params={"year": LAST_YEAR, "month": 11},
        headers=admin_headers,
    )
    assert exported.status_code == 200
    sheet_xlsx = load_workbook(io.BytesIO(exported.content)).active
    names = [sheet_xlsx.cell(row=r, column=2).value for r in range(5, 8)]
    assert "Seller B" in names

    # Xodim o'z oyini ko'radi
    mine = await client.get(
        "/attendance/my", params={"year": LAST_YEAR, "month": 11}, headers=seller
    )
    assert {c["date"]: c["status"] for c in mine.json()}[monday.isoformat()] == "present"


async def test_holidays_excluded_from_vacation(
    client: AsyncClient, session: AsyncSession, admin_headers: dict[str, str]
):
    await _staff(session)
    filled = await client.post(f"/attendance/calendar/{NEXT_YEAR}/fill", headers=admin_headers)
    assert filled.json()["added"] == 7
    again = await client.post(f"/attendance/calendar/{NEXT_YEAR}/fill", headers=admin_headers)
    assert again.json()["added"] == 0

    # 20-22 mart: 21-mart — Navro'z, ta'til 2 kun
    count = await client.get(
        "/attendance/calendar/count",
        params={"start": f"{NEXT_YEAR}-03-20", "end": f"{NEXT_YEAR}-03-22"},
        headers=admin_headers,
    )
    assert count.json()["leave_days"] == 2
    seller = await login(client, "seller@example.com")
    created = await client.post(
        "/requests",
        json={
            "type": "vacation",
            "start_date": f"{NEXT_YEAR}-03-20",
            "end_date": f"{NEXT_YEAR}-03-22",
        },
        headers=seller,
    )
    assert created.status_code == 201, created.text
    assert created.json()["days"] == 2
    only_holiday = await client.post(
        "/requests",
        json={
            "type": "unpaid_leave",
            "start_date": f"{NEXT_YEAR}-01-01",
            "end_date": f"{NEXT_YEAR}-01-01",
        },
        headers=seller,
    )
    assert only_holiday.json()["detail"]["code"] == "request.only_holidays"

    # Ko'chirilgan ish kuni (shanba) ish kuni hisoblanadi
    saturday = _first_weekday(NEXT_YEAR, 6, 5)
    saved = await client.put(
        "/attendance/calendar/days",
        json={"date": saturday.isoformat(), "kind": "workday", "name_uz": "Ko'chirilgan"},
        headers=admin_headers,
    )
    assert saved.status_code == 200, saved.text
    rules = await load_rules(session)
    cal = await WorkCalendar.load(session, saturday, saturday, rules)
    assert cal.is_workday(saturday)
    year = (
        await client.get("/attendance/calendar", params={"year": NEXT_YEAR}, headers=seller)
    ).json()
    assert len(year["days"]) == 8 and year["weekend"] == [5, 6]
    assert (
        await client.delete(f"/attendance/calendar/days/{saturday}", headers=seller)
    ).status_code == 403
    assert (
        await client.delete(f"/attendance/calendar/days/{saturday}", headers=admin_headers)
    ).status_code == 204


async def test_night_shift_check_out(client: AsyncClient, session: AsyncSession, monkeypatch):
    """Kecha 22:00 da kelib, bugun 06:00 da ketgan xodim: ketish kechagi yozuvga tushadi."""
    from datetime import datetime, time

    from app.modules.attendance import service
    from app.modules.attendance.models import Attendance, AttendanceSource

    ids = await _staff(session)
    rules = await load_rules(session)
    today = datetime.now(rules.tz).date()
    yesterday = today - timedelta(days=1)
    morning = datetime.combine(today, time(6, 0), tzinfo=rules.tz)
    monkeypatch.setattr(service, "utcnow", lambda: morning)
    session.add(
        Attendance(
            employee_id=ids["seller"],
            date=yesterday,
            check_in_at=datetime.combine(yesterday, time(22, 0), tzinfo=rules.tz),
            in_source=AttendanceSource.WEB,
        )
    )
    await session.commit()
    seller = await login(client, "seller@example.com")
    status = (await client.get("/attendance/today", headers=seller)).json()
    assert status["can_check_out"] is True and status["can_check_in"] is True
    assert status["record"]["date"] == yesterday.isoformat()
    left = await client.post("/attendance/check-out", headers=seller)
    assert left.status_code == 200, left.text
    # Smena yopildi: karta yana «Keldim» holatiga qaytadi, soatlar kechagi yozuvda
    assert left.json()["record"] is None and left.json()["can_check_in"] is True
    record = await session.scalar(
        select(Attendance)
        .where(Attendance.employee_id == ids["seller"], Attendance.date == yesterday)
        .execution_options(populate_existing=True)
    )
    assert record is not None and service.hours(record) == 8.0
    # Endi bugun yangi kelish belgilanadi, kechagi yozuvga tegmaydi
    came = await client.post("/attendance/check-in", headers=seller)
    assert came.json()["record"]["date"] == today.isoformat()


class _FakeMessage:
    """Bot handler'lari uchun: faqat `chat.id`, `from_user` va `answer` kerak."""

    def __init__(self, chat_id: int) -> None:
        self.chat = type("Chat", (), {"id": chat_id})()
        self.from_user = None
        self.answers: list[str] = []

    async def answer(self, text: str) -> None:
        self.answers.append(text)


async def test_telegram_in_out(client: AsyncClient, session: AsyncSession, admin_headers):
    from app.bot.__main__ import _attendance
    from app.modules.users.models import User

    await _staff(session)
    seller = await session.scalar(select(User).where(User.email == "seller@example.com"))
    assert seller is not None
    seller.telegram_chat_id = 555
    await session.commit()

    stranger = _FakeMessage(999)
    await _attendance(stranger, arrive=True)  # type: ignore[arg-type]
    assert "ulanmagan" in stranger.answers[0]

    message = _FakeMessage(555)
    await _attendance(message, arrive=False)  # type: ignore[arg-type]
    await _attendance(message, arrive=True)  # type: ignore[arg-type]
    await _attendance(message, arrive=True)  # type: ignore[arg-type]
    await _attendance(message, arrive=False)  # type: ignore[arg-type]
    assert message.answers[0].startswith("Bajarilmadi")
    assert message.answers[1].startswith("✅")
    assert "allaqachon" in message.answers[2]
    assert message.answers[3].startswith("👋")
    seller_h = await login(client, "seller@example.com")
    today = (await client.get("/attendance/today", headers=seller_h)).json()
    assert today["record"]["in_source"] == "telegram"

    # Admin Telegram orqali belgilashni o'chirsa
    rules = (await client.get("/attendance/rules", headers=admin_headers)).json()
    await client.put(
        "/attendance/rules", json={**rules, "attendance_telegram": False}, headers=admin_headers
    )
    await _attendance(message, arrive=False)  # type: ignore[arg-type]
    assert "o'chirilgan" in message.answers[4]
