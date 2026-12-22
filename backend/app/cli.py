"""Boshqaruv buyruqlari.

uv run python -m app.cli db-create          # lokal PostgreSQL'da user va baza yaratish
uv run python -m app.cli seed               # tizim rollari + birinchi super admin
uv run python -m app.cli create-superadmin
uv run python -m app.cli seed-demo          # bazani tozalab, demo'ni boshidan yaratish
uv run python -m app.cli backup             # baza + fayllar zaxira nusxasi (../backups)
uv run python -m app.cli restore FILE       # zaxira nusxadan tiklash
"""

import asyncio
import os
import sys
from collections.abc import Coroutine
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

import typer
from sqlalchemy import select

import app.models  # noqa: F401
from app.core.config import settings
from app.core.database import SessionLocal, engine, utcnow
from app.core.permissions import Role
from app.core.security import hash_password
from app.core.utils import normalize_email
from app.demo import seed
from app.demo.data import DEMO_ACCOUNTS, DEMO_PASSWORD
from app.modules.access.service import sync_system_roles
from app.modules.users.models import User
from app.modules.users.service import clear_totp

cli = typer.Typer(help="Korxon boshqaruv buyruqlari", no_args_is_help=True)


def _run[T](coro: Coroutine[Any, Any, T]) -> T:
    """Korutinani ishga tushiradi va ulanishlar pulini o'sha event loop'da yopadi.

    Aks holda bitta buyruqda `asyncio.run` ikki marta chaqirilsa, puldagi ulanish
    yopilgan loop'ga bog'langan bo'lib qoladi.
    """

    async def wrapper() -> T:
        try:
            return await coro
        finally:
            await engine.dispose()

    return asyncio.run(wrapper())


@cli.command("db-create")
def db_create(
    admin_user: str = typer.Option("postgres", help="PostgreSQL superuser"),
    admin_password: str = typer.Option(
        None, envvar="PGPASSWORD", help="Superuser paroli (so'raladi, agar berilmasa)"
    ),
) -> None:
    """`.env` dagi DATABASE_URL bo'yicha PostgreSQL'da foydalanuvchi va bazani yaratadi."""
    import asyncpg

    url = urlparse(settings.database_url.replace("+asyncpg", ""))
    user, password = unquote(url.username or ""), unquote(url.password or "")
    name = url.path.lstrip("/").split("?")[0]
    host, port = url.hostname or "localhost", url.port or 5432
    if admin_password is None:
        admin_password = typer.prompt(
            f"PostgreSQL '{admin_user}' paroli", hide_input=True, default="", show_default=False
        )

    async def run() -> None:
        conn = await asyncpg.connect(
            host=host,
            port=port,
            user=admin_user,
            password=admin_password or None,
            database="postgres",
        )
        try:
            if await conn.fetchval("SELECT 1 FROM pg_roles WHERE rolname = $1", user):
                typer.echo(f"• Foydalanuvchi bor: {user}")
            else:
                # Test bazasini (`<baza>_test`) yaratishi uchun CREATEDB beriladi
                quoted = password.replace("'", "''")
                await conn.execute(f"CREATE ROLE \"{user}\" LOGIN CREATEDB PASSWORD '{quoted}'")
                typer.secho(f"✔ Foydalanuvchi yaratildi: {user}", fg="green")
            if await conn.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", name):
                typer.echo(f"• Baza bor: {name}")
            else:
                await conn.execute(f'CREATE DATABASE "{name}" OWNER "{user}"')
                typer.secho(f"✔ Baza yaratildi: {name}", fg="green")
        finally:
            await conn.close()

    try:
        asyncio.run(run())
    except (OSError, asyncpg.PostgresError) as e:
        typer.secho(f"✘ PostgreSQL'ga ulanib bo'lmadi ({host}:{port}): {e}", fg="red")
        typer.echo("PostgreSQL o'rnatilgan va ishlab turganini, superuser parolini tekshiring.")
        raise typer.Exit(1) from e


@cli.command("seed")
def seed_base(
    email: str = typer.Option(None, envvar="ADMIN_EMAIL", help="Birinchi super admin emaili"),
    password: str = typer.Option(None, envvar="ADMIN_PASSWORD", help="Uning paroli"),
) -> None:
    """Tizim rollarini yaratadi va super admin bo'lmasa — uni yaratadi. Qayta ishlatish xavfsiz."""
    email = email or settings.admin_email or None
    password = password or settings.admin_password or None

    async def run() -> tuple[int, bool]:
        async with SessionLocal() as session:
            roles = await sync_system_roles(session)
            await session.commit()
            has_admin = bool(
                await session.scalar(select(User.id).where(User.role == Role.SUPER_ADMIN.value))
            )
            return roles, has_admin

    roles, has_admin = _run(run())
    typer.secho(f"✔ Tizim rollari tayyor (yangi: {roles})", fg="green")
    if has_admin:
        typer.echo("• Super admin allaqachon bor")
        return
    if not (email and password) and sys.stdin.isatty() and not os.environ.get("CI"):
        typer.echo("Birinchi super admin hisobini yarating:")
        email = email or typer.prompt("Email")
        password = password or typer.prompt(
            "Parol (kamida 8 belgi)", hide_input=True, confirmation_prompt=True
        )
    if not (email and password):
        typer.secho(
            "! Super admin yo'q. .env'da ADMIN_EMAIL va ADMIN_PASSWORD ni bering yoki: "
            "make superadmin",
            fg="yellow",
        )
        return
    if settings.environment == "production" and password == "admin12345":
        typer.secho(
            "✘ Production'da namunaviy parol bo'lmaydi: .env'da ADMIN_PASSWORD ni almashtiring",
            fg="red",
        )
        raise typer.Exit(1)
    create_superadmin(email=email, full_name="Super Admin", password=password)


@cli.command("create-superadmin")
def create_superadmin(
    email: str = typer.Option(..., prompt="Email"),
    full_name: str = typer.Option("Super Admin", prompt="To'liq ism"),
    password: str = typer.Option(
        ..., prompt="Parol (kamida 8 belgi)", hide_input=True, confirmation_prompt=True
    ),
) -> None:
    """Super admin hisobini yaratadi (yoki mavjudining parolini yangilaydi)."""
    if len(password) < 8:
        typer.secho("Parol kamida 8 belgidan iborat bo'lishi kerak", fg="red")
        raise typer.Exit(1)

    async def run() -> str:
        async with SessionLocal() as session:
            # users.role -> roles: rollar bo'lmasa (make seed hali ishlamagan), avval yaratiladi
            await sync_system_roles(session)
            address = normalize_email(email)
            user = await session.scalar(select(User).where(User.email == address))
            action = "yangilandi"
            if user is None:
                user = User(email=address, full_name=full_name, password_hash="")
                session.add(user)
                action = "yaratildi"
            user.full_name = full_name
            user.role = Role.SUPER_ADMIN.value
            user.is_active = True
            user.password_hash = hash_password(password)
            user.password_changed_at = utcnow()
            clear_totp(user)  # serverga kira oladigan odam uchun: telefon yo'qolganda ham kirish
            await session.commit()
            return action

    action = _run(run())
    typer.secho(f"✔ Super admin {action}: {email}", fg="green")


@cli.command("seed-demo")
def seed_demo() -> None:
    """Bazadagi hamma ma'lumotni o'chirib, demo'ni boshidan yaratadi. Production'da ishlamaydi."""
    if settings.environment == "production":
        typer.secho(
            "✘ ENVIRONMENT=production: demo bazadagi hamma ma'lumotni o'chiradi, shuning uchun "
            "production'da ishlamaydi.",
            fg="red",
        )
        raise typer.Exit(1)

    async def run() -> dict[str, int]:
        async with SessionLocal() as session:
            await seed.reset(session)
            return await seed.seed(session)

    result = _run(run())
    typer.secho("✔ Demo ma'lumotlar yaratildi:", fg="green")
    for key, value in result.items():
        typer.echo(f"   {key}: {value}")
    typer.echo(f"\nDemo akkauntlar (parol: {DEMO_PASSWORD}):")
    for account in DEMO_ACCOUNTS:
        typer.echo(f"   {account.role.value:<12} {account.email}")


@cli.command("backup")
def backup_create(
    directory: Path = typer.Option(Path("../backups"), "--dir", help="Arxivlar papkasi"),
) -> None:
    """Baza va biriktirilgan fayllarni bitta arxivga saqlaydi."""
    from app import backup

    try:
        path = backup.create(directory)
    except backup.BackupError as exc:
        typer.secho(f"✘ {exc}", fg="red")
        raise typer.Exit(1) from exc
    size = path.stat().st_size / 1024 / 1024
    typer.secho(f"✔ Zaxira nusxa: {path.resolve()} ({size:.1f} MB)", fg="green")


@cli.command("restore")
def backup_restore(
    file: Path = typer.Argument(..., help="make backup yaratgan .tar fayl"),
    yes: bool = typer.Option(False, "--yes", help="Tasdiq so'ralmasin"),
) -> None:
    """Bazani va fayllarni zaxira nusxadagi holatga qaytaradi. Hozirgi ma'lumot o'chadi!"""
    from app import backup

    database = settings.database_url.rsplit("/", 1)[-1].split("?")[0]
    if not yes:
        typer.secho(
            f"Diqqat: «{database}» bazasidagi va {settings.storage_dir}/ papkadagi hozirgi "
            f"ma'lumotlar {file.name} dagi holat bilan almashtiriladi.",
            fg="yellow",
        )
        if typer.prompt("Davom etish uchun bazaning nomini yozing") != database:
            typer.echo("Bekor qilindi.")
            raise typer.Exit(1)
    try:
        safety = backup.restore(file, safety_dir=file.parent)
    except backup.BackupError as exc:
        typer.secho(f"✘ {exc}", fg="red")
        raise typer.Exit(1) from exc
    if safety:
        typer.echo(f"   Tiklashdan oldingi holat saqlandi: {safety.resolve()}")
    typer.secho("✔ Tiklandi. Keyin: make migrate (kod yangiroq bo'lsa)", fg="green")


if __name__ == "__main__":
    cli()
