"""Test muhiti: alohida `<baza>_test` bazasi, har bir testdan keyin jadvallar tozalanadi."""

import atexit
import os
import shutil
import tempfile
from collections.abc import AsyncIterator

os.environ["ENVIRONMENT"] = "test"
os.environ["TELEGRAM_BOT_TOKEN"] = ""
os.environ["DEMO_MODE"] = "false"
os.environ["SECRET_KEY"] = "test-secret-key-that-is-long-enough-for-hs256"
# Testlar haqiqiy fayllarga (backend/storage) tegmasin, .env'dagi SMTP ham ishlatilmasin
_storage = tempfile.mkdtemp(prefix="korxon-test-storage-")
atexit.register(shutil.rmtree, _storage, True)
os.environ["STORAGE_DIR"] = _storage
os.environ["SMTP_HOST"] = ""

from app.core.config import settings  # noqa: E402

_base_url, _, _db_name = settings.database_url.rpartition("/")
# pytest-xdist bilan parallel ishlaganda har bir jarayonga alohida baza
_worker = os.environ.get("PYTEST_XDIST_WORKER", "")
TEST_DATABASE_URL = f"{_base_url}/{_db_name.split('?')[0]}_test{_worker and f'_{_worker}'}"
settings.database_url = TEST_DATABASE_URL

import asyncpg  # noqa: E402
import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine  # noqa: E402
from sqlalchemy.pool import NullPool  # noqa: E402

import app.core.database as database  # noqa: E402
from app.core.database import Base  # noqa: E402
from app.core.permissions import Role  # noqa: E402
from app.core.ratelimit import candidate_login_guard, employee_login_guard, reset_guard  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.main import app  # noqa: E402
from app.modules.access.service import sync_system_roles  # noqa: E402
from app.modules.employees.models import Employee  # noqa: E402
from app.modules.users.models import User  # noqa: E402

PASSWORD = "secret-pass-123"


async def _ensure_database() -> None:
    dsn = TEST_DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")
    server_dsn, _, name = dsn.rpartition("/")
    conn = await asyncpg.connect(f"{server_dsn}/postgres")
    try:
        exists = await conn.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", name)
        if not exists:
            await conn.execute(f'CREATE DATABASE "{name}"')
    finally:
        await conn.close()


@pytest.fixture(scope="session", autouse=True)
async def _database() -> AsyncIterator[None]:
    await _ensure_database()
    engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
    database.engine = engine
    database.SessionLocal.configure(bind=engine)
    async with engine.connect() as conn:
        # Har bir buyruq alohida tranzaksiyada: aks holda parallel jarayonlar PostgreSQL'ning
        # qulflar chegarasidan (max_locks_per_transaction) oshib ketadi
        await conn.execution_options(isolation_level="AUTOCOMMIT")
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()


@pytest.fixture(autouse=True)
async def _clean_tables() -> AsyncIterator[None]:
    employee_login_guard.clear()
    candidate_login_guard.clear()
    reset_guard.clear()
    async with database.SessionLocal() as s:
        await sync_system_roles(s)
        await s.commit()
    yield
    tables = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
    async with database.engine.begin() as conn:
        await conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))


@pytest.fixture
async def session() -> AsyncIterator[AsyncSession]:
    async with database.SessionLocal() as s:
        yield s


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test/api/v1") as c:
        yield c


async def create_user(
    session: AsyncSession,
    role: Role = Role.EMPLOYEE,
    email: str | None = None,
    employee: Employee | None = None,
) -> User:
    """Test foydalanuvchisi (ixtiyoriy ravishda xodimga bog'langan)."""
    user = User(
        email=email or f"{role.value}@example.com",
        full_name=f"Test {role.value}",
        password_hash=hash_password(PASSWORD),
        role=role.value,
    )
    session.add(user)
    await session.flush()
    if employee:
        employee.user_id = user.id
    await session.commit()
    return user


async def login(client: AsyncClient, email: str) -> dict[str, str]:
    """Login qilib, Authorization sarlavhasini qaytaradi."""
    response = await client.post("/auth/login", json={"login": email, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
async def admin_headers(client: AsyncClient, session: AsyncSession) -> dict[str, str]:
    user = await create_user(session, Role.ADMIN)
    return await login(client, user.email or "")
