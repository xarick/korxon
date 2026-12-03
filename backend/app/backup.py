"""Zaxira nusxa: baza (pg_dump) + biriktirilgan fayllar bitta `.tar` arxivda.

Arxiv tuzilishi (Docker'dagi `deploy/backup/backup.sh` bilan bir xil — lokal nusxani
serverga tiklash va aksincha mumkin):

    db.dump      — pg_dump -Fc (siqilgan, pg_restore bilan tiklanadi)
    storage/...  — biriktirilgan fayllar

Lokal ishlatiladi (Docker'siz): kompyuterda pg_dump/pg_restore bo'lishi kerak.
"""

import os
import shutil
import subprocess
import tarfile
import tempfile
from datetime import datetime
from pathlib import Path

from sqlalchemy.engine import make_url

from app.core.config import settings

DUMP_NAME = "db.dump"
STORAGE_NAME = "storage"
# Tiklashdan oldin public sxemadagi barcha jadvallar o'chiriladi: eski nusxani yangi kodli
# bazaga tiklaganda ortiqcha jadvallar qolib, `make migrate` buzilmasin
DROP_ALL_TABLES = """
DO $$
DECLARE r record;
BEGIN
  FOR r IN SELECT tablename FROM pg_tables WHERE schemaname = 'public' LOOP
    EXECUTE 'DROP TABLE IF EXISTS public.' || quote_ident(r.tablename) || ' CASCADE';
  END LOOP;
END $$;
"""


class BackupError(RuntimeError):
    pass


def _pg_env() -> tuple[dict[str, str], str]:
    """libpq muhit o'zgaruvchilari (parol buyruq qatorida ko'rinmasin) va baza nomi."""
    url = make_url(settings.database_url)
    env = dict(os.environ)
    env.update(
        {
            "PGHOST": url.host or "localhost",
            "PGPORT": str(url.port or 5432),
            "PGUSER": url.username or "",
            "PGPASSWORD": url.password or "",
        }
    )
    return env, url.database or ""


def _tool(name: str) -> str:
    path = shutil.which(name)
    if path is None:
        raise BackupError(
            f"{name} topilmadi. PostgreSQL klient vositalarini o'rnating "
            "(Ubuntu: sudo apt install postgresql-client)"
        )
    return path


def _run(args: list[str], env: dict[str, str]) -> None:
    result = subprocess.run(args, env=env, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise BackupError(result.stderr.strip() or f"{args[0]} xato bilan tugadi")


def create(backup_dir: Path, suffix: str = "") -> Path:
    """Arxiv yaratadi va uning yo'lini qaytaradi."""
    env, database = _pg_env()
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    target = backup_dir / f"korxon-{stamp}{f'-{suffix}' if suffix else ''}.tar"
    storage = Path(settings.storage_dir)
    with tempfile.TemporaryDirectory() as tmp:
        dump = Path(tmp) / DUMP_NAME
        _run([_tool("pg_dump"), "-Fc", "--no-owner", "-f", str(dump), database], env)
        partial = target.with_suffix(".tar.part")
        with tarfile.open(partial, "w") as archive:
            archive.add(dump, arcname=DUMP_NAME)
            if storage.is_dir():
                archive.add(storage, arcname=STORAGE_NAME)
        partial.rename(target)  # yarim yozilgan arxiv to'liq nusxa bo'lib ko'rinmasin
    return target


def _safe_members(archive: tarfile.TarFile) -> list[tarfile.TarInfo]:
    allowed = []
    for member in archive.getmembers():
        name = member.name
        if name != DUMP_NAME and name != STORAGE_NAME and not name.startswith(f"{STORAGE_NAME}/"):
            continue
        if not (member.isfile() or member.isdir()):
            continue  # havola va qurilmalar tiklanmaydi
        allowed.append(member)
    return allowed


def restore(archive_path: Path, safety_dir: Path | None = None) -> Path | None:
    """Bazani va fayllarni arxivdagi holatga qaytaradi (hozirgisi o'chiriladi).

    `safety_dir` berilsa, avval hozirgi holatning nusxasi olinadi (uning yo'li qaytariladi).
    """
    if not archive_path.is_file():
        raise BackupError(f"Fayl topilmadi: {archive_path}")
    env, database = _pg_env()
    storage = Path(settings.storage_dir)
    with tempfile.TemporaryDirectory() as tmp, tarfile.open(archive_path) as archive:
        members = _safe_members(archive)
        if not any(m.name == DUMP_NAME for m in members):
            raise BackupError("Arxivda db.dump yo'q — bu Korxon zaxira nusxasi emas")
        # filter="data": arxivdan tashqariga yozish va xavfli huquqlar bloklanadi
        archive.extractall(tmp, members=members, filter="data")
        safety = create(safety_dir, suffix="before-restore") if safety_dir else None
        # Jadvallarni o'chirish va tiklash bitta tranzaksiyada: biror qadam xato bersa,
        # baza o'zgarmay qoladi
        drop_sql, restore_sql = Path(tmp) / "drop.sql", Path(tmp) / "restore.sql"
        drop_sql.write_text(DROP_ALL_TABLES)
        _run(
            [
                _tool("pg_restore"),
                "--no-owner",
                "--no-privileges",
                "-f",
                str(restore_sql),
                str(Path(tmp) / DUMP_NAME),
            ],
            env,
        )
        _run(
            [
                _tool("psql"),
                "-q",
                "-v",
                "ON_ERROR_STOP=1",
                "--single-transaction",
                "-d",
                database,
                "-f",
                str(drop_sql),
                "-f",
                str(restore_sql),
            ],
            env,
        )
        restored = Path(tmp) / STORAGE_NAME
        if storage.exists():
            shutil.rmtree(storage)
        if restored.is_dir():
            shutil.copytree(restored, storage)
        else:
            storage.mkdir(parents=True, exist_ok=True)
    return safety
