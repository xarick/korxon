"""Telegram Bot API orqali xabar yuborish (API jarayonidan, aiogram'siz)."""

import html
import logging

import httpx

from app.core.config import settings
from app.core.i18n import t

logger = logging.getLogger(__name__)

API_URL = "https://api.telegram.org/bot{token}/{method}"


def _button_url(link: str | None) -> str | None:
    """Telegram localhost havolalarini qabul qilmaydi: tugma faqat ochiq manzil uchun."""
    if not link:
        return None
    base = settings.public_url.rstrip("/")
    if "localhost" in base or "127.0.0.1" in base:
        return None
    return f"{base}{link}" if link.startswith("/") else link


def action_buttons(action: str | None, lang: str) -> list[tuple[str, str]]:
    """Bildirishnoma amali uchun tugmalar: (matn, callback_data). Bot ularni qabul qiladi.

    "request:<id>" → arizani tasdiqlash / rad etish (`app/bot` dagi `request_decision`).
    """
    if not action:
        return []
    kind, _, ref = action.partition(":")
    if kind == "request" and ref.isdigit():
        return [
            (t("bot.approve", lang), f"req:approve:{ref}"),
            (t("bot.reject", lang), f"req:reject:{ref}"),
        ]
    return []


async def send_message(
    chat_id: int,
    title: str,
    message: str | None = None,
    link: str | None = None,
    button_text: str = "Ochish",
    actions: list[tuple[str, str]] | None = None,
) -> bool:
    """Xabar yuboradi. Muvaffaqiyatli bo'lsa True."""
    if not settings.telegram_enabled:
        return False
    text = f"<b>{html.escape(title)}</b>"
    if message:
        text += f"\n\n{html.escape(message)}"
    payload: dict = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    keyboard: list[list[dict[str, str]]] = []
    if actions:
        keyboard.append([{"text": text, "callback_data": data} for text, data in actions])
    url = _button_url(link)
    if url:
        keyboard.append([{"text": button_text, "url": url}])
    if keyboard:
        payload["reply_markup"] = {"inline_keyboard": keyboard}
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(
                API_URL.format(token=settings.telegram_bot_token, method="sendMessage"),
                json=payload,
            )
        if response.status_code != 200:
            logger.warning("Telegram xabar yuborilmadi (%s): %s", chat_id, response.text[:200])
            return False
        return True
    except httpx.HTTPError as exc:
        logger.warning("Telegram bilan aloqa xatosi: %s", exc)
        return False
