"""Kunlik avtomatik eslatmalar.

Har kuni belgilangan soatdan keyin (tashkilot vaqti bilan) bir marta ishlaydi:
- vazifa muddati: ertaga, bugun va o'tib ketganda — ijrochiga (o'tganini yaratuvchiga ham);
- shartnoma, sinov muddati va pasport tugashi (30, 7, 1 kun oldin va tugaganda) — HR'ga;
- hal qilinmay turgan arizalar — tasdiqlovchiga (har ikki kunda);
- test, kurs va onboarding bosqichi muddati, tanishilmagan hujjatlar;
- kechikkan murojaatlar, tugab borayotgan mahsulotlar (dushanba);
- bugungi suhbatlar, hamkasblarning tug'ilgan kuni.

Bir odamga tegishli gaplar bitta xabarga yig'iladi. Hammasi bitta tranzaksiyada: xato bo'lsa
hech narsa yuborilmaydi va keyingi tekshiruvda qayta uriniladi.
"""

import asyncio
import logging
from collections import defaultdict
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from pydantic import BaseModel, Field
from sqlalchemy import and_, delete, exists, extract, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core import database
from app.core.database import utcnow
from app.core.exceptions import BadRequest
from app.core.i18n import t
from app.core.modules import Module
from app.core.permissions import Perm, Role
from app.modules.access.service import users_with_permission
from app.modules.assessments.models import (
    Assessment,
    AssessmentStatus,
    Assignment,
    Attempt,
    AttemptStatus,
)
from app.modules.attendance.calendar import load_rules
from app.modules.auth import account
from app.modules.candidates.models import Interview, InterviewResult
from app.modules.courses.models import Course, CourseEnrollment, CourseStatus
from app.modules.documents.models import Document, DocumentRecipient, DocumentStatus
from app.modules.employees.enums import EmploymentStatus
from app.modules.employees.models import Employee
from app.modules.helpdesk import service as helpdesk
from app.modules.helpdesk.models import HelpdeskTicket
from app.modules.notifications import service as notifications
from app.modules.notifications.models import Notification
from app.modules.onboarding.models import OnboardingProcess, OnboardingStep, ProcessStatus
from app.modules.organization.models import Organization
from app.modules.organization.toggles import enabled_modules
from app.modules.reminders.models import ReminderLog
from app.modules.requests import service as requests
from app.modules.requests.models import EmployeeRequest, RequestStatus
from app.modules.tasks.models import Task, TaskStatus
from app.modules.users.models import User
from app.modules.warehouse import service as warehouse

logger = logging.getLogger(__name__)

INTERVAL_SECONDS = 10 * 60
LOCK_ID = 7_061_001  # pg advisory lock: bir nechta jarayon bir vaqtda yubormasin
DEFAULT_HOUR = 9
MAX_LINES = 10
# Tugashiga shuncha kun qolganda eslatiladi
DATE_STAGES = (1, 7, 30)
OVERDUE_DAYS = 7  # bundan eski muddatlar haqida endi yozilmaydi
EXPIRED_DAYS = 30


class ReminderSettings(BaseModel):
    enabled: bool = True
    hour: int = Field(DEFAULT_HOUR, ge=0, le=23)


async def get_settings(session: AsyncSession) -> ReminderSettings:
    raw = await session.scalar(select(Organization.settings).order_by(Organization.id).limit(1))
    raw = raw or {}
    hour = raw.get("reminder_hour")
    return ReminderSettings(
        enabled=raw.get("reminders_enabled", True) is not False,
        hour=hour if isinstance(hour, int) and 0 <= hour <= 23 else DEFAULT_HOUR,
    )


async def save_settings(session: AsyncSession, data: ReminderSettings) -> None:
    org = await session.scalar(select(Organization).order_by(Organization.id).limit(1))
    if org is None:
        raise BadRequest("attendance.no_organization")
    org.settings = {
        **(org.settings or {}),
        "reminders_enabled": data.enabled,
        "reminder_hour": data.hour,
    }


async def _claim(session: AsyncSession, key: str) -> bool:
    """Bu eslatma birinchi marta yuborilayaptimi."""
    result = await session.execute(
        insert(ReminderLog).values(key=key).on_conflict_do_nothing().returning(ReminderLog.key)
    )
    return result.scalar() is not None


@dataclass
class Run:
    """Bitta kunlik ishga tushirish."""

    session: AsyncSession
    now: datetime
    today: date
    day_start: datetime
    sent: list[Notification]

    async def notify(self, user: User, code: str, link: str, **params: object) -> None:
        self.sent += await notifications.notify(self.session, [user], code, link=link, **params)

    async def digest(self, user: User, code: str, link: str, lines: Sequence[str]) -> None:
        """Ko'p qatorli xabar; juda uzun bo'lsa qisqartiriladi."""
        shown = [f"• {line}" for line in lines[:MAX_LINES]]
        if len(lines) > MAX_LINES:
            shown.append(t("reminder.more", user.language, count=len(lines) - MAX_LINES))
        await self.notify(user, code, link, count=len(lines), lines="\n".join(shown))


def _alive():
    return and_(
        Employee.deleted_at.is_(None),
        Employee.employment_status != EmploymentStatus.DISMISSED,
    )


async def _tasks(run: Run) -> None:
    tomorrow = run.today + timedelta(days=1)
    tasks = await run.session.scalars(
        select(Task)
        .options(joinedload(Task.assignee), joinedload(Task.creator))
        .where(
            Task.status != TaskStatus.DONE,
            Task.due_date.between(run.today - timedelta(days=OVERDUE_DAYS), tomorrow),
        )
        .order_by(Task.due_date, Task.id)
    )
    items: dict[int, list[tuple[Task, str]]] = defaultdict(list)
    users: dict[int, User] = {}
    for task in tasks:
        assert task.due_date
        stage = (
            "tomorrow"
            if task.due_date == tomorrow
            else "today"
            if task.due_date == run.today
            else "overdue"
        )
        recipients = {u.id: u for u in (task.assignee or task.creator,) if u}
        if stage == "overdue" and task.creator:
            recipients[task.creator.id] = task.creator
        if not recipients or not await _claim(
            run.session, f"task:{task.id}:{task.due_date}:{stage}"
        ):
            continue
        for user in recipients.values():
            users[user.id] = user
            items[user.id].append((task, stage))
    for user_id, rows in items.items():
        user = users[user_id]
        lines = []
        for task, stage in rows:
            line = f"{task.title} — {t(f'reminder.{stage}', user.language)}"
            if task.assignee and task.assignee.id != user_id:
                line += f" ({task.assignee.full_name})"
            lines.append(line)
        link = f"/tasks?open={rows[0][0].id}" if len(rows) == 1 else "/tasks"
        await run.digest(user, "task_deadlines", link, lines)


async def _employee_dates(run: Run) -> None:
    recipients = await users_with_permission(run.session, Perm.EMPLOYEES_WRITE)
    regular = [u for u in recipients if u.role != Role.SUPER_ADMIN.value]
    recipients = regular or recipients
    fields = (
        ("contract", Employee.contract_end_date, None),
        ("probation", Employee.probation_end_date, EmploymentStatus.PROBATION),
        ("passport", Employee.passport_expiry_date, None),
    )
    found: list[tuple[int, Employee, str, date]] = []
    for kind, column, status in fields:
        stmt = select(Employee, column).where(
            _alive(),
            column.between(
                run.today - timedelta(days=EXPIRED_DAYS),
                run.today + timedelta(days=max(DATE_STAGES)),
            ),
        )
        if status:
            stmt = stmt.where(Employee.employment_status == status)
        for employee, end in (await run.session.execute(stmt.order_by(column))).all():
            left = (end - run.today).days
            stage = "expired" if left < 0 else next(s for s in DATE_STAGES if left <= s)
            if await _claim(run.session, f"employee:{employee.id}:{kind}:{end}:{stage}"):
                found.append((left, employee, kind, end))
    if not found:
        return
    found.sort(key=lambda row: row[0])
    for user in recipients:
        lines = [
            f"{employee.full_name} — {_date_line(kind, end, left, user.language)}"
            for left, employee, kind, end in found
        ]
        link = f"/employees/{found[0][1].id}" if len(found) == 1 else "/employees"
        await run.digest(user, "employee_dates", link, lines)
    # Pasport haqida xodimning o'ziga ham
    for left, employee, kind, end in found:
        user = await run.session.get(User, employee.user_id) if employee.user_id else None
        if kind == "passport" and user:
            text = _date_line(kind, end, left, user.language)
            await run.notify(user, "my_passport", f"/employees/{employee.id}", text=text)


def _date_line(kind: str, end: date, left: int, lang: str) -> str:
    code = "expired" if left < 0 else "ends"
    what = t(f"reminder.kind.{kind}", lang)
    return t(f"reminder.{code}", lang, what=what, date=f"{end:%d.%m.%Y}", days=left)


async def _pending_requests(run: Run) -> None:
    rows = await run.session.scalars(
        select(EmployeeRequest)
        .options(*requests.LOAD_DETAIL)
        .where(EmployeeRequest.status == RequestStatus.PENDING)
        .order_by(EmployeeRequest.id)
    )
    items: dict[int, list[EmployeeRequest]] = defaultdict(list)
    users: dict[int, User] = {}
    for req in rows:
        current = requests.current_approval(req)
        if current is None:
            continue
        # Shu bosqich qachondan beri kutmoqda
        since = max([a.decided_at for a in req.approvals if a.decided_at] or [req.created_at])
        waiting = (run.today - since.astimezone(run.day_start.tzinfo).date()).days
        if waiting < 2 or waiting % 2:
            continue
        for user in await requests.stage_recipients(run.session, req, current):
            users[user.id] = user
            items[user.id].append(req)
    for user_id, reqs in items.items():
        user = users[user_id]
        lines = [
            f"{t(f'request.type.{r.type.value}', user.language)} — {r.requester.full_name}"
            for r in reqs
        ]
        link = f"/requests?open={reqs[0].id}" if len(reqs) == 1 else "/requests?tab=approvals"
        await run.digest(user, "requests_waiting", link, lines)


async def _tests(run: Run) -> None:
    done = exists().where(
        Attempt.assessment_id == Assignment.assessment_id,
        Attempt.user_id == Assignment.user_id,
        Attempt.status != AttemptStatus.IN_PROGRESS,
    )
    rows = await run.session.execute(
        select(User, Assessment.title, Assignment.due_date)
        .join(Assignment, Assignment.user_id == User.id)
        .join(Assessment, Assessment.id == Assignment.assessment_id)
        .where(
            Assignment.due_date.between(run.today, run.today + timedelta(days=1)),
            Assessment.status == AssessmentStatus.PUBLISHED,
            ~done,
        )
    )
    for user, title, due in rows.all():
        when = t("reminder.today" if due == run.today else "reminder.tomorrow", user.language)
        await run.notify(user, "test_due", "/tests", title=title, when=when)


async def _interviews(run: Run) -> None:
    rows = await run.session.scalars(
        select(Interview)
        .options(joinedload(Interview.candidate), joinedload(Interview.interviewer))
        .where(
            Interview.result == InterviewResult.PLANNED,
            Interview.scheduled_at >= run.day_start,
            Interview.scheduled_at < run.day_start + timedelta(days=1),
        )
        .order_by(Interview.scheduled_at)
    )
    for interview in rows:
        if interview.interviewer:
            at = interview.scheduled_at.astimezone(run.day_start.tzinfo)
            await run.notify(
                interview.interviewer,
                "interview_today",
                "/interviews",
                name=interview.candidate.full_name,
                time=f"{at:%H:%M}",
                location=interview.location or "—",
            )


async def _birthdays(run: Run) -> None:
    """Bo'limdoshlarga. Yoshi yozilmaydi. 29-fevral oddiy yilda 28-fevralda nishonlanadi."""

    def born_on(month: int, day: int):
        return and_(
            extract("month", Employee.birth_date) == month,
            extract("day", Employee.birth_date) == day,
        )

    condition = born_on(run.today.month, run.today.day)
    tomorrow = run.today + timedelta(days=1)
    if (run.today.month, run.today.day) == (2, 28) and tomorrow.month == 3:
        condition = or_(condition, born_on(2, 29))
    people = await run.session.scalars(
        select(Employee).where(_alive(), condition, Employee.department_id.is_not(None))
    )
    for person in people.all():
        colleagues = await run.session.scalars(
            select(User)
            .join(Employee, Employee.user_id == User.id)
            .where(
                _alive(), Employee.department_id == person.department_id, Employee.id != person.id
            )
        )
        for user in colleagues.all():
            link = f"/employees/{person.id}"
            await run.notify(user, "birthday_today", link, name=person.full_name)


async def _documents(run: Run) -> None:
    """Hujjat bilan hali tanishmaganlarga: 1, 3, 7 kun o'tib, keyin har hafta."""
    rows = await run.session.execute(
        select(User, Document)
        .join(DocumentRecipient, DocumentRecipient.user_id == User.id)
        .join(Document, Document.id == DocumentRecipient.document_id)
        .where(
            Document.status == DocumentStatus.ISSUED,
            Document.requires_ack.is_(True),
            DocumentRecipient.acknowledged_at.is_(None),
            User.is_active.is_(True),
        )
        .order_by(User.id, Document.id)
    )
    items: dict[int, list[Document]] = defaultdict(list)
    users: dict[int, User] = {}
    for user, document in rows.all():
        issued = document.issued_at.astimezone(run.day_start.tzinfo).date()
        waiting = (run.today - issued).days
        if waiting in (1, 3) or (waiting > 0 and waiting % 7 == 0):
            users[user.id] = user
            items[user.id].append(document)
    for user_id, documents in items.items():
        lines = [f"{d.title} (№ {d.number})" for d in documents]
        link = f"/documents?open={documents[0].id}" if len(documents) == 1 else "/documents"
        await run.digest(users[user_id], "documents_waiting", link, lines)


async def _onboarding(run: Run) -> None:
    """Bosqich muddati: bugun va o'tib ketganda (bir haftagacha har kuni)."""
    steps = await run.session.scalars(
        select(OnboardingStep)
        .join(OnboardingProcess, OnboardingProcess.id == OnboardingStep.process_id)
        .options(
            joinedload(OnboardingStep.assignee),
            joinedload(OnboardingStep.process).joinedload(OnboardingProcess.employee),
        )
        .where(
            OnboardingProcess.status == ProcessStatus.ACTIVE,
            OnboardingStep.done_at.is_(None),
            OnboardingStep.due_date.between(run.today - timedelta(days=OVERDUE_DAYS), run.today),
        )
        .order_by(OnboardingStep.due_date, OnboardingStep.id)
    )
    items: dict[int, list[OnboardingStep]] = defaultdict(list)
    for step in steps:
        if step.assignee:
            items[step.assignee.id].append(step)
    for rows in items.values():
        user = rows[0].assignee
        assert user
        lines = []
        for step in rows:
            stage = "today" if step.due_date == run.today else "overdue"
            when = t(f"reminder.{stage}", user.language)
            lines.append(f"{step.title} ({step.process.employee.full_name}) — {when}")
        link = f"/onboarding?open={rows[0].process_id}"
        await run.digest(user, "onboarding_steps", link, lines)


async def _courses(run: Run) -> None:
    rows = await run.session.execute(
        select(User, Course.id, Course.title, CourseEnrollment.due_date)
        .join(CourseEnrollment, CourseEnrollment.user_id == User.id)
        .join(Course, Course.id == CourseEnrollment.course_id)
        .where(
            CourseEnrollment.completed_at.is_(None),
            Course.status == CourseStatus.PUBLISHED,
            CourseEnrollment.due_date.in_(
                (run.today, run.today + timedelta(days=1), run.today + timedelta(days=3))
            ),
        )
    )
    for user, course_id, title, due in rows.all():
        await run.notify(
            user, "course_due", f"/courses/{course_id}", title=title, due=f"{due:%d.%m.%Y}"
        )


async def _helpdesk(run: Run) -> None:
    """Muddati o'tgan murojaatlar — ijrochisiga (bo'lmasa bo'limga), har biri bir marta."""
    await helpdesk.auto_close(run.session, run.now)
    tickets = await run.session.scalars(
        select(HelpdeskTicket)
        .options(joinedload(HelpdeskTicket.assignee), joinedload(HelpdeskTicket.category))
        .where(HelpdeskTicket.status.in_(helpdesk.OPEN), HelpdeskTicket.due_at < run.now)
        .order_by(HelpdeskTicket.due_at)
    )
    items: dict[int, list[HelpdeskTicket]] = defaultdict(list)
    users: dict[int, User] = {}
    for ticket in tickets.all():
        if not await _claim(run.session, f"ticket:{ticket.id}:{ticket.due_at}"):
            continue
        people = (
            [ticket.assignee]
            if ticket.assignee
            else await helpdesk.responsible(run.session, ticket.category)
        )
        for user in people:
            users[user.id] = user
            items[user.id].append(ticket)
    for user_id, rows in items.items():
        lines = [f"#{ticket.id} {ticket.title}" for ticket in rows]
        link = f"/helpdesk/{rows[0].id}" if len(rows) == 1 else "/helpdesk?tab=queue"
        await run.digest(users[user_id], "tickets_overdue", link, lines)


async def _stock(run: Run) -> None:
    """Tugab borayotgan mahsulotlar — omborchilarga, har dushanba."""
    if run.today.weekday() != 0:
        return
    products = await warehouse.low_products(run.session)
    if not products:
        return
    users = await users_with_permission(run.session, Perm.WAREHOUSE_MANAGE)
    regular = [u for u in users if u.role != Role.SUPER_ADMIN.value]
    lines = [f"{p.name} — {warehouse.number(left)} {p.unit}" for p, left in products]
    for user in regular or users:
        await run.digest(user, "stock_low_digest", "/warehouse?low=1", lines)


# Eslatma → qaysi modulga tegishli (None — asosiy qism)
COLLECTORS: tuple[tuple[Callable[[Run], Awaitable[None]], Module | None], ...] = (
    (_tasks, Module.TASKS),
    (_employee_dates, None),
    (_pending_requests, Module.REQUESTS),
    (_tests, Module.ASSESSMENTS),
    (_interviews, Module.CANDIDATES),
    (_documents, Module.DOCUMENTS),
    (_onboarding, Module.ONBOARDING),
    (_courses, Module.COURSES),
    (_helpdesk, Module.HELPDESK),
    (_stock, Module.WAREHOUSE),
    (_birthdays, None),
)


async def run_daily(now: datetime | None = None) -> int:
    """Bugungi eslatmalar hali yuborilmagan bo'lsa — yuboradi. Xabarlar sonini qaytaradi."""
    now = now or utcnow()
    async with database.SessionLocal() as session:
        if not await session.scalar(select(func.pg_try_advisory_xact_lock(LOCK_ID))):
            return 0
        config = await get_settings(session)
        local = now.astimezone((await load_rules(session)).tz)
        if local.hour < config.hour or not await _claim(session, f"run:{local.date()}"):
            return 0
        day_start = local.replace(hour=0, minute=0, second=0, microsecond=0)
        run = Run(session, now, local.date(), day_start, [])
        if config.enabled:
            modules = await enabled_modules(session)
            for collect, module in COLLECTORS:
                if module is None or module in modules:
                    await collect(run)
        await account.cleanup(session, now)
        await session.execute(
            delete(ReminderLog).where(ReminderLog.created_at < now - timedelta(days=400))
        )
        notifications.deliver_after_commit(session, run.sent)
        await session.commit()
        return len(run.sent)


async def run_forever() -> None:
    """Ilova ishlab turgan vaqtda har 10 daqiqada tekshiradi."""
    while True:
        try:
            count = await run_daily()
            if count:
                logger.info("Kunlik eslatmalar: %s ta xabar", count)
        except Exception:
            logger.exception("Eslatmalarni yuborishda xato")
        await asyncio.sleep(INTERVAL_SECONDS)
