"""Avtomatik eslatmalar sozlamasi."""

from fastapi import APIRouter

from app.core.deps import SessionDep, require
from app.core.permissions import Perm
from app.modules.reminders import service
from app.modules.reminders.service import ReminderSettings
from app.modules.users.models import User

router = APIRouter(prefix="/reminders", tags=["reminders"])


@router.get("/settings", response_model=ReminderSettings)
async def get_settings(session: SessionDep, _: User = require(Perm.ORGANIZATION_MANAGE)):
    """Eslatmalar yoqilganmi va qaysi soatda yuboriladi."""
    return await service.get_settings(session)


@router.put("/settings", response_model=ReminderSettings)
async def save_settings(
    data: ReminderSettings, session: SessionDep, _: User = require(Perm.ORGANIZATION_MANAGE)
):
    await service.save_settings(session, data)
    await session.commit()
    return data
