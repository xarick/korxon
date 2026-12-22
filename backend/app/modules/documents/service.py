"""Hujjatlar: shablonni to'ldirish, raqam berish, yuborish va «tanishdim»."""

import asyncio
from collections.abc import Callable
from datetime import date
from typing import Literal

from sqlalchemy import and_, exists, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core import docgen, files
from app.core.config import settings
from app.core.database import utcnow
from app.core.exceptions import BadRequest, Conflict, Forbidden, NotFound
from app.core.i18n import t
from app.core.permissions import Perm
from app.core.schemas import PageParams, apply_changes
from app.modules.access import audience
from app.modules.access.audience import AudienceIn
from app.modules.attachments import service as attachments
from app.modules.attachments.models import OwnerType
from app.modules.documents.models import (
    Document,
    DocumentKind,
    DocumentRecipient,
    DocumentStatus,
    DocumentTemplate,
)
from app.modules.documents.schemas import (
    DocumentCreate,
    DocumentDetail,
    DocumentRow,
    DocumentUpdate,
    RecipientRead,
    TemplateIn,
    TemplateRead,
    Variable,
)
from app.modules.employees.models import Employee
from app.modules.employees.service import Viewer, get_employee
from app.modules.notifications import service as notifications
from app.modules.notifications.models import Notification
from app.modules.organization.models import Organization
from app.modules.users.models import User

NUMBER_LOCK = 7_061_002  # pg advisory lock: ikki hujjatga bir xil raqam berilmasin
# Chiqarilganda ma'lum bo'ladigan o'zgaruvchilar — qoralamada ochiq turadi
LATE = ("raqam", "sana")


def _date(value: date | None) -> str:
    return f"{value:%d.%m.%Y}" if value else ""


def _money(employee: Employee) -> str:
    if employee.salary is None:
        return ""
    return f"{employee.salary:,.0f} {employee.salary_currency or 'UZS'}".replace(",", " ")


def _join(*parts: str | None, sep: str = " ") -> str:
    return sep.join(p for p in parts if p)


# Shablonda ishlatiladigan o'zgaruvchilar. Izohlari — i18n: `document.var.<kalit>`
EMPLOYEE_VARS: dict[str, Callable[[Employee], str | None]] = {
    "xodim": lambda e: e.full_name,
    "familiya": lambda e: e.last_name,
    "ism": lambda e: e.first_name,
    "sharif": lambda e: e.middle_name,
    "tabel": lambda e: e.employee_number,
    "lavozim": lambda e: e.position.title_uz if e.position else "",
    "lavozim_ru": lambda e: (e.position.title_ru or e.position.title_uz) if e.position else "",
    "bolim": lambda e: e.department.name_uz if e.department else "",
    "bolim_ru": lambda e: (e.department.name_ru or e.department.name_uz) if e.department else "",
    "filial": lambda e: e.branch.name_uz if e.branch else "",
    "tugilgan_sana": lambda e: _date(e.birth_date),
    "pasport": lambda e: _join(e.passport_series, e.passport_number),
    "pasport_bergan": lambda e: _join(
        e.passport_issued_by, _date(e.passport_issued_date), sep=", "
    ),
    "jshshir": lambda e: e.pinfl,
    "manzil": lambda e: e.address_registered or e.address_actual,
    "telefon": lambda e: e.phone,
    "ishga_kirgan": lambda e: _date(e.hire_date),
    "boshagan": lambda e: _date(e.dismissal_date),
    "shartnoma_raqami": lambda e: e.contract_number,
    "shartnoma_sanasi": lambda e: _date(e.contract_date),
    "shartnoma_tugashi": lambda e: _date(e.contract_end_date),
    "maosh": _money,
}
ORG_VARS: dict[str, Callable[[Organization], str | None]] = {
    "tashkilot": lambda o: o.name_uz,
    "tashkilot_ru": lambda o: o.name_ru or o.name_uz,
    "rahbar": lambda o: o.director_name,
    "stir": lambda o: o.inn,
    "tashkilot_manzili": lambda o: o.address_legal or o.address_actual,
    "tashkilot_telefoni": lambda o: o.phone,
    "bank": lambda o: o.bank_name,
    "hisob_raqam": lambda o: o.bank_account,
    "mfo": lambda o: o.bank_mfo,
}
AUTO_VARS = {*EMPLOYEE_VARS, *ORG_VARS, *LATE}


def variables(lang: str) -> list[Variable]:
    return [
        Variable(key=key, label=t(f"document.var.{key}", lang), employee=key in EMPLOYEE_VARS)
        for key in (*EMPLOYEE_VARS, *ORG_VARS, *LATE)
    ]


# ── Shablonlar ──


async def _template_text(template: DocumentTemplate) -> str:
    if template.file_key:
        content = await asyncio.to_thread(files.read, template.file_key)
        return await asyncio.to_thread(docgen.docx_text, content)
    return template.body or ""


async def read_template(template: DocumentTemplate) -> TemplateRead:
    data = TemplateRead.model_validate(template)
    keys = docgen.placeholders(await _template_text(template))
    data.fields = [k for k in keys if k not in AUTO_VARS]
    return data


async def list_templates(session: AsyncSession) -> list[TemplateRead]:
    rows = await session.scalars(
        select(DocumentTemplate).order_by(DocumentTemplate.kind, DocumentTemplate.name)
    )
    return [await read_template(row) for row in rows]


async def get_template(session: AsyncSession, template_id: int) -> DocumentTemplate:
    template = await session.get(DocumentTemplate, template_id)
    if template is None:
        raise NotFound()
    return template


async def save_template(
    session: AsyncSession, data: TemplateIn, template_id: int | None = None
) -> DocumentTemplate:
    template = await get_template(session, template_id) if template_id else DocumentTemplate()
    for field, value in data.model_dump().items():
        setattr(template, field, value)
    session.add(template)
    await session.flush()
    return template


async def set_template_file(
    session: AsyncSession, template_id: int, filename: str | None, content: bytes | None
) -> str | None:
    """`.docx` faylni o'rnatadi (yoki `None` bilan olib tashlaydi). Eski fayl kaliti qaytadi."""
    template = await get_template(session, template_id)
    old = template.file_key
    if content is None:
        template.file_key = template.file_name = None
        return old
    if len(content) > settings.upload_max_file_mb * 1024 * 1024:
        raise BadRequest("attachment.too_large", max=settings.upload_max_file_mb)
    await asyncio.to_thread(docgen.docx_text, content)  # ochilishini tekshirish
    template.file_key = await asyncio.to_thread(files.write, "document", ".docx", content)
    template.file_name = attachments.clean_name(filename)
    return old


async def delete_template(session: AsyncSession, template_id: int) -> str | None:
    template = await get_template(session, template_id)
    await session.delete(template)
    return template.file_key


# ── O'qish ──


def _counts():
    total = (
        select(func.count())
        .where(DocumentRecipient.document_id == Document.id)
        .correlate(Document)
        .scalar_subquery()
    )
    done = (
        select(func.count())
        .where(
            DocumentRecipient.document_id == Document.id,
            DocumentRecipient.acknowledged_at.is_not(None),
        )
        .correlate(Document)
        .scalar_subquery()
    )
    return total, done


def _pending(user_id: int):
    """Shu foydalanuvchi tanishishi kerak bo'lgan hujjat."""
    return and_(
        Document.status == DocumentStatus.ISSUED,
        Document.requires_ack.is_(True),
        # `correlate`: ro'yxat so'rovida DocumentRecipient tashqarida ham qatnashadi
        exists()
        .where(
            DocumentRecipient.document_id == Document.id,
            DocumentRecipient.user_id == user_id,
            DocumentRecipient.acknowledged_at.is_(None),
        )
        .correlate(Document),
    )


async def list_documents(
    session: AsyncSession,
    user: User,
    params: PageParams,
    *,
    scope: Literal["my", "all"] = "my",
    kind: DocumentKind | None = None,
    status: DocumentStatus | None = None,
    employee_id: int | None = None,
    q: str | None = None,
) -> tuple[list[DocumentRow], int]:
    """`my` — menga yuborilganlar (avval tanishilmaganlari), `all` — boshqaruvchi uchun hammasi."""
    manage = scope == "all"
    if manage and not user.can(Perm.DOCUMENTS_MANAGE):
        raise Forbidden()
    total, done = _counts()
    stmt = (
        select(Document, DocumentRecipient, total, done)
        .options(joinedload(Document.employee))
        .outerjoin(
            DocumentRecipient,
            and_(
                DocumentRecipient.document_id == Document.id,
                DocumentRecipient.user_id == user.id,
            ),
        )
    )
    if not manage:
        stmt = stmt.where(
            DocumentRecipient.user_id.is_not(None), Document.status != DocumentStatus.DRAFT
        )
    if kind:
        stmt = stmt.where(Document.kind == kind)
    if status:
        stmt = stmt.where(Document.status == status)
    if employee_id:
        stmt = stmt.where(Document.employee_id == employee_id)
    for word in (q or "").split()[:5]:
        stmt = stmt.where(
            or_(
                Document.title.icontains(word, autoescape=True),
                Document.number.icontains(word, autoescape=True),
                Document.employee_id.in_(
                    select(Employee.id).where(
                        or_(
                            Employee.last_name.icontains(word, autoescape=True),
                            Employee.first_name.icontains(word, autoescape=True),
                        )
                    )
                ),
            )
        )
    count = await session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    order = [Document.doc_date.desc(), Document.id.desc()]
    if not manage:
        order.insert(0, _pending(user.id).desc())
    rows = await session.execute(
        stmt.order_by(*order).offset((params.page - 1) * params.page_size).limit(params.page_size)
    )
    items = []
    for doc, recipient, recipients, acknowledged in rows.all():
        row = DocumentRow.model_validate(doc)
        row.is_recipient = recipient is not None
        row.acknowledged_at = recipient.acknowledged_at if recipient else None
        if manage:
            row.recipients_count, row.acknowledged_count = recipients, acknowledged
        items.append(row)
    return items, count


async def pending_count(session: AsyncSession, user: User) -> int:
    return await session.scalar(select(func.count(Document.id)).where(_pending(user.id))) or 0


async def pending(session: AsyncSession, user: User) -> list[Document]:
    rows = await session.scalars(
        select(Document).where(_pending(user.id)).order_by(Document.issued_at).limit(5)
    )
    return list(rows)


async def _load(session: AsyncSession, document_id: int, lock: bool = False) -> Document:
    if lock:
        await session.execute(
            select(Document.id).where(Document.id == document_id).with_for_update()
        )
    doc = await session.scalar(
        select(Document)
        .options(joinedload(Document.employee), joinedload(Document.created_by))
        .where(Document.id == document_id)
        .execution_options(populate_existing=True)
    )
    if doc is None:
        raise NotFound()
    return doc


async def _recipient(
    session: AsyncSession, document_id: int, user_id: int
) -> DocumentRecipient | None:
    return await session.get(DocumentRecipient, (document_id, user_id))


async def check_access(session: AsyncSession, user: User, document_id: int) -> Document:
    """Boshqaruvchi hammasini, qolganlar faqat o'ziga yuborilganini ko'radi."""
    doc = await _load(session, document_id)
    if not user.can(Perm.DOCUMENTS_MANAGE) and (
        doc.status == DocumentStatus.DRAFT or not await _recipient(session, doc.id, user.id)
    ):
        raise NotFound()
    return doc


def _late_values(doc: Document) -> dict[str, str]:
    values = {"sana": _date(doc.doc_date)}
    if doc.number:
        values["raqam"] = doc.number
    return values


async def _text(doc: Document) -> str:
    if doc.file_key:
        content = await asyncio.to_thread(files.read, doc.file_key)
        text = await asyncio.to_thread(docgen.docx_text, content)
    else:
        text = doc.body or ""
    return docgen.fill(text, _late_values(doc))


async def detail(session: AsyncSession, user: User, document_id: int) -> DocumentDetail:
    doc = await check_access(session, user, document_id)
    manage = user.can(Perm.DOCUMENTS_MANAGE)
    mine = await _recipient(session, doc.id, user.id)
    text = await _text(doc)
    data = DocumentDetail(
        **DocumentRow.model_validate(doc).model_dump(),
        text=text,
        has_pdf=doc.file_key is None,
        cancel_reason=doc.cancel_reason,
        created_by=doc.created_by,  # type: ignore[arg-type]
    )
    data.is_recipient = mine is not None
    data.acknowledged_at = mine.acknowledged_at if mine else None
    if manage:
        data.body = doc.body
        data.unfilled = [k for k in docgen.placeholders(text) if k != "raqam"]
        data.audience = await audience.read(session, doc)
        rows = await _recipients(session, doc.id)
        data.recipients = [RecipientRead.model_validate(r) for r in rows]
        data.recipients_count = len(rows)
        data.acknowledged_count = sum(r.acknowledged_at is not None for r in rows)
    return data


async def _recipients(session: AsyncSession, document_id: int) -> list[DocumentRecipient]:
    rows = await session.scalars(
        select(DocumentRecipient)
        .join(User, User.id == DocumentRecipient.user_id)
        .options(joinedload(DocumentRecipient.user))
        .where(DocumentRecipient.document_id == document_id)
        .order_by(User.full_name)
    )
    return list(rows)


async def render(
    session: AsyncSession, user: User, document_id: int, fmt: Literal["docx", "pdf"]
) -> tuple[bytes, str]:
    """Fayl mazmuni va nomi."""
    doc = await check_access(session, user, document_id)
    number = (doc.number or "").replace("/", "-")
    name = _join(number, doc.title)[:150].replace("/", "-").replace("\\", "-")
    if fmt == "pdf":
        if doc.file_key:
            raise BadRequest("document.no_pdf")
        content = await asyncio.to_thread(docgen.to_pdf, await _text(doc), doc.title)
    elif doc.file_key:
        source = await asyncio.to_thread(files.read, doc.file_key)
        content = await asyncio.to_thread(docgen.fill_docx, source, _late_values(doc))
    else:
        content = await asyncio.to_thread(docgen.to_docx, await _text(doc))
    return content, f"{name}.{fmt}"


async def ack_sheet(session: AsyncSession, document_id: int, lang: str) -> tuple[bytes, str]:
    """Tanishuv varaqasi (PDF): kim va qachon tanishgan."""
    from app.modules.attendance.calendar import load_rules

    doc = await _load(session, document_id)
    tz = (await load_rules(session)).tz
    rows = [
        [
            str(index),
            r.user.full_name,
            f"{r.acknowledged_at.astimezone(tz):%d.%m.%Y %H:%M}" if r.acknowledged_at else "—",
            "",
        ]
        for index, r in enumerate(await _recipients(session, doc.id), start=1)
    ]
    header = [t(f"document.sheet.{c}", lang) for c in ("no", "name", "date", "signature")]
    subtitle = _join(doc.title, doc.number and f"№ {doc.number}", _date(doc.doc_date), sep=", ")
    title = t("document.sheet.title", lang)
    content = await asyncio.to_thread(docgen.table_pdf, title, subtitle, header, rows)
    return content, f"{title}.pdf"


# ── Yozish ──


async def _set_audience(session: AsyncSession, doc: Document, data: AudienceIn) -> None:
    if data.all or data.departments or data.roles or data.groups or data.users:
        await audience.apply(session, doc, data)
        return
    # Faqat hujjat egasi (xodim) — bu yerda bo'sh auditoriya xato emas
    doc.audience_all = False
    doc.audience_departments, doc.audience_roles = [], []
    doc.audience_groups, doc.audience_users = [], []


async def _employee_for(session: AsyncSession, viewer: Viewer, employee_id: int) -> Employee:
    """Hujjatga xodimning maxfiy ma'lumoti (maosh, pasport) tushadi — to'liq ko'ra oladigan
    odamgina yarata oladi."""
    employee = await get_employee(session, employee_id)
    if not viewer.can_view_full(employee):
        raise Forbidden("document.employee_forbidden")
    return employee


async def create(session: AsyncSession, actor: User, data: DocumentCreate) -> list[Document]:
    template = await get_template(session, data.template_id) if data.template_id else None
    if template is None and not data.body:
        raise BadRequest("common.field_required", field="body")
    source = None
    if template and template.file_key:
        source = await asyncio.to_thread(files.read, template.file_key)
    elif template and not template.body:
        raise BadRequest("document.empty_template")
    org = await session.scalar(select(Organization).order_by(Organization.id).limit(1))
    viewer = await Viewer.of(session, actor)
    # Qo'lda kiritilgan qiymat avtomatik o'zgaruvchini almashtira olmaydi (raqam, sana)
    custom = {k.lower(): v.strip() for k, v in data.values.items() if v.strip()}
    custom = {k: v for k, v in custom.items() if k not in LATE}

    created: list[Document] = []
    written: list[str] = []
    try:
        for employee_id in dict.fromkeys(data.employee_ids) or [None]:
            employee = await _employee_for(session, viewer, employee_id) if employee_id else None
            values = {k: get(org) or "" for k, get in ORG_VARS.items()} if org else {}
            if employee:
                values |= {k: get(employee) or "" for k, get in EMPLOYEE_VARS.items()}
            # Bo'sh qiymat «to'ldirilmagan» bo'lib qoladi — chiqarishdan oldin ko'rinadi
            values = {k: v for k, v in values.items() if v} | custom
            title = docgen.fill(data.title, values)[:255]
            doc = Document(
                kind=template.kind if template else data.kind,
                title=title,
                doc_date=data.doc_date,
                values=custom,
                requires_ack=data.requires_ack,
                template_id=template.id if template else None,
                number_prefix=template.number_prefix if template else None,
                employee_id=employee.id if employee else None,
                created_by_id=actor.id,
            )
            if source is not None:
                content = await asyncio.to_thread(docgen.fill_docx, source, values)
                doc.file_key = await asyncio.to_thread(files.write, "document", ".docx", content)
                written.append(doc.file_key)
            else:
                body = template.body if template else data.body
                doc.body = docgen.fill(body or "", values)
            await _set_audience(session, doc, data.audience)
            session.add(doc)
            created.append(doc)
        await session.flush()
    except BaseException:
        for key in written:
            files.remove(key)
        raise
    return created


async def update(session: AsyncSession, document_id: int, data: DocumentUpdate) -> None:
    doc = await _load(session, document_id, lock=True)
    if doc.status != DocumentStatus.DRAFT:
        raise BadRequest("document.not_draft")
    changes = data.model_dump(exclude_unset=True, exclude={"audience"})
    if doc.file_key:
        changes.pop("body", None)
    apply_changes(doc, changes, required=("title", "doc_date", "body", "requires_ack"))
    if data.audience is not None:
        await _set_audience(session, doc, data.audience)


async def _assign_number(session: AsyncSession, doc: Document, manual: str | None) -> None:
    """Raqam tur va yil bo'yicha ketma-ket: B-12/2026. Qo'lda ham berish mumkin."""
    await session.execute(select(func.pg_advisory_xact_lock(NUMBER_LOCK)))
    year = doc.doc_date.year
    same = (
        Document.kind == doc.kind,
        func.extract("year", Document.doc_date) == year,
        Document.id != doc.id,
    )
    if manual:
        if await session.scalar(select(Document.id).where(*same, Document.number == manual)):
            raise Conflict("document.number_taken", number=manual)
        doc.number = manual
        return
    taken = set(await session.scalars(select(Document.number).where(*same)))
    seq = (await session.scalar(select(func.max(Document.seq)).where(*same)) or 0) + 1
    while (number := f"{doc.number_prefix or ''}{seq}/{year}") in taken:
        seq += 1
    doc.seq, doc.number = seq, number


async def issue(
    session: AsyncSession, actor: User, document_id: int, number: str | None
) -> list[Notification]:
    """Chiqarish: raqam beriladi, matn muzlatiladi, qabul qiluvchilarga xabar boradi."""
    doc = await _load(session, document_id, lock=True)
    if doc.status != DocumentStatus.DRAFT:
        raise BadRequest("document.not_draft")
    unfilled = [k for k in docgen.placeholders(await _text(doc)) if k != "raqam"]
    if unfilled:
        raise BadRequest("document.unfilled", fields=", ".join(unfilled))
    recipients = {u.id: u for u in await audience.resolve_users(session, doc)}
    if doc.employee and doc.employee.user_id:
        owner = await session.get(User, doc.employee.user_id)
        if owner:
            recipients[owner.id] = owner
    await _assign_number(session, doc, number)
    doc.status = DocumentStatus.ISSUED
    doc.issued_at = utcnow()
    if recipients:
        await session.execute(
            insert(DocumentRecipient).on_conflict_do_nothing(),
            [{"document_id": doc.id, "user_id": user_id} for user_id in recipients],
        )
    await session.flush()
    return await notifications.notify(
        session,
        [u for u in recipients.values() if u.id != actor.id],
        "document_ack" if doc.requires_ack else "document_new",
        link=f"/documents?open={doc.id}",
        title=doc.title,
        number=doc.number,
    )


async def cancel(session: AsyncSession, actor: User, document_id: int, reason: str):
    doc = await _load(session, document_id, lock=True)
    if doc.status != DocumentStatus.ISSUED:
        raise BadRequest("document.not_issued")
    doc.status = DocumentStatus.CANCELLED
    doc.cancel_reason = reason
    return await notifications.notify(
        session,
        [r.user for r in await _recipients(session, doc.id) if r.user_id != actor.id],
        "document_cancelled",
        link=f"/documents?open={doc.id}",
        title=doc.title,
        number=doc.number,
        reason=reason,
    )


async def acknowledge(session: AsyncSession, user: User, document_id: int, ip: str | None) -> None:
    doc = await _load(session, document_id, lock=True)
    recipient = await _recipient(session, doc.id, user.id)
    if recipient is None or doc.status == DocumentStatus.DRAFT:
        raise NotFound()
    if doc.status != DocumentStatus.ISSUED or not doc.requires_ack:
        raise BadRequest("document.ack_not_needed")
    if recipient.acknowledged_at is None:  # birinchi belgilangan vaqt o'zgarmaydi
        recipient.acknowledged_at = utcnow()
        recipient.ip_address = ip


async def delete(session: AsyncSession, document_id: int):
    """Faqat qoralama o'chiriladi; chiqarilgan hujjat bekor qilinadi. Fayl yo'llari qaytadi."""
    doc = await _load(session, document_id, lock=True)
    if doc.status != DocumentStatus.DRAFT:
        raise BadRequest("document.not_draft")
    paths = await attachments.delete_for_owner(session, OwnerType.DOCUMENT, doc.id)
    if doc.file_key:
        paths.append(files.path_of(doc.file_key))
    await session.delete(doc)
    return paths
