"""Davomat va ishlab chiqarish kalendari API."""

from datetime import date

from fastapi import APIRouter, Request, Response

from app.core.deps import CurrentUser, SessionDep, require
from app.core.exceptions import BadRequest
from app.core.i18n import request_lang, t
from app.core.permissions import Perm
from app.modules.attendance import calendar, export, service
from app.modules.attendance.models import AttendanceSource
from app.modules.attendance.schemas import (
    AttendanceEdit,
    BoardRow,
    CalendarDayIn,
    CalendarDayRead,
    CalendarYear,
    DayCell,
    RulesIn,
    RulesRead,
    Timesheet,
    TodayStatus,
)
from app.modules.users.models import User

router = APIRouter(prefix="/attendance", tags=["attendance"])

Manager = require(Perm.ATTENDANCE_MANAGE)
XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _ip(request: Request) -> str | None:
    return request.client.host if request.client else None


# ── O'zim ──


@router.get("/today", response_model=TodayStatus)
async def today(request: Request, user: CurrentUser, session: SessionDep):
    return await service.today_status(session, user, _ip(request))


@router.post("/check-in", response_model=TodayStatus)
async def check_in(request: Request, user: CurrentUser, session: SessionDep):
    await service.check_in(session, user, AttendanceSource.WEB, _ip(request))
    await session.commit()
    return await service.today_status(session, user, _ip(request))


@router.post("/check-out", response_model=TodayStatus)
async def check_out(request: Request, user: CurrentUser, session: SessionDep):
    await service.check_out(session, user, AttendanceSource.WEB, _ip(request))
    await session.commit()
    return await service.today_status(session, user, _ip(request))


@router.get("/my", response_model=list[DayCell])
async def my_month(user: CurrentUser, session: SessionDep, year: int, month: int):
    return await service.my_month(session, user, year, month)


# ── Rahbar va HR ──


@router.get("/board", response_model=list[BoardRow])
async def board(request: Request, user: CurrentUser, session: SessionDep):
    """Bugungi holat: kelganlar, kechikkanlar, kelmaganlar (ko'rish huquqiga qarab)."""
    return await service.board(session, user, request_lang(request))


@router.get("/timesheet", response_model=Timesheet)
async def timesheet(
    request: Request,
    user: CurrentUser,
    session: SessionDep,
    year: int,
    month: int,
    department_id: int | None = None,
):
    return await service.timesheet(session, user, year, month, request_lang(request), department_id)


@router.get("/timesheet/export")
async def timesheet_export(
    request: Request,
    user: CurrentUser,
    session: SessionDep,
    year: int,
    month: int,
    department_id: int | None = None,
):
    lang = request_lang(request)
    data = await service.timesheet(session, user, year, month, lang, department_id)
    title = t("timesheet.title", lang, month=f"{month:02d}.{year}")
    content = export.build(data, lang, title)
    return Response(
        content,
        media_type=XLSX_MIME,
        headers={"Content-Disposition": f'attachment; filename="tabel-{year}-{month:02d}.xlsx"'},
    )


@router.put("/records", status_code=204)
async def edit_record(data: AttendanceEdit, session: SessionDep, user: User = Manager):
    await service.edit_record(
        session, user, data.employee_id, data.date, data.check_in, data.check_out, data.note
    )
    await session.commit()
    return Response(status_code=204)


# ── Ish tartibi ──


@router.get("/rules", response_model=RulesRead)
async def get_rules(session: SessionDep, _: User = Manager):
    """Faqat boshqaruvchiga: ofis tarmoqlari ro'yxati hammaga ko'rinmasin."""
    return await calendar.rules_view(session)


@router.put("/rules", response_model=RulesRead)
async def save_rules(data: RulesIn, session: SessionDep, _: User = Manager):
    await calendar.save_rules(session, data)
    await session.commit()
    return await calendar.rules_view(session)


# ── Ishlab chiqarish kalendari ──


def _year(year: int) -> int:
    if not 2000 <= year <= 2100:
        raise BadRequest("attendance.invalid_month")
    return year


@router.get("/calendar", response_model=CalendarYear)
async def get_calendar(_: CurrentUser, session: SessionDep, year: int):
    return await calendar.year_view(session, _year(year))


@router.get("/calendar/count")
async def count_days(_: CurrentUser, session: SessionDep, start: date, end: date):
    """Ariza shaklidagi kunlar soni: ta'til kunlari (bayramsiz) va ish kunlari."""
    if end < start or (end - start).days > 366:
        raise BadRequest("request.invalid_period")
    cal = await calendar.WorkCalendar.load(session, start, end)
    holidays = [
        {"date": d, "name_uz": row.name_uz, "name_ru": row.name_ru}
        for d, row in sorted(cal.overrides.items())
        if cal.is_holiday(d)
    ]
    return {
        "leave_days": cal.leave_days(start, end),
        "workdays": cal.workdays(start, end),
        "holidays": holidays,
    }


@router.put("/calendar/days", response_model=CalendarDayRead)
async def save_day(data: CalendarDayIn, session: SessionDep, _: User = Manager):
    _year(data.date.year)
    row = await calendar.save_day(session, data.date, data.kind, data.name_uz, data.name_ru)
    await session.commit()
    return row


@router.delete("/calendar/days/{day}", status_code=204)
async def delete_day(day: date, session: SessionDep, _: User = Manager):
    await calendar.delete_day(session, day)
    await session.commit()
    return Response(status_code=204)


@router.post("/calendar/{year}/fill")
async def fill_holidays(year: int, session: SessionDep, _: User = Manager):
    """Yilning o'zgarmas bayramlarini qo'shadi (mavjudlariga tegmaydi)."""
    added = await calendar.fill_fixed_holidays(session, _year(year))
    await session.commit()
    return {"added": added}
