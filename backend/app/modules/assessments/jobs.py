"""Fon vazifasi: muddati o'tgan, lekin hech kim yakunlamagan urinishlarni yakunlash.

Topshiruvchi brauzerni yopib ketsa, uning urinishi shu yerda yakunlanadi va HR natijani
(yoki tekshirish so'rovini) kutib qolmaydi.
"""

import asyncio
import logging

from sqlalchemy import select

from app.core import database
from app.core.database import utcnow
from app.modules.assessments.models import Attempt, AttemptStatus
from app.modules.assessments.taking import GRACE, finish_attempt

logger = logging.getLogger(__name__)

INTERVAL_SECONDS = 60
BATCH = 100


async def expire_overdue() -> int:
    """Muddati o'tgan urinishlarni yakunlaydi. Nechta yakunlanganini qaytaradi."""
    async with database.SessionLocal() as session:
        attempts = list(
            await session.scalars(
                select(Attempt)
                .where(
                    Attempt.status == AttemptStatus.IN_PROGRESS,
                    Attempt.deadline_at.is_not(None),
                    Attempt.deadline_at < utcnow() - GRACE,
                )
                .order_by(Attempt.deadline_at)
                .limit(BATCH)
                # Hozir boshqa so'rov yakunlayotgan urinishni o'tkazib yuborish
                .with_for_update(skip_locked=True)
            )
        )
        finished = 0
        for attempt in attempts:
            finished += await finish_attempt(session, attempt)
        await session.commit()
        return finished


async def run_forever() -> None:
    """Ilova ishlab turgan vaqtda har daqiqada tekshiradi."""
    while True:
        try:
            count = await expire_overdue()
            if count:
                logger.info("Muddati o'tgan %s ta test urinishi yakunlandi", count)
        except Exception:
            logger.exception("Muddati o'tgan urinishlarni yakunlashda xato")
        await asyncio.sleep(INTERVAL_SECONDS)
