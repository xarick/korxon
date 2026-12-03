"""Biriktirilgan fayllar: egasining huquqlari, hajm cheklovi, yuklab olish, o'chirish."""

from pathlib import Path

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.permissions import Role
from tests.conftest import create_user, login


@pytest.fixture(autouse=True)
def storage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(settings, "storage_dir", str(tmp_path))
    return tmp_path


def _files(root: Path) -> list[Path]:
    return sorted(root.rglob("*.pdf"))


async def _upload(client, headers, owner_type, owner_id, name="hisobot.pdf", content=b"%PDF-1"):
    return await client.post(
        "/attachments",
        data={"owner_type": owner_type, "owner_id": str(owner_id)},
        files={"file": (name, content, "application/pdf")},
        headers=headers,
    )


async def test_task_attachments(client: AsyncClient, session: AsyncSession, storage: Path):
    await create_user(session, Role.EMPLOYEE, "alice@example.com")
    bob = await create_user(session, Role.EMPLOYEE, "bob@example.com")
    await create_user(session, Role.EMPLOYEE, "eve@example.com")
    alice = await login(client, "alice@example.com")
    bob_h = await login(client, "bob@example.com")
    eve = await login(client, "eve@example.com")
    task = (
        await client.post("/tasks", json={"title": "Hisobot", "assignee_id": bob.id}, headers=alice)
    ).json()

    # Ijrochi fayl qo'sha oladi; nomdagi yo'l qismlari olib tashlanadi
    uploaded = await _upload(client, bob_h, "task", task["id"], name="../../etc/Hisobot 2026.pdf")
    assert uploaded.status_code == 201, uploaded.text
    item = uploaded.json()
    assert item["filename"] == "Hisobot 2026.pdf" and item["size"] == 6
    assert len(_files(storage)) == 1

    # Vazifani ko'rmaydigan odam — ro'yxatni ham, faylni ham ko'rmaydi (404)
    assert (await _upload(client, eve, "task", task["id"])).status_code == 404
    hidden = await client.get(f"/attachments/{item['id']}/download", headers=eve)
    assert hidden.status_code == 404

    listed = await client.get(
        "/attachments", params={"owner_type": "task", "owner_id": task["id"]}, headers=alice
    )
    assert listed.json()["can_upload"] is True
    # Yaratuvchi boshqalarning faylini ham o'chira oladi, ijrochi — faqat o'zinikini
    assert [a["can_delete"] for a in listed.json()["items"]] == [True]

    file = await client.get(f"/attachments/{item['id']}/download", headers=alice)
    assert file.status_code == 200 and file.content == b"%PDF-1"
    assert "attachment;" in file.headers["content-disposition"]
    assert file.headers["x-content-type-options"] == "nosniff"

    # Vazifa o'chirilsa — fayl ham
    assert (await client.delete(f"/tasks/{task['id']}", headers=alice)).status_code == 204
    assert _files(storage) == []


async def test_limits_and_types(
    client: AsyncClient, admin_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
):
    task = (await client.post("/tasks", json={"title": "T"}, headers=admin_headers)).json()
    monkeypatch.setattr(settings, "upload_max_file_mb", 1)
    big = await _upload(client, admin_headers, "task", task["id"], content=b"x" * (1024 * 1024 + 1))
    assert big.json()["detail"]["code"] == "attachment.too_large"
    empty = await _upload(client, admin_headers, "task", task["id"], content=b"")
    assert empty.json()["detail"]["code"] == "attachment.empty"

    # HTML kabi xavfli tur brauzerga octet-stream bo'lib beriladi
    page = await client.post(
        "/attachments",
        data={"owner_type": "task", "owner_id": str(task["id"])},
        files={"file": ("x.html", b"<script>1</script>", "text/html")},
        headers=admin_headers,
    )
    download = await client.get(f"/attachments/{page.json()['id']}/download", headers=admin_headers)
    assert download.headers["content-type"] == "application/octet-stream"


async def test_request_and_announcement_rules(
    client: AsyncClient, session: AsyncSession, admin_headers: dict[str, str]
):
    await create_user(session, Role.EMPLOYEE, "alice@example.com")
    alice = await login(client, "alice@example.com")
    req = await client.post(
        "/requests",
        json={"type": "expense", "amount": "150000", "reason": "Taksi"},
        headers=alice,
    )
    assert req.status_code == 201, req.text
    request_id = req.json()["id"]
    # Ariza egasi chekni qo'sha oladi (ariza ko'rib chiqilguncha)
    assert (await _upload(client, alice, "request", request_id)).status_code == 201
    cancelled = await client.post(f"/requests/{request_id}/cancel", headers=alice)
    assert cancelled.status_code == 200
    assert (await _upload(client, alice, "request", request_id)).status_code == 403

    # E'longa faqat e'lonlarni boshqaradigan fayl qo'shadi, o'quvchilar yuklab oladi
    ann = await client.post(
        "/announcements", json={"title": "Yangi tartib", "body": "..."}, headers=admin_headers
    )
    ann_id = ann.json()["id"]
    assert (await _upload(client, alice, "announcement", ann_id)).status_code == 403
    added = await _upload(client, admin_headers, "announcement", ann_id)
    assert added.status_code == 201
    listed = await client.get(
        "/attachments", params={"owner_type": "announcement", "owner_id": ann_id}, headers=alice
    )
    assert listed.json()["can_upload"] is False
    assert [a["can_delete"] for a in listed.json()["items"]] == [False]
    assert (
        await client.delete(f"/attachments/{added.json()['id']}", headers=alice)
    ).status_code == 403
    assert (
        await client.delete(f"/attachments/{added.json()['id']}", headers=admin_headers)
    ).status_code == 204
