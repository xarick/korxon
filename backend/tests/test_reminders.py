"""Kunlik eslatmalar: kimga nima boradi va takrorlanmasligi."""

from datetime import UTC, date, datetime, time, timedelta

from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Role
from app.modules.courses.models import Course, CourseEnrollment, CourseStatus
from app.modules.documents.models import (
    Document,
    DocumentKind,
    DocumentRecipient,
    DocumentStatus,
)
from app.modules.employees.enums import EmploymentStatus
from app.modules.employees.models import Employee
from app.modules.notifications.models import Notification
from app.modules.onboarding.models import OnboardingProcess, OnboardingStep, ProcessKind
from app.modules.organization.models import Organization
from app.modules.reminders.service import run_daily
from app.modules.requests.models import EmployeeRequest
from app.modules.tasks.models import Task, TaskStatus
from app.modules.warehouse.models import WarehouseProduct
from tests.conftest import create_user, login
from tests.test_requests import _team

TODAY = date.today()


def _at(day: date, hour: int = 7) -> datetime:
    """Toshkent vaqti UTC+5: 07:00 UTC — 12:00."""
    return datetime.combine(day, time(hour), UTC)


async def _messages(session: AsyncSession, user_id: int, kind: str) -> list[str]:
    rows = await session.scalars(
        select(Notification.message)
        .where(Notification.user_id == user_id, Notification.type == kind)
        .order_by(Notification.id)
    )
    return list(rows)


async def test_task_deadlines(session: AsyncSession):
    team = await _team(session)
    boss, seller = team["boss"].id, team["seller"].id

    def task(title: str, due: date, **extra) -> Task:
        return Task(title=title, due_date=due, creator_id=boss, assignee_id=seller, **extra)

    session.add_all(
        [
            task("Ertangi", TODAY + timedelta(days=1)),
            task("Kechikkan {x}", TODAY - timedelta(days=1)),
            task("Bitgan", TODAY, status=TaskStatus.DONE),
            task("Uzoq", TODAY + timedelta(days=9)),
        ]
    )
    await session.commit()
    assert await run_daily(_at(TODAY, 1)) == 0  # mahalliy 06:00 — hali erta
    assert await run_daily(_at(TODAY)) == 2
    assert await run_daily(_at(TODAY, 8)) == 0  # kuniga bir marta
    [mine] = await _messages(session, seller, "task_deadlines")
    assert "Ertangi" in mine and "Kechikkan {x}" in mine
    assert "Bitgan" not in mine and "Uzoq" not in mine
    # Yaratuvchiga faqat muddati o'tgani, ijrochi ismi bilan
    [creator] = await _messages(session, boss, "task_deadlines")
    assert "Kechikkan" in creator and "Ertangi" not in creator and "Test employee" in creator
    # Ertasi kuni: «bugun» bosqichi yangi, kechikkani takrorlanmaydi
    await run_daily(_at(TODAY + timedelta(days=1)))
    messages = await _messages(session, seller, "task_deadlines")
    assert len(messages) == 2 and "Kechikkan" not in messages[1]


async def test_employee_dates_go_to_hr(session: AsyncSession):
    hr = await create_user(session, Role.ADMIN)
    root = await create_user(session, Role.SUPER_ADMIN)
    session.add_all(
        [
            Employee(
                last_name="Yaqin", first_name="A", contract_end_date=TODAY + timedelta(days=20)
            ),
            Employee(
                last_name="Doimiy", first_name="B", probation_end_date=TODAY + timedelta(days=3)
            ),
            Employee(
                last_name="Ketgan",
                first_name="C",
                contract_end_date=TODAY,
                employment_status=EmploymentStatus.DISMISSED,
            ),
        ]
    )
    await session.commit()
    await run_daily(_at(TODAY))
    [text] = await _messages(session, hr.id, "employee_dates")
    assert "Yaqin" in text and "Doimiy" not in text and "Ketgan" not in text
    assert await _messages(session, root.id, "employee_dates") == []
    await run_daily(_at(TODAY + timedelta(days=1)))  # shu bosqich ichida takrorlanmaydi
    assert len(await _messages(session, hr.id, "employee_dates")) == 1
    await run_daily(_at(TODAY + timedelta(days=13)))  # 7 kun qoldi
    assert len(await _messages(session, hr.id, "employee_dates")) == 2


async def test_waiting_request_and_birthday(client: AsyncClient, session: AsyncSession):
    team = await _team(session)
    seller = await login(client, "seller@example.com")
    await client.post("/requests", json={"type": "other", "reason": "Kerak"}, headers=seller)
    await session.execute(update(EmployeeRequest).values(created_at=_at(TODAY - timedelta(days=2))))
    await session.execute(
        update(Employee)
        .where(Employee.last_name == "Seller")
        .values(birth_date=TODAY.replace(year=2000))
    )
    await session.commit()
    await run_daily(_at(TODAY))
    [text] = await _messages(session, team["boss"].id, "requests_waiting")
    assert "Test employee" in text
    assert await _messages(session, team["hr"].id, "requests_waiting") == []
    assert len(await _messages(session, team["seller2"].id, "birthday_today")) == 1
    assert await _messages(session, team["seller"].id, "birthday_today") == []
    assert await _messages(session, team["coder"].id, "birthday_today") == []


async def test_reminder_settings(client: AsyncClient, session: AsyncSession, admin_headers):
    session.add(Organization(id=1, name_uz="Test"))
    user = await create_user(session)
    session.add(Task(title="A", due_date=TODAY, assignee_id=user.id))
    await session.commit()
    default = (await client.get("/reminders/settings", headers=admin_headers)).json()
    assert default == {"enabled": True, "hour": 9}
    off = {"enabled": False, "hour": 8}
    saved = await client.put("/reminders/settings", json=off, headers=admin_headers)
    assert saved.status_code == 200
    assert await run_daily(_at(TODAY)) == 0
    assert await _messages(session, user.id, "task_deadlines") == []
    headers = await login(client, "employee@example.com")
    assert (await client.get("/reminders/settings", headers=headers)).status_code == 403


async def test_new_module_reminders(session: AsyncSession):
    """Tanishilmagan hujjat, bugungi bosqich, kurs muddati va tugayotgan mahsulot."""
    team = await _team(session)
    seller = team["seller"]
    employee = await session.scalar(select(Employee).where(Employee.last_name == "Coder"))
    monday = TODAY + timedelta(days=7 - TODAY.weekday())
    document = Document(
        kind=DocumentKind.ORDER,
        status=DocumentStatus.ISSUED,
        title="Buyruq",
        number="B-1",
        doc_date=TODAY,
        requires_ack=True,
        audience_all=False,
        issued_at=_at(monday - timedelta(days=1)),
    )
    process = OnboardingProcess(
        kind=ProcessKind.ONBOARDING,
        name="Reja",
        employee_id=employee.id,
        start_date=monday,
        steps=[
            OnboardingStep(position=0, title="Bugun", assignee_id=seller.id, due_date=monday),
            OnboardingStep(
                position=1,
                title="Keyin",
                assignee_id=seller.id,
                due_date=monday + timedelta(days=9),
            ),
        ],
    )
    course = Course(title="Kurs", status=CourseStatus.PUBLISHED)
    product = WarehouseProduct(name="Qog'oz", sku="1", min_quantity=5)
    session.add_all([document, process, course, product])
    await session.flush()
    session.add_all(
        [
            DocumentRecipient(document_id=document.id, user_id=seller.id),
            CourseEnrollment(course_id=course.id, user_id=seller.id, due_date=monday),
        ]
    )
    await session.commit()
    await run_daily(_at(monday))
    assert await _messages(session, seller.id, "documents_waiting") == ["• Buyruq (№ B-1)"]
    [steps] = await _messages(session, seller.id, "onboarding_steps")
    assert "Bugun" in steps and "Keyin" not in steps
    assert len(await _messages(session, seller.id, "course_due")) == 1
    [stock] = await _messages(session, team["hr"].id, "stock_low_digest")
    assert "Qog'oz — 0 dona" in stock
