"""Urinish yakunlanganda nima bo'ladi — qanday yakunlanganidan qat'i nazar.

Urinish uch xil yakunlanadi: topshiruvchi «Yakunlash»ni bosadi, muddat o'tgach keyingi
murojaatda avtomatik yakunlanadi yoki fon jarayoni (`jobs.expire_overdue`) yakunlaydi —
topshiruvchi brauzerni yopib ketgan bo'lsa ham. Har uchala holatda HR bir xil xabardor bo'ladi.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.assessments import service
from app.modules.assessments.models import Attempt
from app.modules.candidates import service as candidates
from app.modules.candidates.models import Candidate
from app.modules.courses import service as courses
from app.modules.notifications import service as notifications
from app.modules.users.models import User


async def attempt_finished(session: AsyncSession, attempt: Attempt) -> None:
    """Tekshirish kerak bo'lsa test muallifiga xabar; nomzod hammasini topshirgan bo'lsa —
    uning kirishi yopiladi. Telegram xabari commit'dan keyin yuboriladi."""
    if attempt.candidate_id is not None:
        candidate = await session.get(Candidate, attempt.candidate_id)
        name = candidate.full_name if candidate else "—"
    else:
        user = await session.get(User, attempt.user_id) if attempt.user_id else None
        name = user.full_name if user else "—"
    sent = await service.notify_submitted(session, attempt, name)
    notifications.deliver_after_commit(session, sent)
    notifications.deliver_after_commit(session, await courses.on_attempt_graded(session, attempt))
    if attempt.candidate_id is not None:
        await candidates.close_if_finished(session, attempt.candidate_id)
