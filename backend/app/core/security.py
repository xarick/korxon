"""Parol hashlash, JWT va tasodifiy tokenlar."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from pwdlib import PasswordHash

from app.core.config import settings

ALGORITHM = "HS256"
CANDIDATE_TOKEN_HOURS = 6
_hasher = PasswordHash.recommended()  # argon2

# Foydalanuvchi topilmaganda ham parol tekshirib, javob vaqti orqali login borligini bilib bo'lmasin
_DUMMY_HASH = _hasher.hash("korxon-dummy-password")


def hash_password(password: str) -> str:
    """Parolni argon2 bilan hashlaydi."""
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    """Parol hashga mos kelishini tekshiradi."""
    if not password_hash:
        _hasher.verify(password, _DUMMY_HASH)
        return False
    return _hasher.verify(password, password_hash)


def create_access_token(user_id: int, role: str) -> tuple[str, int]:
    """Qisqa muddatli access token yaratadi. (token, amal qilish soniyalari) qaytaradi."""
    lifetime = timedelta(minutes=settings.access_token_expire_minutes)
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "iat": now,
        "exp": now + lifetime,
    }
    token = jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)
    return token, int(lifetime.total_seconds())


def decode_access_token(token: str) -> dict[str, Any] | None:
    """Access tokenni tekshiradi. Yaroqsiz bo'lsa None qaytaradi."""
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        return None
    if payload.get("type") != "access" or "sub" not in payload:
        return None
    return payload


def create_candidate_token(candidate_id: int, expires_at: datetime) -> tuple[str, int]:
    """Nomzod uchun token: oddiy access tokendan alohida turi bor, xodim API'siga o'tmaydi."""
    now = datetime.now(UTC)
    exp = min(now + timedelta(hours=CANDIDATE_TOKEN_HOURS), expires_at)
    payload = {"sub": str(candidate_id), "type": "candidate", "iat": now, "exp": exp}
    token = jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)
    return token, max(int((exp - now).total_seconds()), 0)


def decode_candidate_token(token: str) -> int | None:
    """Nomzod tokenidan nomzod ID sini oladi."""
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        return None
    if payload.get("type") != "candidate" or "sub" not in payload:
        return None
    return int(payload["sub"])


# O'xshash belgilarsiz (0/O, 1/l/I): telefon orqali aytib berish oson bo'lsin
_READABLE = "abcdefghjkmnpqrstuvwxyz23456789"


def readable_secret(length: int) -> str:
    """Odam o'qib, qo'lda yozishi oson tasodifiy satr."""
    return "".join(secrets.choice(_READABLE) for _ in range(length))


def generate_token(nbytes: int = 32) -> str:
    """URL uchun xavfsiz tasodifiy token."""
    return secrets.token_urlsafe(nbytes)


def hash_token(token: str) -> str:
    """Tokenni bazada saqlash uchun SHA-256 hash."""
    return hashlib.sha256(token.encode()).hexdigest()
