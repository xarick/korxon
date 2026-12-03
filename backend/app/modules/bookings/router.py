"""Bron qilish API: majlis xonalari, mashinalar, jihozlar."""

from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, Response

from app.core.deps import CurrentUser, SessionDep, require
from app.core.permissions import Perm
from app.modules.bookings import service
from app.modules.bookings.schemas import BookingIn, BookingRead, MyBooking, ResourceIn, ResourceRead
from app.modules.notifications import service as notifications
from app.modules.users.models import User

router = APIRouter(prefix="/bookings", tags=["bookings"])

Manager = require(Perm.BOOKINGS_MANAGE)


@router.get("/resources", response_model=list[ResourceRead])
async def list_resources(user: CurrentUser, session: SessionDep, all: bool = False):
    """Faol resurslar. `all=true` — faolsizlari ham (faqat boshqaruvchi uchun)."""
    return await service.list_resources(session, all and user.can(Perm.BOOKINGS_MANAGE))


@router.post("/resources", response_model=ResourceRead, status_code=201)
async def create_resource(data: ResourceIn, session: SessionDep, _: User = Manager):
    resource = await service.save_resource(session, data)
    await session.commit()
    return resource


@router.put("/resources/{resource_id}", response_model=ResourceRead)
async def update_resource(
    resource_id: int, data: ResourceIn, session: SessionDep, _: User = Manager
):
    resource = await service.save_resource(session, data, resource_id)
    await session.commit()
    return resource


@router.delete("/resources/{resource_id}", status_code=204)
async def delete_resource(resource_id: int, session: SessionDep, _: User = Manager):
    await service.delete_resource(session, resource_id)
    await session.commit()
    return Response(status_code=204)


@router.get("", response_model=list[BookingRead])
async def list_bookings(
    user: CurrentUser,
    session: SessionDep,
    start: datetime,
    end: datetime,
    resource_id: int | None = None,
):
    """Oraliqdagi bronlar (ko'pi bilan 62 kun). Hamma ko'radi: kim, qachon, nima uchun."""
    return await service.list_bookings(session, user, start, end, resource_id)


@router.get("/my", response_model=list[MyBooking])
async def my_bookings(user: CurrentUser, session: SessionDep):
    """Mening kelgusi bronlarim."""
    return await service.my_bookings(session, user)


@router.post("", response_model=BookingRead, status_code=201)
async def create_booking(data: BookingIn, user: CurrentUser, session: SessionDep):
    """Bron qilish. Vaqt band bo'lsa — 409 (kim band qilgani bilan)."""
    booking = await service.create_booking(session, user, data)
    await session.commit()
    booking.user = user
    return service.serialize(booking, user)


@router.delete("/{booking_id}", status_code=204)
async def cancel_booking(
    booking_id: int, user: CurrentUser, session: SessionDep, background: BackgroundTasks
):
    sent = await service.cancel_booking(session, user, booking_id)
    await session.commit()
    notifications.schedule_delivery(background, sent)
    return Response(status_code=204)
