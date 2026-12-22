"""Hujjat fayllarini yaratish: matndan Word va PDF, tayyor `.docx` shablonni to'ldirish.

Matn belgilari (portaldagi ko'rinishi ham shunday — `DocumentText.tsx`):

    # Sarlavha          — o'rtada, qalin
    ## Kichik sarlavha  — chapda, qalin
    > matn              — o'ngda
    - band              — ro'yxat
    **qalin**
    Direktor || A. Karimov   — bir qatorda: chapda va o'ngda (imzo uchun)

`{{nom}}` — o'zgaruvchi. Qiymatlar bir martada qo'yiladi: qiymat ichidagi `{{...}}` ishlamaydi.
"""

import io
import re
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from docx import Document as open_docx
from docx.document import Document as DocxDocument
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from docx.table import Table
from docx.text.paragraph import Paragraph
from fpdf import FPDF

from app.core.exceptions import BadRequest

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
FONTS = Path(__file__).resolve().parent.parent / "fonts"
PLACEHOLDER = re.compile(r"\{\{\s*([\w'ʻʼ‘’]+)\s*\}\}")
BOLD = re.compile(r"\*\*(.+?)\*\*")
MAX_UNPACKED = 100 * 1024 * 1024  # .docx — zip: ochilgandagi hajmi ham cheklanadi


# ── O'zgaruvchilar ──


def placeholders(text: str) -> list[str]:
    """Matndagi o'zgaruvchilar (takrorsiz, uchrash tartibida, kichik harflarda)."""
    return list(dict.fromkeys(m.group(1).lower() for m in PLACEHOLDER.finditer(text)))


def fill(text: str, values: dict[str, str]) -> str:
    """Ma'lum o'zgaruvchilarni qiymati bilan almashtiradi, noma'lumlarini qoldiradi."""
    return PLACEHOLDER.sub(lambda m: values.get(m.group(1).lower(), m.group(0)), text)


# ── Matn tuzilishi ──


@dataclass(frozen=True)
class Line:
    kind: str  # title | heading | right | bullet | split | text | blank
    text: str
    right: str = ""


def parse(body: str) -> list[Line]:
    lines = []
    for raw in body.replace("\r\n", "\n").split("\n"):
        text = raw.strip()
        if not text:
            lines.append(Line("blank", ""))
        elif text.startswith("## "):
            lines.append(Line("heading", text[3:].strip()))
        elif text.startswith("# "):
            lines.append(Line("title", text[2:].strip()))
        elif text.startswith("> "):
            lines.append(Line("right", text[2:].strip()))
        elif text.startswith("- "):
            lines.append(Line("bullet", text[2:].strip()))
        elif "||" in text:
            left, _, right = text.partition("||")
            lines.append(Line("split", left.strip(), right.strip()))
        else:
            lines.append(Line("text", text))
    return lines


def _runs(text: str) -> Iterator[tuple[str, bool]]:
    """Matnni (bo'lak, qalinmi) juftliklariga ajratadi."""
    for index, part in enumerate(BOLD.split(text)):
        if part:
            yield part, index % 2 == 1


# ── Word ──


def to_docx(body: str) -> bytes:
    doc = open_docx()
    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.left_margin, section.right_margin = Cm(3), Cm(1.5)
    section.top_margin = section.bottom_margin = Cm(2)
    style = doc.styles["Normal"]
    style.font.name = "Times New Roman"
    style.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    style.font.size = Pt(12)
    style.paragraph_format.space_after = Pt(4)
    width = section.page_width - section.left_margin - section.right_margin

    for line in parse(body):
        paragraph = doc.add_paragraph(style="List Bullet" if line.kind == "bullet" else None)
        if line.kind == "blank":
            continue
        for text, bold in _runs(line.text):
            run = paragraph.add_run(text)
            run.bold = bold or line.kind in ("title", "heading")
            if line.kind == "title":
                run.font.size = Pt(14)
        if line.kind == "title":
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif line.kind == "right":
            paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        elif line.kind == "text":
            paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        elif line.kind == "split":
            paragraph.paragraph_format.tab_stops.add_tab_stop(width, WD_TAB_ALIGNMENT.RIGHT)
            paragraph.add_run("\t")
            for text, bold in _runs(line.right):
                paragraph.add_run(text).bold = bold
    return _save(doc)


def _save(doc: DocxDocument) -> bytes:
    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def _open(content: bytes) -> DocxDocument:
    """Yuklangan faylni ochadi; Word hujjati bo'lmasa — tushunarli xato."""
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            if sum(i.file_size for i in archive.infolist()) > MAX_UNPACKED:
                raise BadRequest("document.invalid_docx")
        return open_docx(io.BytesIO(content))
    except BadRequest:
        raise
    except Exception as exc:  # buzilgan arxiv yoki boshqa turdagi fayl
        raise BadRequest("document.invalid_docx") from exc


def _table_paragraphs(table: Table) -> Iterator[Paragraph]:
    seen = set()  # birlashtirilgan katak bir necha marta qaytadi
    for row in table.rows:
        for cell in row.cells:
            if cell._tc in seen:
                continue
            seen.add(cell._tc)
            yield from cell.paragraphs
            for nested in cell.tables:
                yield from _table_paragraphs(nested)


def _paragraphs(doc: DocxDocument) -> Iterator[Paragraph]:
    parts = [doc]
    for section in doc.sections:
        parts += [section.header, section.footer]
        if section.different_first_page_header_footer:
            parts += [section.first_page_header, section.first_page_footer]
    for part in parts:
        yield from part.paragraphs
        for table in part.tables:
            yield from _table_paragraphs(table)


def _fill_paragraph(paragraph: Paragraph, values: dict[str, str]) -> None:
    """Word bitta `{{nom}}` ni bir necha bo'lakka (run) bo'lib saqlashi mumkin. Qiymat
    o'zgaruvchi boshlangan bo'lakka yoziladi — uning shrifti va qalinligi saqlanadi."""
    runs = paragraph.runs
    full = "".join(r.text for r in runs)
    for match in reversed(list(PLACEHOLDER.finditer(full))):
        value = values.get(match.group(1).lower())
        if value is None:
            continue
        position, placed = 0, False
        for run in runs:
            text = run.text
            start, end = position, position + len(text)
            position = end
            if end <= match.start() or start >= match.end():
                continue
            before = text[: max(match.start() - start, 0)]
            after = text[match.end() - start :] if match.end() < end else ""
            run.text = before + ("" if placed else value) + after
            placed = True


def fill_docx(content: bytes, values: dict[str, str]) -> bytes:
    doc = _open(content)
    for paragraph in _paragraphs(doc):
        if "{{" in paragraph.text:
            _fill_paragraph(paragraph, values)
    return _save(doc)


def docx_text(content: bytes) -> str:
    """Faylning matni — o'zgaruvchilarni topish va portalda ko'rsatish uchun."""
    return "\n".join(p.text for p in _paragraphs(_open(content)))


# ── PDF ──


@cache
def _font_files() -> tuple[tuple[str, Path], ...]:
    return (
        ("", FONTS / "LiberationSerif-Regular.ttf"),
        ("B", FONTS / "LiberationSerif-Bold.ttf"),
        ("I", FONTS / "LiberationSerif-Italic.ttf"),
    )


class Pdf(FPDF):
    """Kirill va o'zbek harflari bor shrift bilan. Markdown'dan faqat `**qalin**` ishlaydi:
    imzo chizig'idagi `____` tagiga chizish deb tushunilmasin."""

    MARKDOWN_ITALICS_MARKER = "\x01\x01"
    MARKDOWN_UNDERLINE_MARKER = "\x02\x02"
    MARKDOWN_STRIKETHROUGH_MARKER = "\x03\x03"

    def __init__(self, orientation: str = "portrait") -> None:
        super().__init__(orientation=orientation, format="A4")  # type: ignore[arg-type]
        for style, path in _font_files():
            self.add_font("Serif", style, path)  # type: ignore[arg-type]
        self.set_font("Serif", size=12)


def to_pdf(body: str, title: str = "") -> bytes:
    pdf = Pdf()
    pdf.set_title(title)
    pdf.set_margins(30, 20, 15)
    pdf.set_auto_page_break(True, 20)
    pdf.add_page()
    height = 6
    for line in parse(body):
        if line.kind == "blank":
            pdf.ln(4)
            continue
        size = 14 if line.kind == "title" else 12
        pdf.set_font("Serif", "B" if line.kind in ("title", "heading") else "", size)
        text = BOLD.sub(r"\1", line.text) if line.kind in ("title", "heading") else line.text
        if line.kind == "split":
            half = pdf.epw / 2
            top = pdf.get_y()
            pdf.multi_cell(
                half - 4, height, line.text, align="L", markdown=True, new_x="RIGHT", new_y="NEXT"
            )
            bottom = pdf.get_y()
            if bottom < top:  # chap ustun yangi sahifaga o'tdi
                top = pdf.t_margin
            pdf.set_xy(pdf.l_margin + half, top)
            pdf.multi_cell(
                half, height, line.right, align="R", markdown=True, new_x="LMARGIN", new_y="NEXT"
            )
            pdf.set_y(max(bottom, pdf.get_y()))
            continue
        align = {"title": "C", "heading": "L", "right": "R", "bullet": "L"}.get(line.kind, "J")
        if line.kind == "bullet":
            text = f"•  {text}"
            pdf.set_x(pdf.l_margin + 6)
        pdf.multi_cell(0, height, text, align=align, markdown=True, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(1)
    return bytes(pdf.output())


def table_pdf(title: str, subtitle: str, header: list[str], rows: list[list[str]]) -> bytes:
    """Oddiy jadvalli varaq (masalan, tanishuv varaqasi). Birinchi ustun — tor (№)."""
    pdf = Pdf()
    pdf.set_title(title)
    pdf.set_margins(20, 20, 15)
    pdf.add_page()
    pdf.set_font("Serif", "B", 14)
    pdf.multi_cell(0, 7, title, align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Serif", "", 11)
    pdf.multi_cell(0, 6, subtitle, align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(5)
    widths = (1, *([5] + [3] * (len(header) - 2)))
    with pdf.table(col_widths=widths, line_height=6, text_align="LEFT") as table:
        for data in (header, *rows):
            row = table.row()
            for cell in data:
                row.cell(cell)
    return bytes(pdf.output())
