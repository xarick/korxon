"""Kalendar va davomat sxemalari."""

import ipaddress
from datetime import date, datetime, time
from typing import Literal

from pydantic import Field, field_validator

from app.core.schemas import InputSchema, ReadSchema
from app.modules.attendance.models import AttendanceSource, DayKind

# Tabel katagi holati (kodi tilga qarab frontend/Excel'da beriladi)
DayStatus = Literal[
    "present",  # ishda
    "remote",  # masofadan (tasdiqlangan ariza)
    "weekend",  # dam olish kuni
    "holiday",  # bayram
    "vacation",  # yillik ta'til
    "unpaid",  # o'z hisobidan ta'til
    "sick",  # kasallik
    "trip",  # xizmat safari
    "absent",  # sababsiz kelmagan
    "none",  # hali kelmagan kun / ishda bo'lmagan davr
]


class CalendarDayIn(InputSchema):
    date: date
    kind: DayKind
    name_uz: str | None = Field(None, max_length=255)
    name_ru: str | None = Field(None, max_length=255)


class CalendarDayRead(ReadSchema):
    id: int
    date: date
    kind: DayKind
    name_uz: str | None
    name_ru: str | None


class MonthSummary(ReadSchema):
    month: int
    workdays: int
    holidays: int


class CalendarYear(ReadSchema):
    year: int
    work_week: str
    weekend: list[int]
    days: list[CalendarDayRead]
    months: list[MonthSummary]


class RulesIn(InputSchema):
    work_week: Literal["5/2", "6/1"]
    work_start: time
    work_end: time
    late_grace_minutes: int = Field(ge=0, le=240)
    attendance_networks: list[str] = Field(default_factory=list, max_length=50)
    attendance_telegram: bool = True
    vacation_days_per_year: int = Field(ge=1, le=366)

    @field_validator("attendance_networks")
    @classmethod
    def _networks(cls, value: list[str]) -> list[str]:
        result = []
        for item in value:
            item = item.strip()
            if not item:
                continue
            try:
                result.append(str(ipaddress.ip_network(item, strict=False)))
            except ValueError as exc:
                raise ValueError(f"Noto'g'ri tarmoq: {item}") from exc
        return result


class RulesRead(ReadSchema):
    work_week: str
    work_start: time
    work_end: time
    late_grace_minutes: int
    attendance_networks: list[str]
    attendance_telegram: bool
    vacation_days_per_year: int


class AttendanceRead(ReadSchema):
    date: date
    check_in_at: datetime | None
    check_out_at: datetime | None
    in_source: AttendanceSource | None
    out_source: AttendanceSource | None
    note: str | None
    late_minutes: int = 0
    hours: float | None = None


class TodayStatus(ReadSchema):
    """Dashboard'dagi «Keldim / Ketdim» kartasi uchun."""

    has_employee: bool
    date: date
    status: DayStatus
    is_workday: bool
    work_start: time
    work_end: time
    record: AttendanceRead | None
    can_check_in: bool
    can_check_out: bool
    web_allowed: bool  # shu tarmoqdan saytdan belgilash mumkinmi


class DayCell(ReadSchema):
    date: date
    status: DayStatus
    hours: float | None = None
    late_minutes: int = 0
    check_in_at: datetime | None = None
    check_out_at: datetime | None = None
    note: str | None = None
    edited: bool = False  # HR qo'lda kiritgan yoki tuzatgan


class EmployeeBrief(ReadSchema):
    id: int
    full_name: str
    position: str | None = None
    department: str | None = None


class Totals(ReadSchema):
    worked_days: int = 0  # ishda + masofadan
    hours: float = 0
    late: int = 0
    absent: int = 0
    vacation: int = 0
    sick: int = 0
    trip: int = 0
    unpaid: int = 0


class TimesheetRow(ReadSchema):
    employee: EmployeeBrief
    cells: list[DayCell]
    totals: Totals


class Timesheet(ReadSchema):
    year: int
    month: int
    days: list[date]
    day_kinds: list[str]  # work / weekend / holiday / dayoff / workday
    workdays: int
    rows: list[TimesheetRow]
    can_edit: bool


class BoardRow(ReadSchema):
    employee: EmployeeBrief
    status: DayStatus
    check_in_at: datetime | None
    check_out_at: datetime | None
    late_minutes: int


class AttendanceEdit(InputSchema):
    """HR tuzatishi. Vaqtlar — tashkilot vaqt mintaqasida."""

    employee_id: int
    date: date
    check_in: time | None = None
    check_out: time | None = None
    note: str | None = Field(None, max_length=1000)
