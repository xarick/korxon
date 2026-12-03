"""Biriktirilgan fayllar API."""

from urllib.parse import quote

from fastapi import APIRouter, BackgroundTasks, File, Form, Response, UploadFile
from fastapi.responses import FileResponse

from app.core.deps import CurrentUser, SessionDep
from app.core.schemas import ReadSchema
from app.modules.attachments import service
from app.modules.attachments.models import Attachment, OwnerType
from app.modules.users.schemas import UserMini

router = APIRouter(prefix="/attachments", tags=["attachments"])


class AttachmentRead(ReadSchema):
    id: int
    filename: str
    content_type: str
    size: int
    uploaded_by: UserMini | None
    can_delete: bool = False


class AttachmentList(ReadSchema):
    items: list[AttachmentRead]
    can_upload: bool


def _read(attachment: Attachment, can_delete: bool) -> AttachmentRead:
    data = AttachmentRead.model_validate(attachment)
    data.can_delete = can_delete
    return data


@router.get("", response_model=AttachmentList)
async def list_attachments(
    owner_type: OwnerType, owner_id: int, user: CurrentUser, session: SessionDep
):
    items, access = await service.list_for(session, user, owner_type, owner_id)
    return AttachmentList(
        items=[_read(a, service.can_delete(a, user, access)) for a in items],
        can_upload=access.can_upload,
    )


@router.post("", response_model=AttachmentRead, status_code=201)
async def upload_attachment(
    user: CurrentUser,
    session: SessionDep,
    owner_type: OwnerType = Form(...),
    owner_id: int = Form(...),
    file: UploadFile = File(...),
):
    attachment = await service.upload(session, user, owner_type, owner_id, file)
    await session.commit()
    return _read(attachment, True)


@router.get("/{attachment_id}/download")
async def download_attachment(attachment_id: int, user: CurrentUser, session: SessionDep):
    attachment, path, media_type = await service.open_for_download(session, user, attachment_id)
    # Har doim yuklab olish sifatida (inline emas) — brauzer faylni sahifa sifatida ochmasin
    return FileResponse(
        path,
        media_type=media_type,
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(attachment.filename)}",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


@router.delete("/{attachment_id}", status_code=204)
async def delete_attachment(
    attachment_id: int, user: CurrentUser, session: SessionDep, background: BackgroundTasks
):
    path = await service.delete(session, user, attachment_id)
    await session.commit()
    background.add_task(service.remove_files, [path])
    return Response(status_code=204)
