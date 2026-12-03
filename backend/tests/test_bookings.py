"""Bron qilish: resurslar, to'qnashuv, bekor qilish huquqi, parallel so'rovlar."""

import asyncio
from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Role
from app.modules.notifications.models import Notification
from tests.conftest import create_user, login


def _at(hours: float, minutes: int = 0) -> str:
    """Ertangi kun 00:00 UTC dan boshlab `hours` soat keyin (ISO)."""
    base = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    return (base + timedelta(days=1, hours=hours, minutes=minutes)).isoformat()


async def _room(client: AsyncClient, headers: dict[str, str], **extra) -> int:
    response = await client.post(
        "/bookings/resources",
        json={"name": "Katta majlis xonasi", "kind": "room", "capacity": 12, **extra},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def test_overlap_and_cancel_rights(
    client: AsyncClient, session: AsyncSession, admin_headers: dict[str, str]
):
    room = await _room(client, admin_headers)
    await create_user(session, Role.EMPLOYEE, "alice@example.com")
    bob = await create_user(session, Role.EMPLOYEE, "bob@example.com")
    alice_h = await login(client, "alice@example.com")
    bob_h = await login(client, "bob@example.com")

    # Oddiy xodim resurs qo'sha olmaydi, lekin ro'yxatni ko'radi
    denied = await client.post(
        "/bookings/resources", json={"name": "X", "kind": "room"}, headers=alice_h
    )
    assert denied.status_code == 403
    listed = await client.get("/bookings/resources", headers=alice_h)
    assert [r["id"] for r in listed.json()] == [room]

    first = await client.post(
        "/bookings",
        json={"resource_id": room, "title": "Planyorka", "start_at": _at(9), "end_at": _at(10)},
        headers=alice_h,
    )
    assert first.status_code == 201, first.text
    assert first.json()["can_cancel"] is True

    # Ustma-ust tushadi → 409, kim band qilgani bilan
    clash = await client.post(
        "/bookings",
        json={"resource_id": room, "title": "Demo", "start_at": _at(9, 30), "end_at": _at(11)},
        headers=bob_h,
    )
    assert clash.status_code == 409
    assert clash.json()["detail"]["code"] == "booking.overlap"
    # Tutash vaqt ([10:00, 11:00)) — to'qnashuv emas
    adjacent = await client.post(
        "/bookings",
        json={"resource_id": room, "title": "Demo", "start_at": _at(10), "end_at": _at(11)},
        headers=bob_h,
    )
    assert adjacent.status_code == 201, adjacent.text

    # Hamma bronlarni ko'radi; bekor qilish — faqat egasi yoki boshqaruvchi
    day = await client.get("/bookings", params={"start": _at(0), "end": _at(24)}, headers=bob_h)
    assert [(b["title"], b["can_cancel"]) for b in day.json()] == [
        ("Planyorka", False),
        ("Demo", True),
    ]
    forbidden = await client.delete(f"/bookings/{first.json()['id']}", headers=bob_h)
    assert forbidden.status_code == 400
    mine = await client.get("/bookings/my", headers=bob_h)
    assert [b["resource"]["name"] for b in mine.json()] == ["Katta majlis xonasi"]

    # Administrator boshqa birovning bronini bekor qiladi → egasiga xabar
    by_admin = await client.delete(f"/bookings/{adjacent.json()['id']}", headers=admin_headers)
    assert by_admin.status_code == 204
    types = await session.scalars(select(Notification.type).where(Notification.user_id == bob.id))
    assert list(types) == ["booking_cancelled"]

    # Bronlari bor resurs o'chirilmaydi, faqat faolsizlantiriladi
    removed = await client.delete(f"/bookings/resources/{room}", headers=admin_headers)
    assert removed.status_code == 400
    await client.put(
        f"/bookings/resources/{room}",
        json={"name": "Katta majlis xonasi", "kind": "room", "is_active": False},
        headers=admin_headers,
    )
    inactive = await client.post(
        "/bookings",
        json={"resource_id": room, "title": "Yana", "start_at": _at(12), "end_at": _at(13)},
        headers=alice_h,
    )
    assert inactive.json()["detail"]["code"] == "booking.resource_inactive"


async def test_validation(client: AsyncClient, admin_headers: dict[str, str]):
    room = await _room(client, admin_headers)

    async def book(start: str, end: str) -> str:
        response = await client.post(
            "/bookings",
            json={"resource_id": room, "title": "T", "start_at": start, "end_at": end},
            headers=admin_headers,
        )
        return response.json()["detail"]["code"]

    past = (datetime.now(UTC) - timedelta(hours=3)).isoformat()
    assert await book(past, _at(1)) == "booking.in_past"
    assert await book(_at(10), _at(9)) == "booking.invalid_period"
    assert await book(_at(1), _at(24 * 40)) == "booking.too_long"
    assert await book("2030-01-01T10:00:00", "2030-01-01T11:00:00") == "booking.timezone_required"
    too_wide = await client.get(
        "/bookings", params={"start": _at(0), "end": _at(24 * 70)}, headers=admin_headers
    )
    assert too_wide.status_code == 400


async def test_concurrent_requests_do_not_double_book(
    client: AsyncClient, admin_headers: dict[str, str]
):
    """Bir vaqtda kelgan ikki so'rovdan faqat bittasi o'tadi (resurs qatori qulflanadi)."""
    room = await _room(client, admin_headers)
    payload = {"resource_id": room, "title": "Bir vaqtda", "start_at": _at(14), "end_at": _at(15)}
    results = await asyncio.gather(
        *(client.post("/bookings", json=payload, headers=admin_headers) for _ in range(4))
    )
    assert sorted(r.status_code for r in results) == [201, 409, 409, 409]
