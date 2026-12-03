"""Ishlab chiqarish kalendari va tashkilotning ish tartibi."""

import ipaddress
from dataclasses import dataclass, field
from datetime import date, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import extract, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequest
from app.modules.attendance.models import CalendarDay, DayKind
from app.modules.attendance.schemas import RulesIn
from app.modules.organization.models import Organization

# Mehnat kodeksidagi o'zgarmas sanali bayramlar. Ramazon va Qurbon hayiti sanasi har yili
# alohida e'lon qilinadi — ular kalendarga qo'lda qo'shiladi.
FIXED_HOLIDAYS: tuple[tuple[int, int, str, str], ...] = (
    (1, 1, "Yangi yil", "Новый год"),
    (3, 8, "Xalqaro xotin-qizlar kuni", "Международный женский день"),
    (3, 21, "Navro'z bayrami", "Праздник Навруз"),
    (5, 9, "Xotira va qadrlash kuni", "День памяти и почестей"),
    (9, 1, "Mustaqillik kuni", "День независимости"),
    (10, 1, "O'qituvchi va murabbiylar kuni", "День учителей и наставников"),
    (12, 8, "Konstitutsiya kuni", "День Конституции"),
)

DEFAULT_START, DEFAULT_END = time(9, 0), time(18, 0)
DEFAULT_GRACE_MINUTES = 10


@dataclass(frozen=True)
class WorkRules:
    """Tashkilot sozlamalari: vaqt mintaqasi, ish haftasi, ish vaqti, davomat cheklovlari."""

    tz: ZoneInfo
    weekend: frozenset[int]  # date.weekday(): 5 — shanba, 6 — yakshanba
    work_week: str
    start: time
    end: time
    grace_minutes: int
    networks: tuple[str, ...]  # saytdan belgilash faqat shu tarmoqlardan (bo'sh — hamma joydan)
    telegram_allowed: bool

    @property
    def work_hours(self) -> str:
        return f"{self.start:%H:%M}-{self.end:%H:%M}"

    def ip_allowed(self, ip: str | None) -> bool:
        if not self.networks:
            return True
        if not ip:
            return False
        try:
            address = ipaddress.ip_address(ip)
        except ValueError:
            return False
        return any(address in ipaddress.ip_network(n, strict=False) for n in self.networks)


def _parse_hours(value: str | None) -> tuple[time, time]:
    try:
        start, end = (value or "").replace(" ", "").split("-")
        return time.fromisoformat(start), time.fromisoformat(end)
    except ValueError:
        return DEFAULT_START, DEFAULT_END


def weekend_for(work_week: str | None) -> frozenset[int]:
    return frozenset({6}) if (work_week or "").strip() == "6/1" else frozenset({5, 6})


async def load_rules(session: AsyncSession) -> WorkRules:
    org = await session.scalar(select(Organization).order_by(Organization.id).limit(1))
    settings = (org.settings if org else None) or {}
    try:
        tz = ZoneInfo(org.timezone if org and org.timezone else "Asia/Tashkent")
    except (ZoneInfoNotFoundError, ValueError):
        tz = ZoneInfo("Asia/Tashkent")
    start, end = _parse_hours(org.work_hours if org else None)
    grace = settings.get("late_grace_minutes")
    networks = settings.get("attendance_networks") or []
    return WorkRules(
        tz=tz,
        weekend=weekend_for(org.work_week if org else None),
        work_week="6/1" if org and (org.work_week or "").strip() == "6/1" else "5/2",
        start=start,
        end=end,
        grace_minutes=grace if isinstance(grace, int) and grace >= 0 else DEFAULT_GRACE_MINUTES,
        networks=tuple(str(n) for n in networks if isinstance(n, str)),
        telegram_allowed=settings.get("attendance_telegram", True) is not False,
    )


@dataclass
class WorkCalendar:
    weekend: frozenset[int]
    overrides: dict[date, CalendarDay] = field(default_factory=dict)

    @classmethod
    async def load(
        cls, session: AsyncSession, start: date, end: date, rules: WorkRules | None = None
    ) -> "WorkCalendar":
        rules = rules or await load_rules(session)
        rows = await session.scalars(
            select(CalendarDay).where(CalendarDay.date.between(start, end))
        )
        return cls(rules.weekend, {row.date: row for row in rows})

    def kind(self, day: date) -> str:
        """`work`, `weekend` yoki `DayKind` qiymati (holiday, dayoff, workday)."""
        override = self.overrides.get(day)
        if override is not None:
            return override.kind.value
        return "weekend" if day.weekday() in self.weekend else "work"

    def is_workday(self, day: date) -> bool:
        return self.kind(day) in ("work", DayKind.WORKDAY.value)

    def is_holiday(self, day: date) -> bool:
        return self.kind(day) == DayKind.HOLIDAY.value

    def leave_days(self, start: date, end: date) -> int:
        """Ta'til kunlari: kalendar kunlar, bayramlar kirmaydi (Mehnat kodeksi)."""
        return sum(1 for d in days_between(start, end) if not self.is_holiday(d))

    def workdays(self, start: date, end: date) -> int:
        return sum(1 for d in days_between(start, end) if self.is_workday(d))


def days_between(start: date, end: date):
    day = start
    while day <= end:
        yield day
        day += timedelta(days=1)


async def fill_fixed_holidays(session: AsyncSession, year: int) -> int:
    """Yilning o'zgarmas bayramlarini qo'shadi (shu sanada yozuv bo'lsa — tegmaydi)."""
    existing = set(
        await session.scalars(
            select(CalendarDay.date).where(extract("year", CalendarDay.date) == year)
        )
    )
    added = 0
    for month, day, name_uz, name_ru in FIXED_HOLIDAYS:
        when = date(year, month, day)
        if when not in existing:
            session.add(
                CalendarDay(date=when, kind=DayKind.HOLIDAY, name_uz=name_uz, name_ru=name_ru)
            )
            added += 1
    await session.flush()
    return added


async def ensure_years(session: AsyncSession, years: list[int]) -> None:
    """Kalendarida hech narsa yo'q yillar uchun o'zgarmas bayramlarni qo'shadi (`make seed`)."""
    for year in years:
        has_any = await session.scalar(
            select(CalendarDay.id).where(extract("year", CalendarDay.date) == year).limit(1)
        )
        if has_any is None:
            await fill_fixed_holidays(session, year)


# ── Kalendarni boshqarish ──


async def year_view(session: AsyncSession, year: int) -> dict:
    rules = await load_rules(session)
    start, end = date(year, 1, 1), date(year, 12, 31)
    cal = await WorkCalendar.load(session, start, end, rules)
    months = []
    for month in range(1, 13):
        first = date(year, month, 1)
        last = (date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)) - timedelta(1)
        months.append(
            {
                "month": month,
                "workdays": cal.workdays(first, last),
                "holidays": sum(1 for d in days_between(first, last) if cal.is_holiday(d)),
            }
        )
    return {
        "year": year,
        "work_week": rules.work_week,
        "weekend": sorted(rules.weekend),
        "days": sorted(cal.overrides.values(), key=lambda d: d.date),
        "months": months,
    }


async def save_day(
    session: AsyncSession, day: date, kind: DayKind, name_uz: str | None, name_ru: str | None
) -> CalendarDay:
    row = await session.scalar(select(CalendarDay).where(CalendarDay.date == day))
    if row is None:
        row = CalendarDay(date=day)
        session.add(row)
    row.kind, row.name_uz, row.name_ru = kind, name_uz, name_ru
    await session.flush()
    return row


async def delete_day(session: AsyncSession, day: date) -> None:
    row = await session.scalar(select(CalendarDay).where(CalendarDay.date == day))
    if row is not None:
        await session.delete(row)
        await session.flush()


async def rules_view(session: AsyncSession) -> dict:
    rules = await load_rules(session)
    org_settings = await session.scalar(
        select(Organization.settings).order_by(Organization.id).limit(1)
    )
    vacation = (org_settings or {}).get("vacation_days_per_year")
    return {
        "work_week": rules.work_week,
        "work_start": rules.start,
        "work_end": rules.end,
        "late_grace_minutes": rules.grace_minutes,
        "attendance_networks": list(rules.networks),
        "attendance_telegram": rules.telegram_allowed,
        "vacation_days_per_year": vacation if isinstance(vacation, int) and vacation > 0 else 21,
    }


async def save_rules(session: AsyncSession, data: "RulesIn") -> None:
    org = await session.scalar(select(Organization).order_by(Organization.id).limit(1))
    if org is None:
        raise BadRequest("attendance.no_organization")
    if data.work_end <= data.work_start:
        raise BadRequest("attendance.invalid_hours")
    org.work_week = data.work_week
    org.work_hours = f"{data.work_start:%H:%M}-{data.work_end:%H:%M}"
    # JSONB: yangi lug'at — o'zgarish SQLAlchemy'ga ko'rinsin
    org.settings = {
        **(org.settings or {}),
        "late_grace_minutes": data.late_grace_minutes,
        "attendance_networks": data.attendance_networks,
        "attendance_telegram": data.attendance_telegram,
        "vacation_days_per_year": data.vacation_days_per_year,
    }
    await session.flush()
