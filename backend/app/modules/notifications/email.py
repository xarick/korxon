"""Email orqali bildirishnoma (SMTP). Sozlanmagan bo'lsa — hech narsa qilmaydi.

Standart `smtplib` alohida oqimda ishlaydi: qo'shimcha kutubxona kerak emas,
event loop esa sekin SMTP server tufayli to'xtab qolmaydi.
"""

import asyncio
import html
import logging
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr, make_msgid

from app.core.config import settings

logger = logging.getLogger(__name__)

TIMEOUT = 20


def _connect() -> smtplib.SMTP:
    if settings.smtp_security == "ssl":
        context = ssl.create_default_context()
        return smtplib.SMTP_SSL(
            settings.smtp_host, settings.smtp_port, timeout=TIMEOUT, context=context
        )
    server = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=TIMEOUT)
    if settings.smtp_security == "starttls":
        server.starttls(context=ssl.create_default_context())
    return server


def build_message(
    to: str, subject: str, text: str, link: str | None, button: str, org_name: str
) -> EmailMessage:
    url = f"{settings.public_url.rstrip('/')}{link}" if link else settings.public_url
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = formataddr((org_name, settings.smtp_from))
    message["To"] = to
    message["Message-ID"] = make_msgid(domain=settings.smtp_from.rpartition("@")[2] or None)
    # Avtomatik xabar: "ta'tildaman" kabi avtojavoblar qaytmasin
    message["Auto-Submitted"] = "auto-generated"
    message.set_content(f"{text}\n\n{button}: {url}\n\n— {org_name}")
    message.add_alternative(
        f"""<!doctype html><html><body style="font-family:Arial,sans-serif;color:#0f172a">
<h2 style="font-size:18px;margin:0 0 12px">{html.escape(subject)}</h2>
<p style="font-size:14px;line-height:1.5;white-space:pre-line">{html.escape(text)}</p>
<p><a href="{html.escape(url)}" style="display:inline-block;background:#2563eb;color:#fff;
padding:10px 16px;border-radius:6px;text-decoration:none;font-size:14px">
{html.escape(button)}</a></p>
<p style="color:#64748b;font-size:12px">{html.escape(org_name)}</p>
</body></html>""",
        subtype="html",
    )
    return message


def _send_all(messages: list[EmailMessage]) -> list[bool]:
    """Bitta ulanish orqali hammasini yuboradi. Natija — har bir xat uchun."""
    results = [False] * len(messages)
    try:
        with _connect() as server:
            if settings.smtp_user:
                server.login(settings.smtp_user, settings.smtp_password)
            for i, message in enumerate(messages):
                try:
                    server.send_message(message)
                    results[i] = True
                except smtplib.SMTPException:
                    logger.warning("Email yuborilmadi: %s", message["To"], exc_info=True)
    except (OSError, smtplib.SMTPException):
        logger.exception("SMTP serverga ulanib bo'lmadi (%s)", settings.smtp_host)
    return results


async def send_all(messages: list[EmailMessage]) -> list[bool]:
    if not settings.email_enabled or not messages:
        return [False] * len(messages)
    return await asyncio.to_thread(_send_all, messages)
