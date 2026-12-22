"""Hujjatlar API: shablonlar, hujjat chiqarish, «tanishdim»."""

from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, File, Query, Request, Response, UploadFile

from app.core import files
from app.core.config import settings
from app.core.deps import CurrentUser, SessionDep, require
from app.core.docgen import DOCX_MIME
from app.core.i18n import request_lang
from app.core.permissions import Perm
from app.core.schemas import Page, PageParams, make_page
from app.modules.attachments.service import remove_files
from app.modules.documents import defaults, service
from app.modules.documents.models import DocumentKind, DocumentStatus
from app.modules.documents.schemas import (
    CancelIn,
    DocumentCreate,
    DocumentDetail,
    DocumentRow,
    DocumentUpdate,
    IssueIn,
    TemplateIn,
    TemplateRead,
    Variable,
)
from app.modules.notifications import service as notifications
from app.modules.users.models import User

router = APIRouter(prefix="/documents", tags=["documents"])

MANAGE = require(Perm.DOCUMENTS_MANAGE)


# ── Shablonlar ──


@router.get("/templates", response_model=list[TemplateRead])
async def list_templates(session: SessionDep, _: User = MANAGE):
    return await service.list_templates(session)


@router.get("/variables", response_model=list[Variable])
async def list_variables(request: Request, _: User = MANAGE):
    """Shablonda ishlatish mumkin bo'lgan o'zgaruvchilar."""
    return service.variables(request_lang(request))


@router.post("/templates", response_model=TemplateRead, status_code=201)
async def create_template(data: TemplateIn, session: SessionDep, _: User = MANAGE):
    template = await service.save_template(session, data)
    await session.commit()
    return await service.read_template(template)


@router.post("/templates/defaults", response_model=list[TemplateRead], status_code=201)
async def add_default_templates(session: SessionDep, _: User = MANAGE):
    """Namuna shablonlarni qo'shish (borlari takrorlanmaydi)."""
    await defaults.add_defaults(session)
    await session.commit()
    return await service.list_templates(session)


@router.put("/templates/{template_id}", response_model=TemplateRead)
async def update_template(
    template_id: int, data: TemplateIn, session: SessionDep, _: User = MANAGE
):
    template = await service.save_template(session, data, template_id)
    await session.commit()
    return await service.read_template(template)


@router.delete("/templates/{template_id}", status_code=204)
async def delete_template(
    template_id: int, session: SessionDep, background: BackgroundTasks, _: User = MANAGE
):
    """Shablondan yaratilgan hujjatlar saqlanib qoladi."""
    key = await service.delete_template(session, template_id)
    await session.commit()
    background.add_task(files.remove, key)
    return Response(status_code=204)


@router.put("/templates/{template_id}/file", response_model=TemplateRead)
async def upload_template_file(
    template_id: int,
    session: SessionDep,
    background: BackgroundTasks,
    file: UploadFile = File(...),
    _: User = MANAGE,
):
    """Tayyor `.docx` shablon (blanka, jadvallar bilan). Matn o'rniga shu ishlatiladi."""
    content = await file.read(settings.upload_max_file_mb * 1024 * 1024 + 1)
    old = await service.set_template_file(session, template_id, file.filename, content)
    await session.commit()
    background.add_task(files.remove, old)
    return await service.read_template(await service.get_template(session, template_id))


@router.delete("/templates/{template_id}/file", response_model=TemplateRead)
async def delete_template_file(
    template_id: int, session: SessionDep, background: BackgroundTasks, _: User = MANAGE
):
    old = await service.set_template_file(session, template_id, None, None)
    await session.commit()
    background.add_task(files.remove, old)
    return await service.read_template(await service.get_template(session, template_id))


# ── Hujjatlar ──


@router.get("", response_model=Page[DocumentRow])
async def list_documents(
    user: CurrentUser,
    session: SessionDep,
    params: PageParams = Depends(),
    scope: Literal["my", "all"] = "my",
    kind: DocumentKind | None = None,
    status: DocumentStatus | None = None,
    employee_id: int | None = None,
    q: str | None = Query(None, max_length=100),
):
    """Menga yuborilgan hujjatlar; `scope=all` — barchasi (boshqaruvchi)."""
    items, total = await service.list_documents(
        session, user, params, scope=scope, kind=kind, status=status, employee_id=employee_id, q=q
    )
    return make_page(items, total, params)


@router.post("", response_model=list[int], status_code=201)
async def create_document(data: DocumentCreate, session: SessionDep, actor: User = MANAGE):
    """Qoralama yaratish. Bir nechta xodim — har biriga alohida hujjat. ID lar qaytadi."""
    created = await service.create(session, actor, data)
    await session.commit()
    return [d.id for d in created]


@router.get("/{document_id}", response_model=DocumentDetail)
async def get_document(document_id: int, user: CurrentUser, session: SessionDep):
    return await service.detail(session, user, document_id)


@router.patch("/{document_id}", response_model=DocumentDetail)
async def update_document(
    document_id: int, data: DocumentUpdate, session: SessionDep, actor: User = MANAGE
):
    """Qoralamani tahrirlash."""
    await service.update(session, document_id, data)
    await session.commit()
    return await service.detail(session, actor, document_id)


@router.delete("/{document_id}", status_code=204)
async def delete_document(
    document_id: int, session: SessionDep, background: BackgroundTasks, _: User = MANAGE
):
    paths = await service.delete(session, document_id)
    await session.commit()
    background.add_task(remove_files, paths)
    return Response(status_code=204)


@router.post("/{document_id}/issue", response_model=DocumentDetail)
async def issue_document(
    document_id: int,
    data: IssueIn,
    session: SessionDep,
    background: BackgroundTasks,
    actor: User = MANAGE,
):
    """Chiqarish: raqam beriladi, qabul qiluvchilarga bildirishnoma boradi."""
    sent = await service.issue(session, actor, document_id, data.number)
    await session.commit()
    notifications.schedule_delivery(background, sent)
    return await service.detail(session, actor, document_id)


@router.post("/{document_id}/cancel", response_model=DocumentDetail)
async def cancel_document(
    document_id: int,
    data: CancelIn,
    session: SessionDep,
    background: BackgroundTasks,
    actor: User = MANAGE,
):
    sent = await service.cancel(session, actor, document_id, data.reason)
    await session.commit()
    notifications.schedule_delivery(background, sent)
    return await service.detail(session, actor, document_id)


@router.post("/{document_id}/acknowledge", response_model=DocumentDetail)
async def acknowledge(document_id: int, request: Request, user: CurrentUser, session: SessionDep):
    """«Tanishdim»: vaqt va IP yoziladi."""
    ip = request.client.host if request.client else None
    await service.acknowledge(session, user, document_id, ip)
    await session.commit()
    return await service.detail(session, user, document_id)


@router.get("/{document_id}/ack-sheet")
async def ack_sheet(document_id: int, request: Request, session: SessionDep, _: User = MANAGE):
    """Tanishuv varaqasi (PDF)."""
    content, name = await service.ack_sheet(session, document_id, request_lang(request))
    return files.download(content, name, "application/pdf")


@router.get("/{document_id}/file")
async def download_document(
    document_id: int,
    user: CurrentUser,
    session: SessionDep,
    format: Literal["docx", "pdf"] = "docx",
):
    """Word yoki PDF."""
    content, name = await service.render(session, user, document_id, format)
    return files.download(content, name, "application/pdf" if format == "pdf" else DOCX_MIME)
