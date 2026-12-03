"""Nomzodlar: ro'yxat, vaqtinchalik kirish berish/yopish, alohida login."""

from datetime import timedelta

from sqlalchemy import Select, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import utcnow
from app.core.exceptions import BadRequest, Forbidden, NotFound, Unauthorized
from app.core.security import (
    create_candidate_token,
    hash_password,
    readable_secret,
    verify_password,
)
from app.modules.assessments import service as assessments
from app.modules.assessments.models import (
    Assessment,
    AssessmentStatus,
    Assignment,
    Attempt,
    AttemptStatus,
)
from app.modules.assessments.schemas import AssignIn
from app.modules.assessments.taking import Taker, my_assessments
from app.modules.candidates.models import Candidate, CandidateStatus
from app.modules.candidates.schemas import (
    AccessCredentials,
    CandidateCreate,
    CandidateDetail,
    CandidateRead,
    CandidateUpdate,
)
from app.modules.users.models import User


def list_query(q: str | None, status: CandidateStatus | None) -> Select:
    stmt = select(Candidate).order_by(Candidate.created_at.desc(), Candidate.id.desc())
    for word in (q or "").split()[:5]:
        like = f"%{word}%"
        stmt = stmt.where(
            or_(
                Candidate.full_name.ilike(like),
                Candidate.phone.ilike(like),
                Candidate.position_title.ilike(like),
            )
        )
    if status:
        stmt = stmt.where(Candidate.status == status)
    return stmt


async def _progress(session: AsyncSession, ids: list[int]) -> dict[int, tuple[int, int]]:
    """Nomzod → (tayinlangan testlar, yakunlangan testlar)."""
    if not ids:
        return {}
    assigned = dict(
        (
            await session.execute(
                select(Assignment.candidate_id, func.count())
                .where(Assignment.candidate_id.in_(ids))
                .group_by(Assignment.candidate_id)
            )
        ).all()
    )
    finished = dict(
        (
            await session.execute(
                select(Attempt.candidate_id, func.count(func.distinct(Attempt.assessment_id)))
                .where(Attempt.candidate_id.in_(ids), Attempt.status != AttemptStatus.IN_PROGRESS)
                .group_by(Attempt.candidate_id)
            )
        ).all()
    )
    return {i: (assigned.get(i, 0), finished.get(i, 0)) for i in ids}


async def serialize(session: AsyncSession, items: list[Candidate]) -> list[CandidateRead]:
    progress = await _progress(session, [c.id for c in items])
    result = []
    for c in items:
        data = CandidateRead.model_validate(c)
        data.assigned_count, data.finished_count = progress.get(c.id, (0, 0))
        result.append(data)
    return result


async def get(session: AsyncSession, candidate_id: int) -> Candidate:
    candidate = await session.get(Candidate, candidate_id, populate_existing=True)
    if candidate is None:
        raise NotFound()
    return candidate


async def detail(session: AsyncSession, candidate_id: int) -> CandidateDetail:
    candidate = await get(session, candidate_id)
    [base] = await serialize(session, [candidate])
    data = CandidateDetail(**base.model_dump())
    data.assessments = await my_assessments(session, Taker(candidate_id=candidate.id))
    data.attempts = await assessments.list_attempts(session, None, None, candidate_id=candidate.id)
    return data


async def create(session: AsyncSession, actor: User, data: CandidateCreate) -> Candidate:
    candidate = Candidate(**data.model_dump(exclude={"assessment_ids"}), created_by=actor.id)
    session.add(candidate)
    await session.flush()
    for assessment_id in data.assessment_ids:
        await assessments.assign(
            session, actor, assessment_id, AssignIn(candidate_ids=[candidate.id])
        )
    return candidate


async def update(session: AsyncSession, candidate_id: int, data: CandidateUpdate) -> None:
    candidate = await get(session, candidate_id)
    changes = data.model_dump(exclude_unset=True)
    if "full_name" in changes and not changes["full_name"]:
        raise BadRequest("common.field_required", field="full_name")
    for field, value in changes.items():
        if field == "status" and value is None:
            continue
        setattr(candidate, field, value)
    # Ishga olingan yoki rad etilgan nomzodning kirishi yopiladi
    if changes.get("status") in (CandidateStatus.HIRED, CandidateStatus.REJECTED):
        candidate.access_closed_at = candidate.access_closed_at or utcnow()


async def delete(session: AsyncSession, candidate_id: int) -> None:
    await session.delete(await get(session, candidate_id))


async def _unique_login(session: AsyncSession) -> str:
    while True:
        login = f"n-{readable_secret(6)}"
        if not await session.scalar(select(Candidate.id).where(Candidate.login == login)):
            return login


async def issue_access(session: AsyncSession, candidate_id: int, days: int) -> AccessCredentials:
    """Yangi vaqtinchalik parol beradi (eski parol bekor bo'ladi) va muddatni belgilaydi."""
    candidate = await get(session, candidate_id)
    if candidate.status in (CandidateStatus.HIRED, CandidateStatus.REJECTED):
        raise BadRequest("candidate.closed_status")
    if not await session.scalar(
        select(Assignment.id).where(Assignment.candidate_id == candidate.id)
    ):
        raise BadRequest("candidate.no_assessments")
    password = readable_secret(8)
    candidate.login = candidate.login or await _unique_login(session)
    candidate.password_hash = hash_password(password)
    candidate.access_expires_at = utcnow() + timedelta(days=days)
    candidate.access_closed_at = None
    if candidate.status in (CandidateStatus.NEW, CandidateStatus.COMPLETED):
        candidate.status = CandidateStatus.TESTING
    return AccessCredentials(
        login=candidate.login,
        password=password,
        expires_at=candidate.access_expires_at,
        url=f"{settings.public_url.rstrip('/')}/exam",
    )


async def revoke_access(session: AsyncSession, candidate_id: int) -> None:
    candidate = await get(session, candidate_id)
    candidate.access_closed_at = utcnow()


# ── Nomzodning o'zi ──


async def login(session: AsyncSession, login_name: str, password: str) -> tuple[str, int]:
    candidate = await session.scalar(
        select(Candidate).where(Candidate.login == login_name.strip().lower())
    )
    valid = verify_password(password, candidate.password_hash if candidate else None)
    if candidate is None or not valid:
        raise Unauthorized("auth.invalid_credentials")
    if not candidate.access_active or candidate.access_expires_at is None:
        raise Forbidden("candidate.access_closed")
    candidate.last_login_at = utcnow()
    return create_candidate_token(candidate.id, candidate.access_expires_at)


async def close_if_finished(session: AsyncSession, candidate_id: int) -> bool:
    """Barcha tayinlangan testlar topshirilgan bo'lsa, nomzod kirishini yopadi."""
    await session.flush()  # hozirgina yakunlangan urinish holati bazaga yozilsin
    assigned = set(
        await session.scalars(
            select(Assignment.assessment_id)
            .join(Assessment, Assessment.id == Assignment.assessment_id)
            .where(
                Assignment.candidate_id == candidate_id,
                Assessment.status == AssessmentStatus.PUBLISHED,
            )
        )
    )
    attempts = (
        await session.execute(
            select(Attempt.assessment_id, Attempt.status).where(
                Attempt.candidate_id == candidate_id
            )
        )
    ).all()
    if any(status == AttemptStatus.IN_PROGRESS for _, status in attempts):
        return False
    if not assigned <= {assessment_id for assessment_id, _ in attempts}:
        return False
    candidate = await get(session, candidate_id)
    candidate.access_closed_at = candidate.access_closed_at or utcnow()
    if candidate.status == CandidateStatus.TESTING:
        candidate.status = CandidateStatus.COMPLETED
    return True
