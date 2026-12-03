"""Oylik tabel — Excel (.xlsx)."""

import io

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app.core.i18n import t
from app.modules.attendance.schemas import DayCell, Timesheet

# Tabel kodlari (qisqa harflar) — har bir til uchun i18n'da: `timesheet.code.<status>`
FILL = {
    "weekend": "E2E8F0",
    "holiday": "FECACA",
    "vacation": "BFDBFE",
    "unpaid": "DDD6FE",
    "sick": "FDE68A",
    "trip": "A7F3D0",
    "remote": "CFFAFE",
    "absent": "FCA5A5",
}
TOTAL_KEYS = ("worked_days", "hours", "late", "absent", "vacation", "sick", "trip", "unpaid")


def _value(cell: DayCell, lang: str) -> str | float:
    if cell.status == "present":
        return cell.hours if cell.hours is not None else t("timesheet.code.present", lang)
    if cell.status == "none":
        return ""
    return t(f"timesheet.code.{cell.status}", lang)


def build(sheet_data: Timesheet, lang: str, title: str) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = f"{sheet_data.year}-{sheet_data.month:02d}"
    thin = Side(style="thin", color="CBD5E1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    bold = Font(bold=True)
    center = Alignment(horizontal="center", vertical="center")

    ws.cell(row=1, column=1, value=title).font = Font(bold=True, size=13)
    ws.cell(
        row=2,
        column=1,
        value=t("timesheet.workdays", lang, count=sheet_data.workdays),
    )
    header = 4
    fixed = [
        t("timesheet.col.no", lang),
        t("timesheet.col.employee", lang),
        t("timesheet.col.position", lang),
    ]
    for col, text in enumerate(fixed, start=1):
        cell = ws.cell(row=header, column=col, value=text)
        cell.font, cell.border, cell.alignment = bold, border, center
    first_day_col = len(fixed) + 1
    for i, (day, kind) in enumerate(zip(sheet_data.days, sheet_data.day_kinds, strict=True)):
        cell = ws.cell(row=header, column=first_day_col + i, value=day.day)
        cell.font, cell.border, cell.alignment = bold, border, center
        if kind in ("weekend", "holiday", "dayoff"):
            cell.fill = PatternFill(
                "solid", fgColor=FILL["holiday" if kind == "holiday" else "weekend"]
            )
    totals_col = first_day_col + len(sheet_data.days)
    for j, key in enumerate(TOTAL_KEYS):
        cell = ws.cell(row=header, column=totals_col + j, value=t(f"timesheet.total.{key}", lang))
        cell.font, cell.border = bold, border
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    for n, row in enumerate(sheet_data.rows, start=1):
        r = header + n
        for col, value in enumerate(
            (n, row.employee.full_name, row.employee.position or ""), start=1
        ):
            ws.cell(row=r, column=col, value=value).border = border
        for i, day_cell in enumerate(row.cells):
            cell = ws.cell(row=r, column=first_day_col + i, value=_value(day_cell, lang))
            cell.border, cell.alignment = border, center
            color = FILL.get(day_cell.status)
            if day_cell.status == "present" and day_cell.late_minutes:
                color = "FEF3C7"
            if color:
                cell.fill = PatternFill("solid", fgColor=color)
        totals = row.totals.model_dump()
        for j, key in enumerate(TOTAL_KEYS):
            cell = ws.cell(row=r, column=totals_col + j, value=totals[key])
            cell.border, cell.alignment = border, center
            cell.font = bold

    legend_row = header + len(sheet_data.rows) + 2
    ws.cell(row=legend_row, column=2, value=t("timesheet.legend", lang)).font = bold
    for k, status in enumerate(
        ("present", "remote", "vacation", "unpaid", "sick", "trip", "absent", "holiday", "weekend")
    ):
        ws.cell(
            row=legend_row + 1 + k,
            column=2,
            value=f"{t(f'timesheet.code.{status}', lang)} — "
            f"{t(f'timesheet.status.{status}', lang)}",
        )
    ws.cell(row=legend_row + 11, column=2, value=t("timesheet.hours_note", lang))

    ws.column_dimensions["A"].width = 5
    ws.column_dimensions["B"].width = 32
    ws.column_dimensions["C"].width = 22
    for i in range(len(sheet_data.days)):
        ws.column_dimensions[get_column_letter(first_day_col + i)].width = 5
    for j in range(len(TOTAL_KEYS)):
        ws.column_dimensions[get_column_letter(totals_col + j)].width = 10
    ws.row_dimensions[header].height = 42
    ws.freeze_panes = ws.cell(row=header + 1, column=first_day_col)

    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()
