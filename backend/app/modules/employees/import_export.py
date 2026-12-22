"""Xodimlarni Excel (.xlsx) orqali import va eksport qilish.

Import qoidalari:
- Ustunlar sarlavha nomi bo'yicha topiladi (uz yoki ru nomi, yoki maydon kodi), tartib muhim emas.
- Xodim avval tabel raqami, keyin JSHSHIR bo'yicha qidiriladi: topilsa yangilanadi, aks holda
  yangi xodim yaratiladi. Bo'sh katakchalar mavjud ma'lumotni o'chirmaydi.
- Bo'lim va lavozim nomi bo'yicha topiladi, yo'q bo'lsa avtomatik yaratiladi.
- Har bir qator alohida tekshiriladi: xato qatorlar o'tkazib yuboriladi va hisobotda ko'rsatiladi.
- `dry_run=True` — faqat tekshirish, bazaga hech narsa yozilmaydi.
"""

import io
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from pydantic import ValidationError
from sqlalchemy import Select, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import AppError, BadRequest
from app.core.i18n import t
from app.modules.employees import service
from app.modules.employees.enums import (
    ENUM_LABELS,
    EducationLevel,
    EmploymentStatus,
    EmploymentType,
    Gender,
    MaritalStatus,
    MilitaryStatus,
    enum_label,
    parse_enum,
)
from app.modules.employees.models import Employee
from app.modules.employees.schemas import EmployeeCreate, EmployeeUpdate, ImportReport
from app.modules.organization.models import Branch, Department, Position
from app.modules.users.models import User

XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
MAX_ERRORS = 300


@dataclass(frozen=True)
class Column:
    key: str
    uz: str
    ru: str
    kind: str = (
        "str"  # str | date | int | decimal | enum | branch | department | position | manager
    )
    enum: type[StrEnum] | None = None
    required: bool = False
    width: int = 18

    def label(self, lang: str) -> str:
        return self.ru if lang == "ru" else self.uz


def _e(key: str, uz: str, ru: str, enum: type[StrEnum]) -> Column:
    return Column(key, uz, ru, "enum", enum, width=20)


COLUMNS: tuple[Column, ...] = (
    Column("employee_number", "Tabel raqami", "Табельный номер", width=14),
    Column("last_name", "Familiya", "Фамилия", required=True),
    Column("first_name", "Ism", "Имя", required=True),
    Column("middle_name", "Otasining ismi", "Отчество", width=20),
    _e("gender", "Jinsi", "Пол", Gender),
    Column("birth_date", "Tug'ilgan sana", "Дата рождения", "date", width=14),
    Column("birth_place", "Tug'ilgan joyi", "Место рождения"),
    Column("nationality", "Millati", "Национальность"),
    Column("citizenship", "Fuqaroligi", "Гражданство"),
    _e("marital_status", "Oilaviy holati", "Семейное положение", MaritalStatus),
    Column("children_count", "Farzandlar soni", "Количество детей", "int", width=12),
    Column("pinfl", "JSHSHIR", "ПИНФЛ", width=17),
    Column("inn", "STIR (INN)", "ИНН", width=12),
    Column("passport_series", "Pasport seriyasi", "Серия паспорта", width=10),
    Column("passport_number", "Pasport raqami", "Номер паспорта", width=12),
    Column("passport_issued_by", "Pasport kim tomonidan berilgan", "Кем выдан паспорт", width=28),
    Column(
        "passport_issued_date", "Pasport berilgan sana", "Дата выдачи паспорта", "date", width=14
    ),
    Column(
        "passport_expiry_date",
        "Pasport amal qilish muddati",
        "Срок действия паспорта",
        "date",
        width=14,
    ),
    Column("phone", "Telefon", "Телефон", width=16),
    Column("phone_secondary", "Qo'shimcha telefon", "Доп. телефон", width=16),
    Column("work_phone", "Ish telefoni", "Рабочий телефон", width=16),
    Column("internal_phone", "Ichki raqam", "Внутренний номер", width=10),
    Column("email", "Ish emaili", "Рабочий email", width=24),
    Column("personal_email", "Shaxsiy email", "Личный email", width=24),
    Column("telegram_username", "Telegram", "Telegram", width=16),
    Column("region", "Viloyat", "Область"),
    Column("district", "Tuman / shahar", "Район / город"),
    Column("address_registered", "Doimiy manzil", "Адрес прописки", width=30),
    Column("address_actual", "Yashash manzili", "Фактический адрес", width=30),
    Column("branch", "Filial", "Филиал", "branch", width=20),
    Column("department", "Bo'lim", "Отдел", "department", width=26),
    Column("position", "Lavozim", "Должность", "position", width=26),
    Column("manager", "Rahbar (tabel raqami)", "Руководитель (таб. номер)", "manager", width=14),
    _e("employment_type", "Bandlik turi", "Тип занятости", EmploymentType),
    _e("employment_status", "Holati", "Статус", EmploymentStatus),
    Column("hire_date", "Ishga kirgan sana", "Дата приёма", "date", width=14),
    Column("probation_end_date", "Sinov muddati tugashi", "Окончание исп. срока", "date", width=14),
    Column("contract_number", "Shartnoma raqami", "Номер договора", width=14),
    Column("contract_date", "Shartnoma sanasi", "Дата договора", "date", width=14),
    Column("contract_end_date", "Shartnoma tugash sanasi", "Окончание договора", "date", width=14),
    Column("work_schedule", "Ish tartibi", "График работы"),
    Column("rate", "Stavka", "Ставка", "decimal", width=8),
    Column("salary", "Maosh", "Оклад", "decimal", width=14),
    Column("salary_currency", "Valyuta", "Валюта", width=8),
    Column("office_location", "Xona / kabinet", "Кабинет", width=12),
    Column("dismissal_date", "Ishdan bo'shagan sana", "Дата увольнения", "date", width=14),
    Column("dismissal_reason", "Bo'shash sababi", "Причина увольнения", width=24),
    _e("education_level", "Ma'lumoti", "Образование", EducationLevel),
    Column("education_institution", "O'quv muassasasi", "Учебное заведение", width=28),
    Column("specialty", "Mutaxassisligi", "Специальность", width=24),
    Column("graduation_year", "Tamomlagan yili", "Год окончания", "int", width=10),
    Column("academic_degree", "Ilmiy daraja", "Учёная степень"),
    Column("languages", "Biladigan tillari", "Знание языков", width=22),
    Column("bank_name", "Bank", "Банк", width=24),
    Column("bank_account", "Hisob raqami", "Расчётный счёт", width=24),
    Column("bank_mfo", "Bank MFO", "МФО банка", width=10),
    _e("military_status", "Harbiy hisob", "Воинский учёт", MilitaryStatus),
    Column("military_rank", "Harbiy unvon", "Воинское звание"),
    Column("emergency_contact_name", "Favqulodda aloqa: ism", "Экстренный контакт: имя", width=24),
    Column(
        "emergency_contact_phone",
        "Favqulodda aloqa: telefon",
        "Экстренный контакт: телефон",
        width=16,
    ),
    Column(
        "emergency_contact_relation", "Favqulodda aloqa: kimi", "Экстренный контакт: кем приходится"
    ),
    Column("notes", "Izoh", "Примечание", width=30),
)

REF_KINDS = {"branch", "department", "position", "manager"}


def _header_map() -> dict[str, Column]:
    mapping: dict[str, Column] = {}
    for col in COLUMNS:
        for name in (col.key, col.uz, col.ru):
            mapping[_norm(name)] = col
    return mapping


def _norm(value: Any) -> str:
    return str(value or "").replace("*", "").strip().lower()


# ── Shablon va eksport ──


def _new_sheet(lang: str) -> tuple[Workbook, Any]:
    wb = Workbook()
    ws = wb.active
    ws.title = "Сотрудники" if lang == "ru" else "Xodimlar"
    header_fill = PatternFill("solid", fgColor="1E40AF")
    for idx, col in enumerate(COLUMNS, start=1):
        cell = ws.cell(row=1, column=idx, value=col.label(lang) + (" *" if col.required else ""))
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = header_fill
        cell.alignment = Alignment(vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(idx)].width = col.width
    ws.row_dimensions[1].height = 32
    ws.freeze_panes = "D2"
    return wb, ws


async def build_template(session: AsyncSession, lang: str) -> bytes:
    """Bo'sh shablon: sarlavhalar, tanlov ro'yxatlari va yo'riqnoma."""
    wb, ws = _new_sheet(lang)
    lists = wb.create_sheet("_lists")
    lists.sheet_state = "hidden"

    name_attr = "name_ru" if lang == "ru" else "name_uz"
    branches = [getattr(b, name_attr) or b.name_uz for b in await session.scalars(select(Branch))]
    departments = [
        getattr(d, name_attr) or d.name_uz for d in await session.scalars(select(Department))
    ]
    positions = [
        (p.title_ru if lang == "ru" else p.title_uz) or p.title_uz
        for p in await session.scalars(select(Position))
    ]

    list_col = 0
    for idx, col in enumerate(COLUMNS, start=1):
        if col.kind == "enum" and col.enum:
            values = [lbl[1] if lang == "ru" else lbl[0] for lbl in ENUM_LABELS[col.enum].values()]
            strict = True
        elif col.kind in ("branch", "department", "position"):
            values = {"branch": branches, "department": departments, "position": positions}[
                col.kind
            ]
            strict = col.kind == "branch"
        else:
            continue
        if not values:
            continue
        list_col += 1
        letter = get_column_letter(list_col)
        for row, value in enumerate(values, start=1):
            lists.cell(row=row, column=list_col, value=value)
        dv = DataValidation(
            type="list",
            formula1=f"'_lists'!${letter}$1:${letter}${len(values)}",
            allow_blank=True,
            showErrorMessage=strict,
        )
        ws.add_data_validation(dv)
        dv.add(f"{get_column_letter(idx)}2:{get_column_letter(idx)}{settings.import_max_rows + 1}")

    help_ws = wb.create_sheet("Инструкция" if lang == "ru" else "Yo'riqnoma")
    help_ws.column_dimensions["A"].width = 110
    for row, line in enumerate(_instructions(lang), start=1):
        help_ws.cell(row=row, column=1, value=line).alignment = Alignment(wrap_text=True)
    help_ws.cell(row=1, column=1).font = Font(bold=True, size=13)
    return _save(wb)


def _instructions(lang: str) -> list[str]:
    if lang == "ru":
        return [
            "Как заполнять шаблон",
            "• Обязательные столбцы отмечены звёздочкой (*): Фамилия, Имя.",
            "• Даты пишите в формате ДД.ММ.ГГГГ (например, 15.03.1990).",
            "• Если сотрудник с таким табельным номером или ПИНФЛ уже есть — его данные обновятся.",
            "• Пустые ячейки не стирают существующие данные.",
            "• Отдел и должность ищутся по названию; если их нет — будут созданы автоматически.",
            "• Руководителя укажите табельным номером.",
            "• ПИНФЛ — 14 цифр, ИНН — 9 цифр, расчётный счёт — 20 цифр, МФО — 5 цифр.",
        ]
    return [
        "Shablonni to'ldirish bo'yicha yo'riqnoma",
        "• Majburiy ustunlar yulduzcha (*) bilan belgilangan: Familiya, Ism.",
        "• Sanalarni KK.OO.YYYY formatida yozing (masalan, 15.03.1990).",
        "• Tabel raqami yoki JSHSHIR bo'yicha xodim topilsa — ma'lumotlari yangilanadi.",
        "• Bo'sh katakchalar mavjud ma'lumotni o'chirmaydi.",
        "• Bo'lim va lavozim nomi bo'yicha topiladi; yo'q bo'lsa avtomatik yaratiladi.",
        "• Rahbarni tabel raqami orqali ko'rsating.",
        "• JSHSHIR — 14 ta raqam, STIR — 9 ta, hisob raqami — 20 ta, MFO — 5 ta raqam.",
    ]


async def export_employees(session: AsyncSession, stmt: Select, lang: str) -> bytes:
    """Filtrlangan xodimlarni shablon bilan bir xil formatda eksport qiladi."""
    wb, ws = _new_sheet(lang)
    employees = (await session.scalars(stmt)).unique().all()
    for row, emp in enumerate(employees, start=2):
        for idx, col in enumerate(COLUMNS, start=1):
            value = _export_value(emp, col, lang)
            cell = ws.cell(row=row, column=idx, value=value)
            if isinstance(value, date):
                cell.number_format = "DD.MM.YYYY"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(COLUMNS))}{max(len(employees) + 1, 2)}"
    return _save(wb)


def _export_value(emp: Employee, col: Column, lang: str) -> Any:
    ru = lang == "ru"
    if col.kind == "branch":
        return ((emp.branch.name_ru if ru else None) or emp.branch.name_uz) if emp.branch else None
    if col.kind == "department":
        dep = emp.department
        return ((dep.name_ru if ru else None) or dep.name_uz) if dep else None
    if col.kind == "position":
        pos = emp.position
        return ((pos.title_ru if ru else None) or pos.title_uz) if pos else None
    if col.kind == "manager":
        return emp.manager.employee_number if emp.manager else None
    value = getattr(emp, col.key)
    if col.kind == "enum" and col.enum:
        return enum_label(col.enum, value, lang)
    if isinstance(value, Decimal):
        return float(value)
    return value


def _save(wb: Workbook) -> bytes:
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


# ── Import ──


class RowError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def _parse_date(raw: Any, label: str, lang: str) -> date:
    if isinstance(raw, datetime):
        return raw.date()
    if isinstance(raw, date):
        return raw
    text = str(raw).strip()
    for fmt in ("%d.%m.%Y", "%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise RowError(t("import.invalid_date", lang, field=label))


def _parse_number(raw: Any, col: Column, lang: str) -> int | Decimal:
    label = col.label(lang)
    try:
        if isinstance(raw, (int, float)):
            number = Decimal(str(raw))
        else:
            number = Decimal(str(raw).replace(" ", "").replace(" ", "").replace(",", "."))
    except InvalidOperation as exc:
        raise RowError(t("import.invalid_number", lang, field=label)) from exc
    if col.kind == "int":
        if number != number.to_integral_value():
            raise RowError(t("import.invalid_number", lang, field=label))
        return int(number)
    return number


def _as_text(raw: Any) -> str:
    """Excel ba'zan raqamlarni float qilib beradi (12345.0) — butun songa keltiramiz."""
    if isinstance(raw, float) and raw.is_integer():
        return str(int(raw))
    if isinstance(raw, datetime):
        return raw.date().isoformat()
    return str(raw).strip()


class _Refs:
    """Filial, bo'lim, lavozim va rahbarlarni nomi bo'yicha topish (kesh bilan)."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.branches: dict[str, int] = {}
        self.departments: dict[str, int] = {}
        self.positions: dict[str, int] = {}
        self.managers: dict[str, int] = {}

    async def load(self) -> None:
        for b in await self.session.scalars(select(Branch)):
            self._put(self.branches, b.id, b.name_uz, b.name_ru, b.code)
        for d in await self.session.scalars(select(Department)):
            self._put(self.departments, d.id, d.name_uz, d.name_ru, d.code)
        for p in await self.session.scalars(select(Position)):
            self._put(self.positions, p.id, p.title_uz, p.title_ru, p.code)
        rows = await self.session.execute(
            select(Employee.employee_number, Employee.id).where(
                Employee.employee_number.is_not(None), Employee.deleted_at.is_(None)
            )
        )
        self.managers = {_norm(num): emp_id for num, emp_id in rows.all()}

    def snapshot(self) -> tuple[dict[str, int], ...]:
        return (dict(self.departments), dict(self.positions), dict(self.managers))

    def restore(self, snap: tuple[dict[str, int], ...]) -> None:
        """Xato qatorda yaratilgan bo'lim/lavozimlarni keshdan olib tashlaydi."""
        self.departments, self.positions, self.managers = (dict(d) for d in snap)

    @staticmethod
    def _put(target: dict[str, int], obj_id: int, *names: str | None) -> None:
        for name in names:
            if name:
                target[_norm(name)] = obj_id

    async def resolve(self, kind: str, raw: str, lang: str, department_id: int | None) -> int:
        key = _norm(raw)
        if kind == "branch":
            if key not in self.branches:
                raise RowError(t("import.unknown_branch", lang, value=raw))
            return self.branches[key]
        if kind == "manager":
            if key not in self.managers:
                raise RowError(t("import.unknown_manager", lang, value=raw))
            return self.managers[key]
        if kind == "department":
            if key not in self.departments:
                obj = (
                    Department(name_uz=raw)
                    if lang != "ru"
                    else Department(name_uz=raw, name_ru=raw)
                )
                self.session.add(obj)
                await self.session.flush()
                self.departments[key] = obj.id
            return self.departments[key]
        # position
        if key not in self.positions:
            obj = Position(title_uz=raw, department_id=department_id)
            if lang == "ru":
                obj.title_ru = raw
            self.session.add(obj)
            await self.session.flush()
            self.positions[key] = obj.id
        return self.positions[key]


def _read_rows(content: bytes, lang: str) -> tuple[list[Column | None], list[tuple[int, tuple]]]:
    try:
        wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except Exception as exc:  # openpyxl turli xil xato tashlaydi
        raise BadRequest("import.invalid_file") from exc
    ws = wb.worksheets[0]
    rows = ws.iter_rows(values_only=True)
    header = next(rows, None)
    if not header:
        raise BadRequest("import.no_header")
    mapping = _header_map()
    columns = [mapping.get(_norm(h)) for h in header]
    found = {c.key for c in columns if c}
    missing = [c.label(lang) for c in COLUMNS if c.required and c.key not in found]
    if missing:
        raise BadRequest("import.missing_columns", columns=", ".join(missing))

    data: list[tuple[int, tuple]] = []
    for number, values in enumerate(rows, start=2):
        if not any(v not in (None, "") for v in values):
            continue
        data.append((number, values))
        if len(data) > settings.import_max_rows:
            raise BadRequest("import.too_many_rows", max=settings.import_max_rows)
    wb.close()
    return columns, data


async def _parse_row(
    columns: list[Column | None], values: tuple, refs: _Refs, lang: str
) -> dict[str, Any]:
    """Bitta qatorni EmployeeFields uchun lug'atga aylantiradi."""
    data: dict[str, Any] = {}
    deferred: list[tuple[Column, str]] = []
    for col, raw in zip(columns, values, strict=False):
        if col is None or raw is None or (isinstance(raw, str) and not raw.strip()):
            continue
        label = col.label(lang)
        if col.kind == "date":
            data[col.key] = _parse_date(raw, label, lang)
        elif col.kind in ("int", "decimal"):
            data[col.key] = _parse_number(raw, col, lang)
        elif col.kind == "enum" and col.enum:
            value = parse_enum(col.enum, _as_text(raw))
            if value is None:
                raise RowError(t("import.invalid_choice", lang, field=label, value=raw))
            data[col.key] = value
        elif col.kind in REF_KINDS:
            deferred.append((col, _as_text(raw)))
        else:
            data[col.key] = _as_text(raw)

    # Lavozim bo'limga bog'lanishi uchun avval bo'lim aniqlanadi
    order = {"branch": 0, "department": 1, "position": 2, "manager": 3}
    for col, text in sorted(deferred, key=lambda item: order[item[0].kind]):
        data[f"{col.kind}_id"] = await refs.resolve(col.kind, text, lang, data.get("department_id"))
    return data


def _validation_message(exc: ValidationError, lang: str) -> str:
    labels = {c.key: c.label(lang) for c in COLUMNS}
    labels.update({f"{k}_id": labels[k] for k in ("branch", "department", "position", "manager")})
    parts = []
    for err in exc.errors()[:3]:
        field = str(err["loc"][0]) if err.get("loc") else ""
        label = labels.get(field, field)
        if err.get("type") == "missing":
            parts.append(t("import.required", lang, field=label))
        else:
            parts.append(t("import.invalid_value", lang, field=label))
    return "; ".join(parts)


def _error_message(exc: Exception, lang: str) -> str:
    if isinstance(exc, RowError):
        return exc.message
    if isinstance(exc, ValidationError):
        return _validation_message(exc, lang)
    if isinstance(exc, AppError):
        return t(exc.code, lang, **exc.params)
    return t("import.duplicate", lang)


async def _find_existing(session: AsyncSession, data: dict[str, Any]) -> int | None:
    for field in ("employee_number", "pinfl"):
        value = data.get(field)
        if value:
            found = await session.scalar(
                select(Employee.id).where(
                    getattr(Employee, field) == value, Employee.deleted_at.is_(None)
                )
            )
            if found:
                return found
    return None


async def import_employees(
    session: AsyncSession, actor: User, content: bytes, lang: str, dry_run: bool
) -> ImportReport:
    """Excel fayldan xodimlarni import qiladi (commit/rollback shu yerda)."""
    if len(content) > settings.import_max_file_mb * 1024 * 1024:
        raise BadRequest("import.too_large", max=settings.import_max_file_mb)
    columns, rows = _read_rows(content, lang)
    refs = _Refs(session)
    await refs.load()

    created = updated = 0
    errors: list[dict[str, Any]] = []
    for number, values in rows:
        snapshot = refs.snapshot()
        try:
            async with session.begin_nested():
                data = await _parse_row(columns, values, refs, lang)
                existing_id = await _find_existing(session, data)
                if existing_id:
                    await service.update_employee(
                        session, actor, existing_id, EmployeeUpdate(**data), partial=False
                    )
                    updated += 1
                else:
                    employee = await service.create_employee(session, actor, EmployeeCreate(**data))
                    if employee.employee_number:
                        refs.managers[_norm(employee.employee_number)] = employee.id
                    created += 1
        except (RowError, ValidationError, IntegrityError, AppError) as exc:
            refs.restore(snapshot)
            errors.append({"row": number, "message": _error_message(exc, lang)})

    if dry_run:
        await session.rollback()
    else:
        await session.commit()

    return ImportReport(
        total=len(rows),
        created=created,
        updated=updated,
        failed=len(errors),
        dry_run=dry_run,
        errors=errors[:MAX_ERRORS],
    )
