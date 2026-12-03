"""Davomat: kelish/ketishni belgilash, kunlik holat, oylik tabel, HR tuzatishlari.

Tabel katagi qanday aniqlanadi (ustuvorlik bo'yicha):
1. ishga olinmagan yoki bo'shagan davr — `none`;
2. kelgani belgilangan — `present` (kechikish va ishlagan soat bilan);
3. tasdiqlangan ariza: ta'til, o'z hisobidan ta'til, kasallik, safar, masofadan
   (ta'til bayramga to'g'ri kelsa — `holiday`: bayram ta'til kunlariga kirmaydi);
4. bayram, dam olish kuni;
5. o'tgan ish kuni, hech narsa yo'q — `absent` (sababsiz); bugun va kelajak — `none`.
"""

import calendar as pycalendar
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlalchemy import and_, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.database import utcnow
from app.core.exceptions import BadRequest, Forbidden, NotFound
from app.core.permissions import Perm
from app.modules.attendance.calendar import WorkCalendar, WorkRules, days_between, load_rules
from app.modules.attendance.models import Attendance, AttendanceSource
from app.modules.attendance.schemas import (
    AttendanceRead,
    BoardRow,
    DayCell,
    EmployeeBrief,
    Timesheet,
    TimesheetRow,
    TodayStatus,
    Totals,
)
from app.modules.audit import service as audit
from app.modules.employees.enums import EmploymentStatus
from app.modules.employees.models import Employee
from app.modules.organization.tree import department_subtree
from app.modules.requests.models import EmployeeRequest, RequestStatus, RequestType
from app.modules.users.models import User

REQUEST_STATUS = {
    RequestType.VACATION: "vacation",
    RequestType.UNPAID_LEAVE: "unpaid",
    RequestType.SICK_LEAVE: "sick",
    RequestType.BUSINESS_TRIP: "trip",
    RequestType.REMOTE: "remote",
}
LEAVE_STATUSES = frozenset({"vacation", "unpaid"})  # bayram bularga kirmaydi
MAX_SHIFT = timedelta(hours=20)  # kelgan va ketgan vaqt orasidagi eng katta farq


def local_now(rules: WorkRules) -> datetime:
    return utcnow().astimezone(rules.tz)


def _local(rules: WorkRules, day: date, at: time) -> datetime:
    return datetime.combine(day, at, tzinfo=rules.tz)


def late_minutes(rules: WorkRules, cal: WorkCalendar, record: Attendance) -> int:
    if record.check_in_at is None or not cal.is_workday(record.date):
        return 0
    allowed = _local(rules, record.date, rules.start) + timedelta(minutes=rules.grace_minutes)
    delay = record.check_in_at.astimezone(rules.tz) - allowed
    if delay <= timedelta(0):
        return 0
    # Kechikish ish boshlanishidan hisoblanadi (imtiyozli daqiqalardan emas)
    return int(
        (
            record.check_in_at.astimezone(rules.tz) - _local(rules, record.date, rules.start)
        ).total_seconds()
        // 60
    )


def hours(record: Attendance) -> float | None:
    if record.check_in_at is None or record.check_out_at is None:
        return None
    return round(max((record.check_out_at - record.check_in_at).total_seconds(), 0) / 3600, 1)


def serialize(rules: WorkRules, cal: WorkCalendar, record: Attendance) -> AttendanceRead:
    data = AttendanceRead.model_validate(record)
    data.late_minutes = late_minutes(rules, cal, record)
    data.hours = hours(record)
    return data


# ── Kim kimni ko'radi ──


@dataclass(frozen=True)
class Scope:
    """`None` — hammani; to'plam — shu bo'limlar xodimlarini."""

    departments: frozenset[int] | None
    can_edit: bool


async def scope_for(session: AsyncSession, user: User) -> Scope | None:
    manage = user.can(Perm.ATTENDANCE_MANAGE)
    if manage or user.can(Perm.EMPLOYEES_READ_ALL):
        return Scope(None, manage)
    employee = user.employee
    if user.can(Perm.EMPLOYEES_READ_DEPARTMENT) and employee and employee.department_id:
        return Scope(frozenset(await department_subtree(session, employee.department_id)), False)
    return None


async def _employees(
    session: AsyncSession,
    scope: Scope,
    start: date,
    end: date,
    department_id: int | None = None,
) -> list[Employee]:
    """Davr ichida ishlagan xodimlar (o'chirilmagan)."""
    stmt = (
        select(Employee)
        .options(joinedload(Employee.position), joinedload(Employee.department))
        .where(
            Employee.deleted_at.is_(None),
            or_(Employee.hire_date.is_(None), Employee.hire_date <= end),
            or_(
                Employee.employment_status != EmploymentStatus.DISMISSED,
                and_(Employee.dismissal_date.is_not(None), Employee.dismissal_date >= start),
            ),
        )
        .order_by(Employee.last_name, Employee.first_name)
    )
    if scope.departments is not None:
        stmt = stmt.where(Employee.department_id.in_(scope.departments))
    if department_id:
        stmt = stmt.where(
            Employee.department_id.in_(await department_subtree(session, department_id))
        )
    return list(await session.scalars(stmt))


def _brief(employee: Employee, lang: str) -> EmployeeBrief:
    position = employee.position
    department = employee.department
    return EmployeeBrief(
        id=employee.id,
        full_name=employee.full_name,
        position=((position.title_ru if lang == "ru" else None) or position.title_uz)
        if position
        else None,
        department=((department.name_ru if lang == "ru" else None) or department.name_uz)
        if department
        else None,
    )


# ── Kunlik holatlar ──


async def build_cells(
    session: AsyncSession,
    rules: WorkRules,
    cal: WorkCalendar,
    employees: list[Employee],
    start: date,
    end: date,
) -> dict[int, list[DayCell]]:
    ids = [e.id for e in employees]
    records: dict[tuple[int, date], Attendance] = {}
    if ids:
        for r in await session.scalars(
            select(Attendance).where(
                Attendance.employee_id.in_(ids), Attendance.date.between(start, end)
            )
        ):
            records[(r.employee_id, r.date)] = r
    by_user = {e.user_id: e.id for e in employees if e.user_id}
    leaves: dict[int, list[EmployeeRequest]] = defaultdict(list)
    if by_user:
        for req in await session.scalars(
            select(EmployeeRequest).where(
                EmployeeRequest.requester_id.in_(by_user),
                EmployeeRequest.status == RequestStatus.APPROVED,
                EmployeeRequest.type.in_(REQUEST_STATUS),
                EmployeeRequest.start_date <= end,
                EmployeeRequest.end_date >= start,
            )
        ):
            leaves[by_user[req.requester_id]].append(req)

    today = local_now(rules).date()
    # Davomat yuritila boshlangan kun: undan oldingi kunlar «sababsiz» hisoblanmaydi
    # (tizim oy o'rtasida ishga tushirilsa, oy boshi hamma uchun «kelmagan» bo'lib qolmasin)
    since = await session.scalar(select(func.min(Attendance.date)))
    with_records = {employee_id for employee_id, _ in records}
    result: dict[int, list[DayCell]] = {}
    for employee in employees:
        # Portalga kira olmaydigan (hisobi yo'q) xodimning davomatini faqat HR yuritadi:
        # oyda birorta yozuvi bo'lmasa, bo'sh kunlar «sababsiz» emas, shunchaki bo'sh
        tracked = since is not None and (
            employee.user_id is not None or employee.id in with_records
        )
        absent_from = since if tracked else None
        cells = []
        for day in days_between(start, end):
            record = records.get((employee.id, day))
            cells.append(_cell(rules, cal, employee, day, today, absent_from, record, leaves))
        result[employee.id] = cells
    return result


def _cell(
    rules: WorkRules,
    cal: WorkCalendar,
    employee: Employee,
    day: date,
    today: date,
    absent_from: date | None,
    record: Attendance | None,
    leaves: dict[int, list[EmployeeRequest]],
) -> DayCell:
    hired = employee.hire_date is None or employee.hire_date <= day
    gone = employee.dismissal_date is not None and employee.dismissal_date < day
    if not hired or gone:
        return DayCell(date=day, status="none")
    if record is not None and record.check_in_at is not None:
        return DayCell(
            date=day,
            status="present",
            hours=hours(record),
            late_minutes=late_minutes(rules, cal, record),
            check_in_at=record.check_in_at,
            check_out_at=record.check_out_at,
            note=record.note,
            edited=AttendanceSource.MANUAL in (record.in_source, record.out_source),
        )
    note = record.note if record else None
    for req in leaves.get(employee.id, ()):
        assert req.start_date and req.end_date
        if req.start_date <= day <= req.end_date:
            status = REQUEST_STATUS[req.type]
            if status in LEAVE_STATUSES and cal.is_holiday(day):
                return DayCell(date=day, status="holiday", note=note)
            return DayCell(date=day, status=status, note=note)  # type: ignore[arg-type]
    if cal.is_holiday(day):
        return DayCell(date=day, status="holiday", note=note)
    if not cal.is_workday(day):
        return DayCell(date=day, status="weekend", note=note)
    if absent_from is not None and absent_from <= day < today:
        return DayCell(date=day, status="absent", note=note)
    return DayCell(date=day, status="none", note=note)


def _totals(cells: list[DayCell]) -> Totals:
    totals = Totals()
    for cell in cells:
        if cell.status in ("present", "remote"):
            totals.worked_days += 1
        if cell.hours:
            totals.hours = round(totals.hours + cell.hours, 1)
        if cell.late_minutes:
            totals.late += 1
        if cell.status in ("absent", "vacation", "sick", "trip", "unpaid"):
            setattr(totals, cell.status, getattr(totals, cell.status) + 1)
    return totals


# ── O'zim: bugun ──


async def today_status(session: AsyncSession, user: User, ip: str | None) -> TodayStatus:
    rules = await load_rules(session)
    today = local_now(rules).date()
    cal = await WorkCalendar.load(session, today - timedelta(days=1), today, rules)
    employee = user.employee
    web_allowed = rules.ip_allowed(ip)
    if employee is None:
        return TodayStatus(
            has_employee=False,
            date=today,
            status="none",
            is_workday=cal.is_workday(today),
            work_start=rules.start,
            work_end=rules.end,
            record=None,
            can_check_in=False,
            can_check_out=False,
            web_allowed=web_allowed,
        )
    cells = await build_cells(session, rules, cal, [employee], today, today)
    record = await _open_record(session, employee.id, today, utcnow(), lock=False)
    checked_in = record is not None and record.date == today
    return TodayStatus(
        has_employee=True,
        date=today,
        status=cells[employee.id][0].status,
        is_workday=cal.is_workday(today),
        work_start=rules.start,
        work_end=rules.end,
        record=serialize(rules, cal, record) if record else None,
        can_check_in=not checked_in,
        can_check_out=record is not None,
        web_allowed=web_allowed,
    )


def _working_employee(user: User) -> Employee:
    employee = user.employee
    if employee is None:
        raise BadRequest("attendance.no_employee")
    if employee.employment_status == EmploymentStatus.DISMISSED or employee.deleted_at:
        raise BadRequest("attendance.no_employee")
    return employee


async def _check_channel(
    session: AsyncSession, source: AttendanceSource, ip: str | None
) -> WorkRules:
    rules = await load_rules(session)
    if source == AttendanceSource.WEB and not rules.ip_allowed(ip):
        raise Forbidden("attendance.network")
    if source == AttendanceSource.TELEGRAM and not rules.telegram_allowed:
        raise Forbidden("attendance.telegram_disabled")
    return rules


async def check_in(
    session: AsyncSession, user: User, source: AttendanceSource, ip: str | None = None
) -> Attendance:
    employee = _working_employee(user)
    rules = await _check_channel(session, source, ip)
    now = utcnow()
    today = now.astimezone(rules.tz).date()
    # Bir vaqtda ikki marta bosilsa ham bitta yozuv bo'ladi
    await session.execute(
        insert(Attendance)
        .values(employee_id=employee.id, date=today)
        .on_conflict_do_nothing(index_elements=["employee_id", "date"])
    )
    record = await session.scalar(
        select(Attendance)
        .where(Attendance.employee_id == employee.id, Attendance.date == today)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    assert record is not None
    if record.check_in_at is not None:
        raise BadRequest("attendance.already_in")
    record.check_in_at = now
    record.in_source = source
    await session.flush()
    return record


async def _open_record(
    session: AsyncSession, employee_id: int, today: date, now: datetime, lock: bool = True
) -> Attendance | None:
    """Bugungi yozuv; bugun kelinmagan bo'lsa — kechagi yopilmagan smena (tungi ish)."""
    stmt = (
        select(Attendance)
        .where(
            Attendance.employee_id == employee_id,
            Attendance.date.in_((today, today - timedelta(days=1))),
            Attendance.check_in_at.is_not(None),
        )
        .order_by(Attendance.date.desc())
        .execution_options(populate_existing=True)
    )
    if lock:
        stmt = stmt.with_for_update()
    for record in await session.scalars(stmt):
        assert record.check_in_at is not None
        if record.date == today:
            return record
        if record.check_out_at is None and now - record.check_in_at <= MAX_SHIFT:
            return record
    return None


async def check_out(
    session: AsyncSession, user: User, source: AttendanceSource, ip: str | None = None
) -> Attendance:
    """Ketishni belgilash. Qayta bosilsa — oxirgi vaqt yoziladi."""
    employee = _working_employee(user)
    rules = await _check_channel(session, source, ip)
    now = utcnow()
    today = now.astimezone(rules.tz).date()
    record = await _open_record(session, employee.id, today, now)
    if record is None:
        raise BadRequest("attendance.not_in")
    record.check_out_at = now
    record.out_source = source
    await session.flush()
    return record


async def my_month(session: AsyncSession, user: User, year: int, month: int) -> list[DayCell]:
    employee = user.employee
    if employee is None:
        return []
    start, end = _month(year, month)
    rules = await load_rules(session)
    cal = await WorkCalendar.load(session, start, end, rules)
    return (await build_cells(session, rules, cal, [employee], start, end))[employee.id]


def _month(year: int, month: int) -> tuple[date, date]:
    if not (2000 <= year <= 2100 and 1 <= month <= 12):
        raise BadRequest("attendance.invalid_month")
    return date(year, month, 1), date(year, month, pycalendar.monthrange(year, month)[1])


# ── Rahbar va HR ──


async def board(session: AsyncSession, user: User, lang: str) -> list[BoardRow]:
    """Bugun: kim keldi, kim kechikdi, kim yo'q."""
    scope = await scope_for(session, user)
    if scope is None:
        raise Forbidden()
    rules = await load_rules(session)
    today = local_now(rules).date()
    cal = await WorkCalendar.load(session, today, today, rules)
    employees = await _employees(session, scope, today, today)
    cells = await build_cells(session, rules, cal, employees, today, today)
    return [
        BoardRow(
            employee=_brief(e, lang),
            status=cells[e.id][0].status,
            check_in_at=cells[e.id][0].check_in_at,
            check_out_at=cells[e.id][0].check_out_at,
            late_minutes=cells[e.id][0].late_minutes,
        )
        for e in employees
        if cells[e.id][0].status != "none" or cal.is_workday(today)
    ]


async def timesheet(
    session: AsyncSession,
    user: User,
    year: int,
    month: int,
    lang: str,
    department_id: int | None = None,
) -> Timesheet:
    scope = await scope_for(session, user)
    if scope is None:
        raise Forbidden()
    start, end = _month(year, month)
    rules = await load_rules(session)
    cal = await WorkCalendar.load(session, start, end, rules)
    employees = await _employees(session, scope, start, end, department_id)
    cells = await build_cells(session, rules, cal, employees, start, end)
    days = list(days_between(start, end))
    return Timesheet(
        year=year,
        month=month,
        days=days,
        day_kinds=[cal.kind(d) for d in days],
        workdays=cal.workdays(start, end),
        rows=[
            TimesheetRow(employee=_brief(e, lang), cells=cells[e.id], totals=_totals(cells[e.id]))
            for e in employees
        ],
        can_edit=scope.can_edit,
    )


async def edit_record(
    session: AsyncSession,
    actor: User,
    employee_id: int,
    day: date,
    check_in: time | None,
    check_out: time | None,
    note: str | None,
) -> None:
    """HR tuzatishi (yoki qo'lda kiritish). Vaqtlarning ikkalasi ham bo'sh — yozuv o'chadi."""
    employee = await session.get(Employee, employee_id)
    if employee is None or employee.deleted_at:
        raise NotFound()
    rules = await load_rules(session)
    if day > local_now(rules).date():
        raise BadRequest("attendance.future")
    if check_in is None and check_out is not None:
        raise BadRequest("attendance.out_without_in")
    in_at = _local(rules, day, check_in) if check_in else None
    out_at = _local(rules, day, check_out) if check_out else None
    if in_at and out_at and out_at <= in_at:
        out_at += timedelta(days=1)  # tungi smena: ertasi kuni ketgan
        if out_at - in_at > MAX_SHIFT:
            raise BadRequest("attendance.invalid_period")
    record = await session.scalar(
        select(Attendance)
        .where(Attendance.employee_id == employee_id, Attendance.date == day)
        .with_for_update()
    )
    before = (
        [_fmt(rules, record.check_in_at), _fmt(rules, record.check_out_at), record.note]
        if record
        else [None, None, None]
    )
    note = (note or "").strip() or None
    if check_in is None and not note:
        if record is not None:
            await session.delete(record)
    else:
        if record is None:
            record = Attendance(employee_id=employee_id, date=day)
            session.add(record)
        # Daqiqa aniqligida bir xil vaqt o'zgarmagan hisoblanadi (asl vaqt va manbasi qoladi)
        if _fmt(rules, record.check_in_at) != _fmt(rules, in_at):
            record.check_in_at = in_at
            record.in_source = AttendanceSource.MANUAL if in_at else None
        if _fmt(rules, record.check_out_at) != _fmt(rules, out_at) or (
            out_at
            and record.check_out_at
            and record.check_out_at.astimezone(rules.tz).date() != out_at.date()
        ):
            record.check_out_at = out_at
            record.out_source = AttendanceSource.MANUAL if out_at else None
        record.note = note
        record.edited_by_id = actor.id
    after = [_fmt(rules, in_at), _fmt(rules, out_at)]
    if before == [*after, note]:
        await session.flush()
        return
    await audit.record(
        session,
        "update",
        entity_type="attendance",
        entity_id=employee_id,
        label=f"{employee.full_name} · {day:%d.%m.%Y}",
        details={
            "check_in": [before[0], after[0]],
            "check_out": [before[1], after[1]],
            "note": [before[2], note],
        },
    )
    await session.flush()


def _fmt(rules: WorkRules, value: datetime | None) -> str | None:
    return value.astimezone(rules.tz).strftime("%H:%M") if value else None
