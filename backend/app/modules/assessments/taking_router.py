"""Test topshirish API. Bir xil endpointlar ikki marta ulanadi:

- `/testing/...` — xodimlar (oddiy kirish),
- `/exam/...` — nomzodlar (vaqtinchalik alohida kirish).
"""

from collections.abc import Callable

from fastapi import APIRouter, Depends

from app.core.deps import CurrentUser, SessionDep
from app.modules.assessments import taking
from app.modules.assessments.schemas import AnswerIn, AttemptView, MyAssessment
from app.modules.assessments.taking import Taker
from app.modules.candidates.deps import CurrentCandidate


def build_router(prefix: str, tag: str, taker_dep: Callable) -> APIRouter:
    router = APIRouter(prefix=prefix, tags=[tag])

    @router.get("/assessments", response_model=list[MyAssessment])
    async def my_assessments(session: SessionDep, taker: Taker = Depends(taker_dep)):
        """Menga tayinlangan testlar."""
        result = await taking.my_assessments(session, taker)
        await session.commit()  # muddati o'tgan urinishlar yakunlangan bo'lishi mumkin
        return result

    @router.post("/assessments/{assessment_id}/start", response_model=AttemptView)
    async def start(assessment_id: int, session: SessionDep, taker: Taker = Depends(taker_dep)):
        """Testni boshlash (tugallanmagan urinish bo'lsa — davom ettirish)."""
        attempt = await taking.start(session, taker, assessment_id)
        await session.commit()
        return await taking.view(session, taker, attempt.id)

    @router.get("/attempts/{attempt_id}", response_model=AttemptView)
    async def get_attempt(attempt_id: int, session: SessionDep, taker: Taker = Depends(taker_dep)):
        """Urinish: savollar va saqlangan javoblar."""
        result = await taking.view(session, taker, attempt_id)
        await session.commit()
        return result

    @router.put("/attempts/{attempt_id}/answers/{question_id}", status_code=204)
    async def save_answer(
        attempt_id: int,
        question_id: int,
        data: AnswerIn,
        session: SessionDep,
        taker: Taker = Depends(taker_dep),
    ):
        """Javobni saqlash (har o'zgarishda avtomatik)."""
        await taking.save_answer(
            session, taker, attempt_id, question_id, data.option_ids, data.text
        )
        await session.commit()

    @router.post("/attempts/{attempt_id}/submit", response_model=AttemptView)
    async def submit(attempt_id: int, session: SessionDep, taker: Taker = Depends(taker_dep)):
        """Testni yakunlash (takroriy bosish xavfsiz)."""
        await taking.submit(session, taker, attempt_id)
        await session.commit()
        return await taking.view(session, taker, attempt_id)

    return router


async def _employee(user: CurrentUser) -> Taker:
    return Taker(user_id=user.id)


async def _candidate(candidate: CurrentCandidate) -> Taker:
    return Taker(candidate_id=candidate.id)


employee_router = build_router("/testing", "testing", _employee)
candidate_router = build_router("/exam", "exam", _candidate)
