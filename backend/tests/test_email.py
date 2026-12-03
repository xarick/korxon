"""Email bildirishnomalari: SMTP sozlangan bo'lsa yuboriladi, foydalanuvchi o'chira oladi."""

import smtplib
from email.message import EmailMessage

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.permissions import Role
from app.modules.notifications.models import Notification
from app.modules.users.models import User
from tests.conftest import create_user, login


class FakeSMTP:
    sent: list[EmailMessage] = []
    logins: list[tuple[str, str]] = []

    def __init__(self, host: str, port: int, timeout: float) -> None:
        self.host, self.port = host, port

    def __enter__(self) -> "FakeSMTP":
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def starttls(self, context: object = None) -> None:
        return None

    def login(self, user: str, password: str) -> None:
        self.logins.append((user, password))

    def send_message(self, message: EmailMessage) -> None:
        if message["To"] == "broken@example.com":
            raise smtplib.SMTPRecipientsRefused({})
        self.sent.append(message)


@pytest.fixture
def smtp(monkeypatch: pytest.MonkeyPatch) -> type[FakeSMTP]:
    FakeSMTP.sent, FakeSMTP.logins = [], []
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(settings, "smtp_host", "smtp.example.com")
    monkeypatch.setattr(settings, "smtp_from", "portal@example.com")
    monkeypatch.setattr(settings, "smtp_user", "portal@example.com")
    monkeypatch.setattr(settings, "smtp_password", "secret")
    monkeypatch.setattr(settings, "telegram_bot_token", "")
    return FakeSMTP


async def test_email_is_sent_and_can_be_disabled(
    client: AsyncClient, session: AsyncSession, smtp: type[FakeSMTP]
):
    alice = await create_user(session, Role.EMPLOYEE, "alice@example.com")
    headers = await login(client, "alice@example.com")

    meta = await client.get("/meta")
    assert meta.json()["email_enabled"] is True

    sent = await client.post("/notifications/test", headers=headers)
    assert sent.status_code == 201, sent.text
    [message] = smtp.sent
    assert message["To"] == "alice@example.com"
    assert message["Subject"] == sent.json()["title"]
    assert "/profile" in message.get_body(("plain",)).get_content()
    assert smtp.logins == [("portal@example.com", "secret")]
    stamp = await session.scalar(
        select(Notification.email_sent_at).where(Notification.user_id == alice.id)
    )
    assert stamp is not None

    # O'chirib qo'ysa — email kelmaydi, portaldagi bildirishnoma qoladi
    me = await client.patch("/auth/me", json={"email_notifications": False}, headers=headers)
    assert me.json()["user"]["email_notifications"] is False
    await client.post("/notifications/test", headers=headers)
    assert len(smtp.sent) == 1


async def test_failed_recipient_does_not_break_others(
    client: AsyncClient, session: AsyncSession, smtp: type[FakeSMTP]
):
    from app.modules.notifications import service

    good = await create_user(session, Role.EMPLOYEE, "good@example.com")
    bad = await create_user(session, Role.EMPLOYEE, "broken@example.com")
    good_id, bad_id = good.id, bad.id
    users = list(await session.scalars(select(User).where(User.id.in_([good_id, bad_id]))))
    items = await service.notify(session, users, "test", link="/")
    ids = [n.id for n in items]
    await session.commit()
    await service.deliver(ids)
    assert [m["To"] for m in smtp.sent] == ["good@example.com"]
    session.expire_all()
    stamps = dict(
        (await session.execute(select(Notification.user_id, Notification.email_sent_at))).all()
    )
    assert stamps[good_id] is not None and stamps[bad_id] is None


async def test_disabled_without_smtp(client: AsyncClient, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "smtp_host", "")
    assert (await client.get("/meta")).json()["email_enabled"] is False
