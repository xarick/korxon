"""RBAC: rollar, guruhlar, shaxsiy ruxsat/taqiq va imtiyozni oshirib bo'lmasligi."""

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Role
from tests.conftest import create_user, login


async def test_effective_permissions_layers(
    client: AsyncClient, session: AsyncSession, admin_headers
):
    user = await create_user(session, Role.EMPLOYEE, "worker@example.com")
    me = await login(client, "worker@example.com")
    assert (await client.get("/auth/me", headers=me)).json()["permissions"] == []
    assert (await client.get("/announcements?manage=true", headers=me)).status_code == 200
    assert (
        await client.post("/announcements", json={"title": "x", "body": "y"}, headers=me)
    ).status_code == 403

    # Guruh orqali ruxsat
    group = await client.post(
        "/access/groups",
        json={"name_uz": "HR", "permissions": ["announcements.manage"], "user_ids": [user.id]},
        headers=admin_headers,
    )
    assert group.status_code == 201, group.text
    assert group.json()["members"][0]["id"] == user.id
    perms = (await client.get("/auth/me", headers=me)).json()["permissions"]
    assert perms == ["announcements.manage"]

    # Shaxsiy taqiq guruhdan ustun, shaxsiy ruxsat qo'shiladi
    access = await client.put(
        f"/access/users/{user.id}",
        json={
            "overrides": [
                {"permission": "announcements.manage", "effect": "deny"},
                {"permission": "surveys.manage", "effect": "allow"},
            ]
        },
        headers=admin_headers,
    )
    assert access.status_code == 200, access.text
    assert access.json()["effective"] == ["surveys.manage"]
    assert [g["name_uz"] for g in access.json()["groups"]] == ["HR"]
    perms = (await client.get("/auth/me", headers=me)).json()["permissions"]
    assert perms == ["surveys.manage"]


async def test_roles_crud_and_assignment(client: AsyncClient, session: AsyncSession, admin_headers):
    roles = (await client.get("/access/roles", headers=admin_headers)).json()
    assert {r["code"] for r in roles} >= {"super_admin", "admin", "employee"}
    assert next(r for r in roles if r["code"] == "admin")["users_count"] == 1

    created = await client.post(
        "/access/roles",
        json={
            "code": "hr",
            "name_uz": "Kadrlar",
            "permissions": ["employees.read_all", "employees.write"],
        },
        headers=admin_headers,
    )
    assert created.status_code == 201, created.text
    role_id = created.json()["id"]
    dup = await client.post(
        "/access/roles", json={"code": "hr", "name_uz": "X"}, headers=admin_headers
    )
    assert dup.status_code == 409

    user = await create_user(session, Role.EMPLOYEE, "hr@example.com")
    assert (
        await client.patch(f"/users/{user.id}", json={"role": "hr"}, headers=admin_headers)
    ).json()["role"] == "hr"
    assert (
        await client.patch(f"/users/{user.id}", json={"role": "nope"}, headers=admin_headers)
    ).status_code == 400
    hr = await login(client, "hr@example.com")
    assert sorted((await client.get("/auth/me", headers=hr)).json()["permissions"]) == [
        "employees.read_all",
        "employees.write",
    ]

    # Rolni tahrirlash darhol kuchga kiradi
    await client.patch(
        f"/access/roles/{role_id}",
        json={"permissions": ["employees.read_all"]},
        headers=admin_headers,
    )
    assert (await client.get("/auth/me", headers=hr)).json()["permissions"] == [
        "employees.read_all"
    ]

    # Foydalanuvchisi bor rol va tizim rolini o'chirib bo'lmaydi
    assert (
        await client.delete(f"/access/roles/{role_id}", headers=admin_headers)
    ).status_code == 400
    system = next(r for r in roles if r["code"] == "employee")
    deleted = await client.delete(f"/access/roles/{system['id']}", headers=admin_headers)
    assert deleted.json()["detail"]["code"] == "access.system_role"
    super_role = next(r for r in roles if r["code"] == "super_admin")
    fixed = await client.patch(
        f"/access/roles/{super_role['id']}", json={"permissions": []}, headers=admin_headers
    )
    assert fixed.status_code == 403  # admin super admin rolini boshqara olmaydi


async def test_no_privilege_escalation(client: AsyncClient, session: AsyncSession, admin_headers):
    # Faqat access.manage ga ega "kichik admin"
    roles = await client.post(
        "/access/roles",
        json={
            "code": "access_admin",
            "name_uz": "Ruxsatlar",
            "permissions": ["access.manage", "users.manage"],
        },
        headers=admin_headers,
    )
    assert roles.status_code == 201
    junior = await create_user(session, Role.EMPLOYEE, "junior@example.com")
    await client.patch(f"/users/{junior.id}", json={"role": "access_admin"}, headers=admin_headers)
    other = await create_user(session, Role.EMPLOYEE, "other@example.com")
    h = await login(client, "junior@example.com")

    grant = await client.put(
        f"/access/users/{other.id}",
        json={"overrides": [{"permission": "employees.delete", "effect": "allow"}]},
        headers=h,
    )
    assert grant.status_code == 403
    assert grant.json()["detail"]["code"] == "access.cannot_grant"
    ok = await client.put(
        f"/access/users/{other.id}",
        json={"overrides": [{"permission": "users.manage", "effect": "allow"}]},
        headers=h,
    )
    assert ok.status_code == 200
    # O'zida yo'q ruxsatli rolni ham bera olmaydi
    assert (
        await client.patch(f"/users/{other.id}", json={"role": "admin"}, headers=h)
    ).status_code == 403
    escalate = await client.post(
        "/access/groups", json={"name_uz": "G", "permissions": ["organization.manage"]}, headers=h
    )
    assert escalate.status_code == 403


async def test_cannot_manage_more_privileged_account(
    client: AsyncClient, session: AsyncSession, admin_headers
):
    # «Kadrlar» roli: hisoblarni boshqaradi va xodimlarni o'chiradi, lekin admin emas
    await client.post(
        "/access/roles",
        json={
            "code": "hr_users",
            "name_uz": "Kadrlar",
            "permissions": ["users.manage", "employees.delete", "employees.read_all"],
        },
        headers=admin_headers,
    )
    hr = await create_user(session, Role.EMPLOYEE, "hr@example.com")
    await client.patch(f"/users/{hr.id}", json={"role": "hr_users"}, headers=admin_headers)
    boss = await create_user(session, Role.DIRECTOR, "boss@example.com")
    worker = await create_user(session, Role.EMPLOYEE, "worker@example.com")
    h = await login(client, "hr@example.com")

    # Direktor parolini almashtirib, uning nomidan kirib olish mumkin emas
    takeover = await client.patch(f"/users/{boss.id}", json={"password": "hacked12345"}, headers=h)
    assert takeover.status_code == 403
    assert takeover.json()["detail"]["code"] == "user.cannot_manage_higher"
    assert (
        await client.patch(f"/users/{boss.id}", json={"is_active": False}, headers=h)
    ).status_code == 403
    # Oddiy xodimni boshqara oladi; parol almashsa eski sessiyalar yopiladi
    # Xodim boshqa qurilmada kirgan (refresh cookie klientda qoladi)
    await login(client, "worker@example.com")
    reset = await client.patch(f"/users/{worker.id}", json={"password": "newpass12345"}, headers=h)
    assert reset.status_code == 200
    assert (await client.post("/auth/refresh")).status_code == 401

    # Xodim kartasini o'chirish orqali ham direktor hisobini o'chirib bo'lmaydi
    employee = await client.post(
        "/employees",
        json={"last_name": "Bosh", "first_name": "Direktor"},
        headers=admin_headers,
    )
    assert employee.status_code == 201, employee.text
    await client.patch(
        f"/users/{boss.id}", json={"employee_id": employee.json()["id"]}, headers=admin_headers
    )
    assert (
        await client.delete(f"/employees/{employee.json()['id']}", headers=h)
    ).status_code == 403


async def test_cannot_revoke_permissions_you_lack(
    client: AsyncClient, session: AsyncSession, admin_headers
):
    group = await client.post(
        "/access/groups",
        json={"name_uz": "Moliya", "permissions": ["organization.manage"]},
        headers=admin_headers,
    )
    member = await create_user(session, Role.EMPLOYEE, "member@example.com")
    await client.put(
        f"/access/users/{member.id}",
        json={"group_ids": [group.json()["id"]]},
        headers=admin_headers,
    )
    await client.post(
        "/access/roles",
        json={"code": "access_admin", "name_uz": "Ruxsatlar", "permissions": ["access.manage"]},
        headers=admin_headers,
    )
    junior = await create_user(session, Role.EMPLOYEE, "junior@example.com")
    await client.patch(f"/users/{junior.id}", json={"role": "access_admin"}, headers=admin_headers)
    h = await login(client, "junior@example.com")

    remove = await client.put(f"/access/users/{member.id}", json={"group_ids": []}, headers=h)
    assert remove.status_code == 403
    delete = await client.delete(f"/access/groups/{group.json()['id']}", headers=h)
    assert delete.status_code == 403
    assert (
        await client.delete(f"/access/groups/{group.json()['id']}", headers=admin_headers)
    ).status_code == 204
