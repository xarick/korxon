"""Modullarning ichki fayllari (`storage_dir` ichida) va fayl javobi."""

import uuid
from pathlib import Path
from urllib.parse import quote

from fastapi import Response

from app.core.config import settings
from app.core.exceptions import NotFound


def path_of(key: str) -> Path:
    root = Path(settings.storage_dir).resolve()
    path = (root / key).resolve()
    if root not in path.parents:
        raise NotFound()
    return path


def write(folder: str, suffix: str, content: bytes) -> str:
    """Tasodifiy nom bilan saqlaydi va kalitini qaytaradi."""
    key = f"{folder}/{uuid.uuid4().hex}{suffix}"
    path = path_of(key)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return key


def read(key: str) -> bytes:
    path = path_of(key)
    if not path.is_file():
        raise NotFound()
    return path.read_bytes()


def remove(key: str | None) -> None:
    if key:
        path_of(key).unlink(missing_ok=True)


def download(content: bytes, filename: str, media_type: str) -> Response:
    """Yuklab olish javobi: nomida kirill yoki o'zbek harflari bo'lishi mumkin."""
    return Response(
        content,
        media_type=media_type,
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )
