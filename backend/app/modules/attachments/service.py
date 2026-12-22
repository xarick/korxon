"""Fayllarni saqlash, ro'yxat, yuklab olish va o'chirish — egasining huquqlari bilan."""

import asyncio
import logging
import mimetypes
import uuid
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from fastapi import UploadFile
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.config import settings
from app.core.database import utcnow
from app.core.exceptions import BadRequest, Forbidden, NotFound
from app.core.modules import Module
from app.core.permissions import Perm
from app.modules.attachments.models import Attachment, OwnerType
from app.modules.organization.toggles import ensure_enabled
from app.modules.users.models import User

logger = logging.getLogger(__name__)

MAX_FILES_PER_OWNER = 20
OWNER_MODULES = {
    OwnerType.TASK: Module.TASKS,
    OwnerType.ANNOUNCEMENT: Module.ANNOUNCEMENTS,
    OwnerType.REQUEST: Module.REQUESTS,
    OwnerType.DOCUMENT: Module.DOCUMENTS,
    OwnerType.ARTICLE: Module.KNOWLEDGE,
    OwnerType.TICKET: Module.HELPDESK,
    OwnerType.LESSON: Module.COURSES,
}
CHUNK = 1024 * 1024
# Brauzerda xavfsiz ko'rsatiladigan turlar; qolganlari application/octet-stream bo'lib beriladi
SAFE_TYPES = frozenset(
    {
        "application/pdf",
        "image/png",
        "image/jpeg",
        "image/gif",
        "image/webp",
        "text/plain",
        "text/csv",
    }
)


@dataclass(frozen=True)
class Access:
    can_view: bool
    can_upload: bool
    # Boshqalarning fayllarini o'chirish (o'zinikini yuklagan kishi har doim o'chira oladi)
    can_manage: bool


async def _access(session: AsyncSession, user: User, owner: OwnerType, owner_id: int) -> Access:
    """Egasining qoidalari. Ko'rinmaydigan obyekt — 404 (borligi ham bilinmasin)."""
    await ensure_enabled(session, OWNER_MODULES[owner])
    if owner == OwnerType.TASK:
        from app.modules.tasks.service import TaskViewer, get_task

        viewer = await TaskViewer.of(session, user)
        task = await get_task(session, viewer, owner_id)
        return Access(True, viewer.can_move(task), viewer.can_edit(task))
    if owner == OwnerType.ANNOUNCEMENT:
        from app.modules.announcements import service as announcements

        await announcements.get(session, user, owner_id)
        manage = user.can(Perm.ANNOUNCEMENTS_MANAGE)
        return Access(True, manage, manage)
    if owner == OwnerType.REQUEST:
        from app.modules.requests.models import RequestStatus
        from app.modules.requests.service import Viewer, _load

        viewer = await Viewer.of(session, user)
        req = await _load(session, owner_id)
        if not viewer.can_view(req):
            raise NotFound()
        # Hujjat (masalan, chek yoki kasallik varaqasi) ariza ko'rib chiqilguncha qo'shiladi
        pending = req.status == RequestStatus.PENDING
        upload = pending and (req.requester_id == user.id or viewer.can_decide(req))
        return Access(True, upload, viewer.manage)
    if owner == OwnerType.DOCUMENT:
        from app.modules.documents import service as documents
        from app.modules.documents.models import DocumentStatus

        doc = await documents.check_access(session, user, owner_id)
        # Chiqarilgan hujjat ilovasi ham o'zgarmaydi: odamlar shu holati bilan tanishgan
        manage = user.can(Perm.DOCUMENTS_MANAGE) and doc.status == DocumentStatus.DRAFT
        return Access(True, manage, manage)
    if owner == OwnerType.ARTICLE:
        from app.modules.knowledge import service as knowledge

        await knowledge.get(session, user, owner_id)
        manage = user.can(Perm.KNOWLEDGE_MANAGE)
        return Access(True, manage, manage)
    if owner == OwnerType.TICKET:
        from app.modules.helpdesk import service as helpdesk

        can_upload, agent = await helpdesk.get_access(session, user, owner_id)
        return Access(True, can_upload, agent)
    if owner == OwnerType.LESSON:
        from app.modules.courses import service as courses

        await courses.lesson_access(session, user, owner_id)
        manage = user.can(Perm.COURSES_MANAGE)
        return Access(True, manage, manage)
    raise NotFound()


def _path(key: str) -> Path:
    root = Path(settings.storage_dir).resolve()
    path = (root / key).resolve()
    if root not in path.parents:  # storage_key bazadan keladi, lekin baribir tekshiramiz
        raise NotFound()
    return path


def clean_name(name: str | None) -> str:
    # Yo'l qismlari va boshqaruv belgilari olib tashlanadi
    base = PurePosixPath((name or "").replace("\\", "/")).name
    base = "".join(ch for ch in base if ch.isprintable()).strip()
    return base[:255] or "file"


async def list_for(
    session: AsyncSession, user: User, owner: OwnerType, owner_id: int
) -> tuple[list[Attachment], Access]:
    access = await _access(session, user, owner, owner_id)
    rows = await session.scalars(
        select(Attachment)
        .options(joinedload(Attachment.uploaded_by))
        .where(Attachment.owner_type == owner, Attachment.owner_id == owner_id)
        .order_by(Attachment.id)
    )
    return list(rows), access


def can_delete(attachment: Attachment, user: User, access: Access) -> bool:
    return access.can_manage or (access.can_upload and attachment.uploaded_by_id == user.id)


async def upload(
    session: AsyncSession, user: User, owner: OwnerType, owner_id: int, file: UploadFile
) -> Attachment:
    access = await _access(session, user, owner, owner_id)
    if not access.can_upload:
        raise Forbidden()
    count = await session.scalar(
        select(func.count())
        .select_from(Attachment)
        .where(Attachment.owner_type == owner, Attachment.owner_id == owner_id)
    )
    if (count or 0) >= MAX_FILES_PER_OWNER:
        raise BadRequest("attachment.too_many", max=MAX_FILES_PER_OWNER)

    filename = clean_name(file.filename)
    suffix = PurePosixPath(filename).suffix.lower()[:16]
    if suffix and not suffix[1:].isalnum():
        suffix = ""
    now = utcnow()
    key = f"{owner.value}/{now:%Y}/{now:%m}/{uuid.uuid4().hex}{suffix}"
    path = _path(key)
    path.parent.mkdir(parents=True, exist_ok=True)

    limit = settings.upload_max_file_mb * 1024 * 1024
    size = 0
    try:
        with path.open("wb") as out:
            while chunk := await file.read(CHUNK):
                size += len(chunk)
                if size > limit:
                    raise BadRequest("attachment.too_large", max=settings.upload_max_file_mb)
                await asyncio.to_thread(out.write, chunk)
        if size == 0:
            raise BadRequest("attachment.empty")
    except BaseException:
        path.unlink(missing_ok=True)
        raise

    content_type = (file.content_type or "").split(";")[0].strip().lower()
    if not content_type or content_type == "application/octet-stream":
        content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    attachment = Attachment(
        owner_type=owner,
        owner_id=owner_id,
        filename=filename,
        content_type=content_type[:127],
        size=size,
        storage_key=key,
        uploaded_by_id=user.id,
    )
    session.add(attachment)
    try:
        await session.flush()
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    attachment.uploaded_by = user
    return attachment


async def _get(session: AsyncSession, attachment_id: int) -> Attachment:
    attachment = await session.scalar(
        select(Attachment)
        .options(joinedload(Attachment.uploaded_by))
        .where(Attachment.id == attachment_id)
    )
    if attachment is None:
        raise NotFound()
    return attachment


async def open_for_download(
    session: AsyncSession, user: User, attachment_id: int
) -> tuple[Attachment, Path, str]:
    """Fayl, uning yo'li va javobdagi Content-Type."""
    attachment = await _get(session, attachment_id)
    await _access(session, user, attachment.owner_type, attachment.owner_id)
    path = _path(attachment.storage_key)
    if not path.is_file():
        logger.warning("Biriktirilgan fayl diskda yo'q: %s", attachment.storage_key)
        raise NotFound()
    media = attachment.content_type if attachment.content_type in SAFE_TYPES else None
    return attachment, path, media or "application/octet-stream"


async def delete(session: AsyncSession, user: User, attachment_id: int) -> Path:
    """Bazadan o'chiradi va diskdagi yo'lni qaytaradi (commit'dan keyin o'chiriladi)."""
    attachment = await _get(session, attachment_id)
    access = await _access(session, user, attachment.owner_type, attachment.owner_id)
    if not can_delete(attachment, user, access):
        raise Forbidden()
    path = _path(attachment.storage_key)
    await session.delete(attachment)
    return path


async def delete_for_owner(session: AsyncSession, owner: OwnerType, owner_id: int) -> list[Path]:
    """Egasi o'chirilganda: yozuvlarni o'chiradi, fayl yo'llarini qaytaradi."""
    rows = list(
        await session.scalars(
            select(Attachment).where(
                Attachment.owner_type == owner, Attachment.owner_id == owner_id
            )
        )
    )
    for row in rows:
        await session.delete(row)
    return [_path(row.storage_key) for row in rows]


def remove_files(paths: list[Path]) -> None:
    for path in paths:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            logger.exception("Faylni o'chirib bo'lmadi: %s", path)
