"""Login, refresh token aylanishi, logout va parol almashtirish."""

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Role
from app.modules.auth.router import REFRESH_COOKIE
from tests.conftest import PASSWORD, create_user, login


async def test_login_success_and_me(client: AsyncClient, session: AsyncSession):
    await create_user(session, Role.MANAGER, email="boss@example.com")
    headers = await login(client, "BOSS@example.com")  # email katta-kichik harfga sezgir emas
    assert REFRESH_COOKIE in client.cookies

    response = await client.get("/auth/me", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["user"]["role"] == "manager"
    assert "employees.read_department" in body["permissions"]
    assert "employees.write" not in body["permissions"]


async def test_login_wrong_password_localized(client: AsyncClient, session: AsyncSession):
    await create_user(session, email="a@example.com")
    response = await client.post(
        "/auth/login",
        json={"login": "a@example.com", "password": "wrong"},
        headers={"Accept-Language": "ru"},
    )
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "auth.invalid_credentials"
    assert response.json()["detail"]["message"] == "Неверный логин или пароль"


async def test_login_by_phone(client: AsyncClient, session: AsyncSession):
    user = await create_user(session, email="p@example.com")
    user.phone = "+998001234567"
    await session.commit()
    response = await client.post(
        "/auth/login", json={"login": "00 123-45-67", "password": PASSWORD}
    )
    assert response.status_code == 200


async def test_inactive_user_cannot_login(client: AsyncClient, session: AsyncSession):
    user = await create_user(session, email="off@example.com")
    user.is_active = False
    await session.commit()
    response = await client.post(
        "/auth/login", json={"login": "off@example.com", "password": PASSWORD}
    )
    assert response.status_code == 403


async def test_requires_token(client: AsyncClient):
    response = await client.get("/auth/me")
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "auth.not_authenticated"


async def test_refresh_rotates_and_logout_revokes(client: AsyncClient, session: AsyncSession):
    await create_user(session, email="r@example.com")
    await login(client, "r@example.com")
    first = client.cookies[REFRESH_COOKIE]

    response = await client.post("/auth/refresh")
    assert response.status_code == 200
    assert response.json()["access_token"]
    second = client.cookies[REFRESH_COOKIE]
    assert second != first

    # Bir vaqtda ochilgan boshqa tab eski token bilan keladi — grace muddatida qabul qilinadi
    client.cookies.clear()
    client.cookies.set(REFRESH_COOKIE, first)
    assert (await client.post("/auth/refresh")).status_code == 200

    client.cookies.clear()
    client.cookies.set(REFRESH_COOKIE, second)
    assert (await client.post("/auth/logout")).status_code == 204
    client.cookies.set(REFRESH_COOKIE, second)
    assert (await client.post("/auth/refresh")).status_code == 401


async def test_change_password(client: AsyncClient, session: AsyncSession):
    await create_user(session, email="c@example.com")
    headers = await login(client, "c@example.com")
    bad = await client.post(
        "/auth/change-password",
        json={"current_password": "nope", "new_password": "new-password-1"},
        headers=headers,
    )
    assert bad.status_code == 400
    ok = await client.post(
        "/auth/change-password",
        json={"current_password": PASSWORD, "new_password": "new-password-1"},
        headers=headers,
    )
    assert ok.status_code == 204
    relogin = await client.post(
        "/auth/login", json={"login": "c@example.com", "password": "new-password-1"}
    )
    assert relogin.status_code == 200


async def test_update_language(client: AsyncClient, session: AsyncSession):
    await create_user(session, email="l@example.com")
    headers = await login(client, "l@example.com")
    response = await client.patch("/auth/me", json={"language": "ru"}, headers=headers)
    assert response.status_code == 200
    assert response.json()["user"]["language"] == "ru"


async def test_login_rate_limit(client: AsyncClient, session: AsyncSession):
    await create_user(session, Role.EMPLOYEE, "worker@example.com")
    await create_user(session, Role.ADMIN, "admin@example.com")
    for _ in range(5):
        wrong = await client.post(
            "/auth/login", json={"login": "worker@example.com", "password": "x"}
        )
        assert wrong.status_code == 401
    # 6-urinish: to'g'ri parol bilan ham — kutish kerak
    blocked = await client.post(
        "/auth/login", json={"login": "worker@example.com", "password": PASSWORD}
    )
    assert blocked.status_code == 429
    assert blocked.json()["detail"]["code"] == "auth.too_many_attempts"
    assert int(blocked.headers["Retry-After"]) > 0
    # Boshqa hisob shu IP'dan bemalol kira oladi
    assert (
        await client.post("/auth/login", json={"login": "admin@example.com", "password": PASSWORD})
    ).status_code == 200


async def test_successful_login_resets_counter(client: AsyncClient, session: AsyncSession):
    await create_user(session, Role.EMPLOYEE, "worker@example.com")
    for _ in range(3):
        for _ in range(4):
            await client.post("/auth/login", json={"login": "worker@example.com", "password": "x"})
        ok = await client.post(
            "/auth/login", json={"login": "worker@example.com", "password": PASSWORD}
        )
        assert ok.status_code == 200
