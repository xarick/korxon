"""Hisob xavfsizligi: ishdan bo'shaganlar, parolni tiklash, 2FA, sessiyalar, rasmlar."""

import re

import pytest
from httpx import AsyncClient
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import totp
from app.core.config import settings
from app.core.database import utcnow
from app.core.permissions import Role
from app.modules.auth.models import PasswordReset
from app.modules.employees.models import Employee
from app.modules.organization.models import Department
from tests.conftest import PASSWORD, create_user, login
from tests.test_email import FakeSMTP, smtp  # noqa: F401

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32


async def _employee(session: AsyncSession, name: str, department_id: int | None = None) -> Employee:
    employee = Employee(last_name=name, first_name="A", department_id=department_id)
    session.add(employee)
    await session.commit()
    return employee


async def test_dismissed_employee_loses_access(
    client: AsyncClient, session: AsyncSession, admin_headers
):
    card = await _employee(session, "Worker")
    await create_user(session, email="worker@example.com", employee=card)
    headers = await login(client, "worker@example.com")
    assert (await client.get("/auth/me", headers=headers)).status_code == 200

    response = await client.patch(
        f"/employees/{card.id}", json={"employment_status": "dismissed"}, headers=admin_headers
    )
    assert response.status_code == 200, response.text
    assert (await client.get("/auth/me", headers=headers)).status_code == 401
    assert (await client.post("/auth/refresh")).status_code == 401
    again = await client.post(
        "/auth/login", json={"login": "worker@example.com", "password": PASSWORD}
    )
    assert again.status_code == 403


async def test_dismissal_cannot_close_higher_account(
    client: AsyncClient, session: AsyncSession, admin_headers
):
    card = await _employee(session, "Root")
    await create_user(session, Role.SUPER_ADMIN, "root@example.com", card)
    response = await client.patch(
        f"/employees/{card.id}", json={"employment_status": "dismissed"}, headers=admin_headers
    )
    assert response.status_code == 403
    await login(client, "root@example.com")


async def test_manager_sees_nested_departments(client: AsyncClient, session: AsyncSession):
    root = Department(name_uz="Savdo")
    other = Department(name_uz="IT")
    session.add_all([root, other])
    await session.flush()
    child = Department(name_uz="Chakana", parent_id=root.id)
    session.add(child)
    await session.commit()
    boss = await _employee(session, "Boss", root.id)
    nested = await _employee(session, "Nested", child.id)
    foreign = await _employee(session, "Foreign", other.id)
    homeless = await _employee(session, "Homeless")
    await create_user(session, Role.MANAGER, "boss@example.com", boss)
    headers = await login(client, "boss@example.com")
    full = {
        e["full_name"].split()[0]: e["is_full"]
        for e in (await client.get("/employees", headers=headers)).json()["items"]
    }
    assert full == {"Boss": True, "Nested": True, "Foreign": False, "Homeless": False}
    assert nested.id and foreign.id and homeless.id


async def test_forgot_password(
    client: AsyncClient,
    session: AsyncSession,
    smtp: type[FakeSMTP],  # noqa: F811
):
    await create_user(session, email="alice@example.com")
    await login(client, "alice@example.com")
    unknown = await client.post("/auth/forgot-password", json={"login": "nobody@example.com"})
    known = await client.post("/auth/forgot-password", json={"login": "alice@example.com"})
    assert unknown.status_code == known.status_code == 204
    assert [m["To"] for m in smtp.sent] == ["alice@example.com"]
    text = smtp.sent[0].get_body(("plain",)).get_content()
    token = re.search(r"/reset-password#([\w-]+)", text)[1]

    new = "brand-new-pass-1"
    body = {"token": token, "new_password": new}
    assert (await client.post("/auth/reset-password", json=body)).status_code == 204
    # Havola bir martalik, eski sessiya va parol ishlamaydi
    assert (await client.post("/auth/reset-password", json=body)).status_code == 400
    assert (await client.post("/auth/refresh")).status_code == 401
    old = await client.post(
        "/auth/login", json={"login": "alice@example.com", "password": PASSWORD}
    )
    assert old.status_code == 401
    ok = await client.post("/auth/login", json={"login": "alice@example.com", "password": new})
    assert ok.status_code == 200

    # Muddati o'tgan havola
    await client.post("/auth/forgot-password", json={"login": "alice@example.com"})
    token = re.search(r"#([\w-]+)", smtp.sent[1].get_body(("plain",)).get_content())[1]
    await session.execute(update(PasswordReset).values(expires_at=utcnow()))
    await session.commit()
    body = {"token": token, "new_password": new}
    assert (await client.post("/auth/reset-password", json=body)).status_code == 400

    # Birovning pochtasini to'ldirib bo'lmaydi
    await client.post("/auth/forgot-password", json={"login": "alice@example.com"})
    limited = await client.post("/auth/forgot-password", json={"login": "alice@example.com"})
    assert limited.status_code == 429 and len(smtp.sent) == 3


def test_totp_matches_rfc6238():
    secret = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"
    assert totp.code_at(secret, 59 // 30) == "287082"
    assert totp.code_at(secret, 1111111109 // 30) == "081804"
    assert totp.match_step(secret, "287082", now=59) == 1
    assert totp.match_step(secret, "287082", now=200) is None
    assert totp.match_step(secret, "²87082", now=59) is None


async def test_two_factor_login(
    client: AsyncClient,
    session: AsyncSession,
    admin_headers,
    monkeypatch: pytest.MonkeyPatch,
):
    clock = 1_800_000_000
    monkeypatch.setattr(totp.time, "time", lambda: clock)
    alice = await create_user(session, email="alice@example.com")
    h = await login(client, "alice@example.com")
    creds = {"login": "alice@example.com", "password": PASSWORD}

    wrong = await client.post("/auth/2fa/setup", json={"password": "nope"}, headers=h)
    assert wrong.status_code == 400
    setup = (await client.post("/auth/2fa/setup", json={"password": PASSWORD}, headers=h)).json()
    assert setup["qr"].startswith("data:image/svg+xml")
    # Tasdiqlanmaguncha kirishga ta'sir qilmaydi
    assert (await client.post("/auth/login", json=creds)).status_code == 200
    secret = setup["secret"]
    code = totp.code_at(secret, totp.current_step())
    enabled = await client.post("/auth/2fa/enable", json={"code": code}, headers=h)
    assert enabled.status_code == 200, enabled.text
    recovery = enabled.json()["codes"]
    assert len(set(recovery)) == 10
    assert (await client.get("/auth/me", headers=h)).json()["user"]["totp_enabled"] is True

    needed = await client.post("/auth/login", json=creds)
    assert needed.status_code == 401 and needed.json()["detail"]["code"] == "auth.totp_required"
    # Ishlatilgan kod qayta o'tmaydi
    reused = await client.post("/auth/login", json={**creds, "code": code})
    assert reused.json()["detail"]["code"] == "auth.totp_invalid"
    clock += 60
    code = totp.code_at(secret, totp.current_step())
    assert (await client.post("/auth/login", json={**creds, "code": code})).status_code == 200
    # Tiklash kodi ham bir martalik
    by_recovery = {**creds, "code": recovery[0].upper()}
    assert (await client.post("/auth/login", json=by_recovery)).status_code == 200
    assert (await client.post("/auth/login", json=by_recovery)).status_code == 401

    # Admin telefonini yo'qotgan foydalanuvchiga yordam beradi
    reset = await client.post(f"/users/{alice.id}/reset-2fa", headers=admin_headers)
    assert reset.status_code == 200 and reset.json()["totp_enabled"] is False
    assert (await client.post("/auth/login", json=creds)).status_code == 200


async def test_two_factor_code_guessing_is_limited(client: AsyncClient, session: AsyncSession):
    await create_user(session, email="alice@example.com")
    h = await login(client, "alice@example.com")
    secret = (await client.post("/auth/2fa/setup", json={"password": PASSWORD}, headers=h)).json()[
        "secret"
    ]
    code = totp.code_at(secret, totp.current_step())
    assert (
        await client.post("/auth/2fa/enable", json={"code": code}, headers=h)
    ).status_code == 200
    creds = {"login": "alice@example.com", "password": PASSWORD}
    statuses = []
    for _ in range(6):
        # Kodsiz so'rov hisoblagichni tozalab yubormaydi
        await client.post("/auth/login", json=creds)
        statuses.append(
            (await client.post("/auth/login", json={**creds, "code": "abcdef"})).status_code
        )
    assert statuses == [401] * 5 + [429]


async def test_sessions_list_and_revoke(client: AsyncClient, session: AsyncSession):
    await create_user(session, email="alice@example.com")
    await login(client, "alice@example.com")
    other_cookie = client.cookies.get("korxon_refresh")
    client.cookies.clear()
    h = await login(client, "alice@example.com")
    assert (await client.post("/auth/refresh")).status_code == 200  # aylanish yangi sessiya emas
    sessions = (await client.get("/auth/sessions", headers=h)).json()
    assert [s["is_current"] for s in sessions] == [True, False]

    await create_user(session, email="eve@example.com")
    current_cookie = client.cookies.get("korxon_refresh")
    eve = await login(client, "eve@example.com")
    url = f"/auth/sessions/{sessions[1]['id']}"
    assert (await client.delete(url, headers=eve)).status_code == 404
    assert (await client.delete(url, headers=h)).status_code == 204
    for cookie, status in ((other_cookie, 401), (current_cookie, 200)):
        client.cookies.clear()
        response = await client.post(
            "/auth/refresh", headers={"Cookie": f"korxon_refresh={cookie}"}
        )
        assert response.status_code == status


async def test_photo_upload(client: AsyncClient, session: AsyncSession, admin_headers):
    mine, other = await _employee(session, "Mine"), await _employee(session, "Other")
    await create_user(session, email="mine@example.com", employee=mine)
    h = await login(client, "mine@example.com")

    async def put(employee_id: int, content: bytes, headers):
        files = {"file": ("a.png", content, "image/png")}
        return await client.put(f"/employees/{employee_id}/photo", files=files, headers=headers)

    first = await put(mine.id, PNG, h)
    assert first.status_code == 200, first.text
    url = first.json()["photo_url"]
    path = url.removeprefix("/api/v1")
    image = await client.get(path)  # <img> avtorizatsiyasiz so'raydi
    assert image.status_code == 200 and image.headers["content-type"] == "image/png"
    assert (await put(other.id, PNG, h)).status_code == 403
    assert (await put(mine.id, b"<svg onload=alert(1)>", h)).status_code == 400
    assert (await put(mine.id, PNG + b"0" * 6 * 1024 * 1024, h)).status_code == 400
    second = await put(mine.id, PNG, admin_headers)
    assert second.json()["photo_url"] != url
    assert (await client.get(path)).status_code == 404  # eskisi o'chirilgan
    assert (await client.get("/images/..%2F..%2F.env")).status_code == 404
    removed = await client.delete(f"/employees/{mine.id}/photo", headers=h)
    assert removed.json()["photo_url"] is None


async def test_meta_tells_if_reset_is_possible(client: AsyncClient, smtp):  # noqa: F811
    assert (await client.get("/meta")).json()["password_reset_enabled"] is True
    settings.smtp_host = ""
    assert (await client.get("/meta")).json()["password_reset_enabled"] is False
