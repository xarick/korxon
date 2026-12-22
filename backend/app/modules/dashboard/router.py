"""Bosh sahifa statistikasi."""

import calendar
from collections.abc import Awaitable, Callable
from datetime import date, datetime, timedelta
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import exists, extract, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.database import utcnow
from app.core.deps import CurrentUser, SessionDep, require
from app.core.modules import Module
from app.core.permissions import Perm
from app.modules.access import audience
from app.modules.access.audience import AudienceContext
from app.modules.announcements.models import Announcement, AnnouncementRead
from app.modules.assessments.models import Attempt, AttemptStatus
from app.modules.assessments.taking import Taker, my_assessments
from app.modules.candidates.models import Candidate, CandidateStatus
from app.modules.candidates.service import planned_interviews_count
from app.modules.courses import service as courses
from app.modules.documents import service as documents
from app.modules.employees.enums import EmploymentStatus
from app.modules.employees.models import Employee
from app.modules.employees.schemas import DepartmentMini, PositionMini
from app.modules.helpdesk import service as helpdesk
from app.modules.onboarding import service as onboarding
from app.modules.organization.models import Branch, Department, Position
from app.modules.organization.toggles import enabled_modules
from app.modules.requests import service as requests
from app.modules.surveys import service as surveys
from app.modules.surveys.models import Survey, SurveyStatus
from app.modules.tasks.models import Task, TaskStatus
from app.modules.users.models import User

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

ON_LEAVE = (EmploymentStatus.ON_LEAVE, EmploymentStatus.MATERNITY_LEAVE)


class DepartmentCount(BaseModel):
    id: int | None
    name_uz: str | None
    name_ru: str | None
    count: int


class EmployeeCard(BaseModel):
    id: int
    full_name: str
    photo_url: str | None
    department: DepartmentMini | None
    position: PositionMini | None
    date: date | None


class DashboardStats(BaseModel):
    employees_total: int
    employees_active: int
    on_leave: int
    on_probation: int
    new_this_month: int
    departments_total: int
    branches_total: int
    positions_total: int
    by_department: list[DepartmentCount]
    by_status: dict[str, int]
    birthdays: list[EmployeeCard]
    recent_hires: list[EmployeeCard]
    tasks_open: int
    tasks_overdue: int
    tasks_done_30d: int
    candidates_active: int
    attempts_pending_review: int
    surveys_active: int


def _alive():
    return (Employee.deleted_at.is_(None), Employee.employment_status != EmploymentStatus.DISMISSED)


async def _count(session: AsyncSession, model, *where) -> int:
    return await session.scalar(select(func.count()).select_from(model).where(*where)) or 0


def _card(e: Employee, day: date | None) -> EmployeeCard:
    return EmployeeCard(
        id=e.id,
        full_name=e.full_name,
        photo_url=e.photo_url,
        department=DepartmentMini.model_validate(e.department) if e.department else None,
        position=PositionMini.model_validate(e.position) if e.position else None,
        date=day,
    )


def _this_year(day: date | None, year: int) -> date | None:
    if day is None:
        return None
    if day.month == 2 and day.day == 29:  # kabisa bo'lmagan yil uchun
        return date(year, 2, 29) if calendar.isleap(year) else date(year, 3, 1)
    return day.replace(year=year)


@router.get("/stats", response_model=DashboardStats)
async def stats(session: SessionDep, _: User = require(Perm.DASHBOARD_ORG)):
    """Tashkilot ko'rsatkichlari: xodimlar, bo'limlar, vazifalar, nomzodlar, so'rovnomalar."""
    today = date.today()
    month_start = today.replace(day=1)

    status_rows = await session.execute(
        select(Employee.employment_status, func.count())
        .where(Employee.deleted_at.is_(None))
        .group_by(Employee.employment_status)
    )
    by_status = {str(s): c for s, c in status_rows.all()}
    total = sum(c for s, c in by_status.items() if s != EmploymentStatus.DISMISSED)

    dep_rows = await session.execute(
        select(Department.id, Department.name_uz, Department.name_ru, func.count(Employee.id))
        .select_from(Employee)
        .outerjoin(Department, Department.id == Employee.department_id)
        .where(*_alive())
        .group_by(Department.id, Department.name_uz, Department.name_ru)
        .order_by(func.count(Employee.id).desc())
        .limit(12)
    )

    load = (joinedload(Employee.department), joinedload(Employee.position))
    birthdays = (
        await session.scalars(
            select(Employee)
            .options(*load)
            .where(*_alive(), extract("month", Employee.birth_date) == today.month)
            .order_by(extract("day", Employee.birth_date))
            .limit(10)
        )
    ).all()
    recent = (
        await session.scalars(
            select(Employee)
            .options(*load)
            .where(*_alive(), Employee.hire_date.is_not(None))
            .order_by(Employee.hire_date.desc())
            .limit(6)
        )
    ).all()

    return DashboardStats(
        employees_total=total,
        employees_active=by_status.get(EmploymentStatus.ACTIVE, 0),
        on_leave=sum(by_status.get(s, 0) for s in ON_LEAVE),
        on_probation=by_status.get(EmploymentStatus.PROBATION, 0),
        new_this_month=await _count(
            session, Employee, *_alive(), Employee.hire_date >= month_start
        ),
        departments_total=await _count(session, Department, Department.is_active.is_(True)),
        branches_total=await _count(session, Branch, Branch.is_active.is_(True)),
        positions_total=await _count(session, Position, Position.is_active.is_(True)),
        by_department=[
            DepartmentCount(id=i, name_uz=uz, name_ru=ru, count=c)
            for i, uz, ru, c in dep_rows.all()
        ],
        by_status=by_status,
        # Tug'ilgan kunda yil (yosh) ko'rsatilmaydi — faqat shu yildagi sana
        birthdays=[_card(e, _this_year(e.birth_date, today.year)) for e in birthdays],
        recent_hires=[_card(e, e.hire_date) for e in recent],
        tasks_open=await _count(session, Task, Task.status != TaskStatus.DONE),
        tasks_overdue=await _count(
            session, Task, Task.status != TaskStatus.DONE, Task.due_date < today
        ),
        tasks_done_30d=await _count(
            session,
            Task,
            Task.status == TaskStatus.DONE,
            Task.completed_at >= utcnow() - timedelta(days=30),
        ),
        candidates_active=await _count(
            session,
            Candidate,
            Candidate.status.not_in((CandidateStatus.HIRED, CandidateStatus.REJECTED)),
        ),
        attempts_pending_review=await _count(
            session, Attempt, Attempt.status == AttemptStatus.PENDING_REVIEW
        ),
        surveys_active=await _count(
            session,
            Survey,
            Survey.status == SurveyStatus.ACTIVE,
            or_(Survey.ends_at.is_(None), Survey.ends_at > utcnow()),
        ),
    )


# ── Shaxsiy dashboard (hamma uchun) ──


class TaskCard(BaseModel):
    id: int
    title: str
    status: str
    priority: str
    due_date: date | None


class AnnouncementCard(BaseModel):
    id: int
    title: str
    is_important: bool
    is_pinned: bool
    is_read: bool
    created_at: datetime


class AssessmentCard(BaseModel):
    id: int
    title: str
    due_date: date | None
    in_progress: bool


class SurveyCard(BaseModel):
    id: int
    title: str
    ends_at: datetime | None


class TodoCard(BaseModel):
    """Mendan kutilayotgan boshqa ishlar: hujjat, onboarding bosqichi, kurs."""

    kind: Literal["document", "onboarding", "course"]
    id: int
    title: str
    subtitle: str | None = None
    due_date: date | None = None
    link: str


class MyDashboard(BaseModel):
    tasks_by_status: dict[str, int]
    tasks_overdue: int
    my_tasks: list[TaskCard]
    announcements_unread: int
    announcements: list[AnnouncementCard]
    assessments: list[AssessmentCard]
    surveys: list[SurveyCard]
    todos: list[TodoCard]
    birthdays: list[EmployeeCard]


class Counters(BaseModel):
    """Menyu yonidagi raqamlar."""

    tasks: int
    announcements: int
    assessments: int
    surveys: int
    review: int
    requests: int  # qarorimni kutayotgan arizalar
    interviews: int  # men o'tkazadigan suhbatlar
    documents: int  # tanishishim kerak bo'lgan hujjatlar
    onboarding: int  # menga biriktirilgan bosqichlar
    helpdesk: int  # bo'limim navbatidagi murojaatlar
    courses: int  # tugatilmagan kurslar


async def _my_tasks_counts(session: AsyncSession, user: User) -> tuple[dict[str, int], int]:
    rows = await session.execute(
        select(Task.status, func.count())
        .where(Task.assignee_id == user.id, Task.status != TaskStatus.DONE)
        .group_by(Task.status)
    )
    overdue = await _count(
        session,
        Task,
        Task.assignee_id == user.id,
        Task.status != TaskStatus.DONE,
        Task.due_date < date.today(),
    )
    return {str(s): c for s, c in rows.all()}, overdue


def _is_read(user_id: int):
    return exists().where(
        AnnouncementRead.announcement_id == Announcement.id, AnnouncementRead.user_id == user_id
    )


def _active_announcement():
    return or_(Announcement.expires_at.is_(None), Announcement.expires_at > utcnow())


async def _pending_assessments(session: AsyncSession, user: User) -> list[AssessmentCard]:
    items = await my_assessments(session, Taker(user_id=user.id))
    return [
        AssessmentCard(
            id=a.assessment_id,
            title=a.title,
            due_date=a.due_date,
            in_progress=a.in_progress_attempt_id is not None,
        )
        for a in items
        if a.in_progress_attempt_id is not None or (a.attempts_used == 0 and a.can_start)
    ]


async def _todos(session: AsyncSession, user: User, modules: frozenset[Module]) -> list[TodoCard]:
    items: list[TodoCard] = []
    if Module.DOCUMENTS in modules:
        items += [
            TodoCard(
                kind="document",
                id=d.id,
                title=d.title,
                subtitle=d.number,
                link=f"/documents?open={d.id}",
            )
            for d in await documents.pending(session, user)
        ]
    if Module.ONBOARDING in modules:
        items += [
            TodoCard(
                kind="onboarding",
                id=s.id,
                title=s.title,
                subtitle=s.employee.full_name,
                due_date=s.due_date,
                link=f"/onboarding?open={s.process_id}",
            )
            for s in (await onboarding.my_steps(session, user))[:5]
        ]
    if Module.COURSES in modules:
        items += [
            TodoCard(
                kind="course",
                id=e.course.id,
                title=e.course.title,
                due_date=e.due_date,
                link=f"/courses/{e.course.id}",
            )
            for e in (await courses.unfinished(session, user))[:5]
        ]
    return items


@router.get("/me", response_model=MyDashboard)
async def my_dashboard(user: CurrentUser, session: SessionDep):
    """Shaxsiy bosh sahifa: vazifalarim, e'lonlar, testlar, so'rovnomalar, tug'ilgan kunlar."""
    modules = await enabled_modules(session)
    by_status, overdue = await _my_tasks_counts(session, user)
    tasks = await session.scalars(
        select(Task)
        .where(Task.assignee_id == user.id, Task.status != TaskStatus.DONE)
        .order_by(Task.due_date.nulls_last(), Task.id.desc())
        .limit(6)
    )
    ctx = await AudienceContext.of(session, user)
    visible = (audience.visible_to(Announcement, ctx), _active_announcement())
    unread = await _count(session, Announcement, *visible, ~_is_read(user.id))
    latest = await session.execute(
        select(Announcement, _is_read(user.id))
        .where(*visible)
        .order_by(Announcement.is_pinned.desc(), Announcement.created_at.desc())
        .limit(4)
    )
    today = date.today()
    birthdays = (
        await session.scalars(
            select(Employee)
            .options(joinedload(Employee.department), joinedload(Employee.position))
            .where(*_alive(), extract("month", Employee.birth_date) == today.month)
            .order_by(extract("day", Employee.birth_date))
            .limit(8)
        )
    ).all()
    pending_surveys = await surveys.pending_for(session, user) if Module.SURVEYS in modules else []
    result = MyDashboard(
        tasks_by_status=by_status,
        tasks_overdue=overdue,
        my_tasks=[
            TaskCard(
                id=t.id, title=t.title, status=t.status, priority=t.priority, due_date=t.due_date
            )
            for t in tasks
        ],
        announcements_unread=unread,
        announcements=[
            AnnouncementCard(
                id=a.id,
                title=a.title,
                is_important=a.is_important,
                is_pinned=a.is_pinned,
                is_read=bool(r),
                created_at=a.created_at,
            )
            for a, r in latest.all()
        ],
        assessments=(
            await _pending_assessments(session, user) if Module.ASSESSMENTS in modules else []
        ),
        surveys=[
            SurveyCard(id=s.id, title=s.title, ends_at=s.ends_at) for s in pending_surveys[:5]
        ],
        todos=await _todos(session, user, modules),
        birthdays=[_card(e, _this_year(e.birth_date, today.year)) for e in birthdays],
    )
    await session.commit()  # muddati o'tgan test urinishlari yakunlangan bo'lishi mumkin
    return result


@router.get("/counters", response_model=Counters)
async def counters(user: CurrentUser, session: SessionDep):
    """Menyu uchun: ochiq vazifalarim, o'qilmagan e'lonlar, kutayotgan testlar va h.k."""
    modules = await enabled_modules(session)

    async def count(module: Module, query: Callable[[AsyncSession, User], Awaitable[int]]) -> int:
        return await query(session, user) if module in modules else 0

    async def pending_tests(session: AsyncSession, user: User) -> int:
        return len(await _pending_assessments(session, user))

    async def pending_surveys(session: AsyncSession, user: User) -> int:
        return len(await surveys.pending_for(session, user))

    async def open_courses(session: AsyncSession, user: User) -> int:
        return len(await courses.unfinished(session, user))

    by_status, _ = await _my_tasks_counts(session, user)
    ctx = await AudienceContext.of(session, user)
    unread = await _count(
        session,
        Announcement,
        audience.visible_to(Announcement, ctx),
        _active_announcement(),
        ~_is_read(user.id),
    )
    review = 0
    if user.can(Perm.ASSESSMENTS_MANAGE):
        review = await _count(session, Attempt, Attempt.status == AttemptStatus.PENDING_REVIEW)
    result = Counters(
        tasks=sum(by_status.values()),
        announcements=unread,
        assessments=await count(Module.ASSESSMENTS, pending_tests),
        surveys=await count(Module.SURVEYS, pending_surveys),
        review=review,
        requests=await count(Module.REQUESTS, requests.awaiting_count),
        interviews=await count(Module.CANDIDATES, planned_interviews_count),
        documents=await count(Module.DOCUMENTS, documents.pending_count),
        onboarding=await count(Module.ONBOARDING, onboarding.my_count),
        helpdesk=await count(Module.HELPDESK, helpdesk.queue_count),
        courses=await count(Module.COURSES, open_courses),
    )
    await session.commit()
    return result
