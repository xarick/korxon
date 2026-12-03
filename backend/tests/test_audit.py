"""Audit jurnali: o'zgarishlar avtomatik yoziladi, maxfiy maydonlar yashiriladi, kirishlar."""

from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Role
from app.modules.audit.models import AuditLog
from tests.conftest import create_user, login


async def test_changes_are_logged_with_actor_and_masking(
    client: AsyncClient, session: AsyncSession, admin_headers: dict[str, str]
):
    created = await client.post(
        "/employees",
        json={"last_name": "Karimov", "first_name": "Aziz", "pinfl": "12345678901234"},
        headers=admin_headers,
    )
    assert created.status_code == 201, created.text
    employee_id = created.json()["id"]
    updated = await client.patch(
        f"/employees/{employee_id}",
        json={"first_name": "Azizbek", "pinfl": "43210987654321"},
        headers=admin_headers,
    )
    assert updated.status_code == 200, updated.text

    log = await client.get(
        "/audit",
        params={"entity_type": "employees", "entity_id": employee_id},
        headers=admin_headers,
    )
    assert log.status_code == 200, log.text
    update, create = log.json()["items"]
    assert create["action"] == "create" and update["action"] == "update"
    assert create["actor_name"] and create["ip"]
    assert create["entity_label"] == "Karimov Aziz"
    assert update["entity_label"] == "Karimov Azizbek"
    assert update["changes"]["first_name"] == ["Aziz", "Azizbek"]
    # Shaxsiy ma'lumot jurnalga ko'chmaydi: o'zgargani ko'rinadi, qiymati emas
    assert update["changes"]["pinfl"] == ["***", "***"]
    assert create["changes"]["pinfl"] == [None, "***"]


async def test_logins_and_access(
    client: AsyncClient, session: AsyncSession, admin_headers: dict[str, str]
):
    await create_user(session, Role.EMPLOYEE, "alice@example.com")
    alice = await login(client, "alice@example.com")
    failed = await client.post(
        "/auth/login", json={"login": "alice@example.com", "password": "notright1"}
    )
    assert failed.status_code == 401

    log = await client.get("/audit", params={"action": "login_failed"}, headers=admin_headers)
    assert [e["entity_label"] for e in log.json()["items"]] == ["alice@example.com"]
    logins = await client.get("/audit", params={"action": "login"}, headers=admin_headers)
    assert len(logins.json()["items"]) == 2  # admin_headers va alice
    # Oddiy xodim jurnalni ko'rmaydi
    assert (await client.get("/audit", headers=alice)).status_code == 403


async def test_direct_session_changes_are_not_logged(session: AsyncSession):
    """HTTP so'rovdan tashqaridagi o'zgarishlar (CLI, demo) jurnalga tushmaydi."""
    await create_user(session, Role.EMPLOYEE, "bob@example.com")
    assert await session.scalar(select(func.count()).select_from(AuditLog)) == 0
