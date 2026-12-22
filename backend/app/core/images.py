"""Ochiq rasmlar: xodim fotosi va tashkilot logotipi.

`<img>` tegi avtorizatsiya sarlavhasini yubormaydi, shuning uchun rasm manzili ruxsatsiz
ochiladi, lekin uni taxmin qilib bo'lmaydi (128 bitli tasodifiy nom). Tur fayl mazmunidan
aniqlanadi: SVG yoki HTML rasm sifatida yuklanmaydi.
"""

import asyncio
import logging
import re
import uuid
from pathlib import Path

from fastapi import UploadFile

from app.core.config import settings
from app.core.exceptions import BadRequest, NotFound

logger = logging.getLogger(__name__)

MAX_MB = 5
URL_PREFIX = "/api/v1/images/"
_NAME = re.compile(r"^[0-9a-f]{32}\.(jpg|png|webp)$")
MEDIA_TYPES = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}


def _directory() -> Path:
    return Path(settings.storage_dir).resolve() / "images"


def _detect(content: bytes) -> str | None:
    if content.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return "webp"
    return None


async def save(file: UploadFile) -> str:
    """Rasmni saqlaydi va uning manzilini qaytaradi."""
    limit = MAX_MB * 1024 * 1024
    content = await file.read(limit + 1)
    if len(content) > limit:
        raise BadRequest("attachment.too_large", max=MAX_MB)
    kind = _detect(content)
    if kind is None:
        raise BadRequest("image.invalid")
    name = f"{uuid.uuid4().hex}.{kind}"
    directory = _directory()

    def _write() -> None:
        directory.mkdir(parents=True, exist_ok=True)
        (directory / name).write_bytes(content)

    await asyncio.to_thread(_write)
    return f"{URL_PREFIX}{name}"


def path_of(name: str) -> tuple[Path, str]:
    """Fayl yo'li va turi (nom qat'iy formatda: papkadan tashqariga chiqib bo'lmaydi)."""
    match = _NAME.match(name)
    if match is None:
        raise NotFound()
    path = _directory() / name
    if not path.is_file():
        raise NotFound()
    return path, MEDIA_TYPES[match[1]]


def remove(url: str | None) -> None:
    """Almashtirilgan rasmni o'chiradi. Tashqi havolalarga tegmaydi."""
    if not url or not url.startswith(URL_PREFIX):
        return
    name = url.removeprefix(URL_PREFIX)
    if not _NAME.match(name):
        return
    try:
        (_directory() / name).unlink(missing_ok=True)
    except OSError:
        logger.exception("Rasmni o'chirib bo'lmadi: %s", name)
