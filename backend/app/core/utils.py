"""Kichik yordamchi funksiyalar."""

import re


def normalize_phone(value: str | None) -> str | None:
    """Telefon raqamni +998XXXXXXXXX ko'rinishiga keltiradi. 9 xonali raqamga 998 qo'shiladi."""
    if not value:
        return None
    digits = re.sub(r"\D", "", value)
    if not digits:
        return None
    if len(digits) == 9:
        digits = "998" + digits
    return "+" + digits


def normalize_email(value: str | None) -> str | None:
    """Emailni kichik harfga o'tkazadi."""
    return value.strip().lower() if value else None
