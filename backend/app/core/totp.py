"""Vaqtga bog'liq bir martalik kodlar (TOTP, RFC 6238): Google Authenticator kabi ilovalar uchun."""

import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote, urlencode

STEP_SECONDS = 30
DIGITS = 6
# Telefon soati biroz adashsa ham kod qabul qilinsin: ±1 qadam
WINDOW = 1


def new_secret() -> str:
    """160 bitli maxfiy kalit (base32)."""
    return base64.b32encode(secrets.token_bytes(20)).decode()


def code_at(secret: str, step: int) -> str:
    """Berilgan vaqt qadami uchun kod."""
    digest = hmac.new(base64.b32decode(secret), struct.pack(">Q", step), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    number = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return str(number % 10**DIGITS).zfill(DIGITS)


def current_step(now: float | None = None) -> int:
    return int((time.time() if now is None else now) // STEP_SECONDS)


def match_step(secret: str, code: str, now: float | None = None) -> int | None:
    """Kod qaysi vaqt qadamiga mos kelishi (mos kelmasa — None)."""
    if len(code) != DIGITS or not code.isascii() or not code.isdigit():
        return None
    step = current_step(now)
    for candidate in range(step - WINDOW, step + WINDOW + 1):
        if hmac.compare_digest(code_at(secret, candidate), code):
            return candidate
    return None


def provisioning_uri(secret: str, account: str, issuer: str) -> str:
    """QR kod ichidagi havola."""
    issuer = issuer.replace(":", " ")
    label = quote(f"{issuer}:{account}")
    query = urlencode({"secret": secret, "issuer": issuer, "digits": DIGITS}, quote_via=quote)
    return f"otpauth://totp/{label}?{query}"
