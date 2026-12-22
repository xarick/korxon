"""Nomzodlar: ro'yxat, vaqtinchalik kirish berish/yopish, alohida login."""

from datetime import timedelta

from sqlalchemy import Select, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.config import settings
from app.core.database import utcnow
from app.core.exceptions import BadRequest, Forbidden, NotFound, Unauthorized
from app.core.i18n import t
from app.core.schemas import apply_changes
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
from app.modules.attendance.calendar import load_rules
from app.modules.candidates.models import (
    Candidate,
    CandidateStatus,
    Interview,
    InterviewResult,
    Vacancy,
    VacancyStatus,
)
from app.modules.candidates.schemas import (
    AccessCredentials,
    CandidateCreate,
    CandidateDetail,
    CandidateRead,
    CandidateUpdate,
    HireIn,
    InterviewCreate,
    InterviewFeedback,
    InterviewRead,
    InterviewUpdate,
    VacancyCreate,
    VacancyRead,
    VacancyUpdate,
)
from app.modules.employees.enums import EmploymentStatus
from app.modules.employees.models import Employee
from app.modules.employees.schemas import EmployeeCreate
from app.modules.employees.service import create_employee
from app.modules.notifications import service as notifications
from app.modules.notifications.models import Notification
from app.modules.organization.models import Department, Position
from app.modules.users.models import User

CLOSED = (CandidateStatus.HIRED, CandidateStatus.REJECTED)


def list_query(
    q: str | None, status: CandidateStatus | None, vacancy_id: int | None = None
) -> Select:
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
    if vacancy_id:
        stmt = stmt.where(Candidate.vacancy_id == vacancy_id)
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


async def get(session: AsyncSession, candidate_id: int, lock: bool = False) -> Candidate:
    candidate = await session.get(
        Candidate, candidate_id, populate_existing=True, with_for_update=lock or None
    )
    if candidate is None:
        raise NotFound()
    return candidate


async def detail(session: AsyncSession, candidate_id: int) -> CandidateDetail:
    candidate = await get(session, candidate_id)
    [base] = await serialize(session, [candidate])
    data = CandidateDetail(**base.model_dump())
    data.assessments = await my_assessments(session, Taker(candidate_id=candidate.id))
    data.attempts = await assessments.list_attempts(session, None, None, candidate_id=candidate.id)
    interviews = await session.scalars(
        select(Interview)
        .options(joinedload(Interview.interviewer))
        .where(Interview.candidate_id == candidate.id)
        .order_by(Interview.scheduled_at.desc(), Interview.id.desc())
        .execution_options(populate_existing=True)
    )
    data.interviews = [InterviewRead.model_validate(i) for i in interviews]
    return data


async def _apply_vacancy(
    session: AsyncSession, candidate: Candidate, vacancy_id: int | None
) -> None:
    """Vakansiyaga biriktiradi; lavozim nomi bo'sh bo'lsa — vakansiyanikini oladi."""
    vacancy = await session.get(Vacancy, vacancy_id) if vacancy_id else None
    if vacancy_id and vacancy is None:
        raise BadRequest("common.invalid_reference", field="vacancy_id")
    candidate.vacancy = vacancy
    if vacancy and not candidate.position_title:
        candidate.position_title = vacancy.title


async def create(session: AsyncSession, actor: User, data: CandidateCreate) -> Candidate:
    candidate = Candidate(
        **data.model_dump(exclude={"assessment_ids", "vacancy_id"}), created_by=actor.id
    )
    await _apply_vacancy(session, candidate, data.vacancy_id)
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
    if candidate.employee_id and changes.get("status") not in (None, CandidateStatus.HIRED):
        raise BadRequest("candidate.already_hired")
    for field, value in changes.items():
        if field == "vacancy_id" or (field == "status" and value is None):
            continue
        setattr(candidate, field, value)
    if "vacancy_id" in changes:
        await _apply_vacancy(session, candidate, changes["vacancy_id"])
    # Ishga olingan yoki rad etilgan nomzodning kirishi yopiladi
    if changes.get("status") in CLOSED:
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
    if candidate.status in CLOSED:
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


# ── Ishga olish ──


async def hire(session: AsyncSession, actor: User, candidate_id: int, data: HireIn) -> Employee:
    """Nomzoddan xodim kartasini yaratadi, uning vaqtinchalik kirishini yopadi."""
    candidate = await get(session, candidate_id, lock=True)
    if candidate.employee_id:
        raise BadRequest("candidate.already_hired")
    probation = data.probation_end_date
    if probation and probation < data.hire_date:
        raise BadRequest("request.invalid_period")
    employee = await create_employee(
        session,
        actor,
        EmployeeCreate(
            **data.model_dump(),
            phone=candidate.phone,
            personal_email=candidate.email,
            employment_status=EmploymentStatus.PROBATION if probation else EmploymentStatus.ACTIVE,
        ),
    )
    candidate.employee_id = employee.id
    candidate.status = CandidateStatus.HIRED
    candidate.access_closed_at = candidate.access_closed_at or utcnow()
    return employee


# ── Vakansiyalar ──


async def list_vacancies(session: AsyncSession, status: VacancyStatus | None) -> list[VacancyRead]:
    stmt = (
        select(Vacancy)
        .options(joinedload(Vacancy.department), joinedload(Vacancy.position))
        .order_by(Vacancy.created_at.desc(), Vacancy.id.desc())
        .execution_options(populate_existing=True)
    )
    if status:
        stmt = stmt.where(Vacancy.status == status)
    counts = {
        vacancy_id: (active, hired)
        for vacancy_id, active, hired in await session.execute(
            select(
                Candidate.vacancy_id,
                func.count().filter(Candidate.status.not_in(CLOSED)),
                func.count().filter(Candidate.status == CandidateStatus.HIRED),
            )
            .where(Candidate.vacancy_id.is_not(None))
            .group_by(Candidate.vacancy_id)
        )
    }
    result = []
    for vacancy in await session.scalars(stmt):
        data = VacancyRead.model_validate(vacancy)
        data.candidates_active, data.candidates_hired = counts.get(vacancy.id, (0, 0))
        result.append(data)
    return result


async def _check_vacancy_refs(session: AsyncSession, changes: dict) -> None:
    for field, model in (("department_id", Department), ("position_id", Position)):
        if changes.get(field) and await session.get(model, changes[field]) is None:
            raise BadRequest("common.invalid_reference", field=field)


async def _get_vacancy(session: AsyncSession, vacancy_id: int) -> Vacancy:
    vacancy = await session.get(Vacancy, vacancy_id)
    if vacancy is None:
        raise NotFound()
    return vacancy


async def create_vacancy(session: AsyncSession, data: VacancyCreate) -> None:
    await _check_vacancy_refs(session, data.model_dump())
    session.add(Vacancy(**data.model_dump()))


async def update_vacancy(session: AsyncSession, vacancy_id: int, data: VacancyUpdate) -> None:
    vacancy = await _get_vacancy(session, vacancy_id)
    changes = data.model_dump(exclude_unset=True)
    await _check_vacancy_refs(session, changes)
    apply_changes(vacancy, changes, required=("title", "headcount", "status"))


async def delete_vacancy(session: AsyncSession, vacancy_id: int) -> None:
    """Nomzodlari qoladi (vakansiyasiz)."""
    await session.delete(await _get_vacancy(session, vacancy_id))


# ── Suhbatlar ──


async def _interview(session: AsyncSession, interview_id: int) -> Interview:
    interview = await session.scalar(
        select(Interview)
        .options(joinedload(Interview.candidate), joinedload(Interview.interviewer))
        .where(Interview.id == interview_id)
    )
    if interview is None:
        raise NotFound()
    return interview


async def _notify_interview(
    session: AsyncSession, interview: Interview, candidate: Candidate, interviewer: User
) -> list[Notification]:
    tz = (await load_rules(session)).tz
    return await notifications.notify(
        session,
        [interviewer],
        "interview_scheduled",
        link="/interviews",
        name=candidate.full_name,
        time=interview.scheduled_at.astimezone(tz).strftime("%d.%m.%Y %H:%M"),
        location=interview.location or "—",
    )


async def schedule_interview(
    session: AsyncSession, actor: User, candidate_id: int, data: InterviewCreate
) -> list[Notification]:
    candidate = await get(session, candidate_id, lock=True)
    if candidate.status in CLOSED:
        raise BadRequest("candidate.closed_status")
    interviewer = await session.get(User, data.interviewer_id)
    if interviewer is None or not interviewer.is_active:
        raise BadRequest("task.invalid_user")
    interview = Interview(candidate_id=candidate.id, **data.model_dump())
    session.add(interview)
    if candidate.status in (CandidateStatus.NEW, CandidateStatus.COMPLETED):
        candidate.status = CandidateStatus.INTERVIEW
    if interviewer.id == actor.id:
        return []
    return await _notify_interview(session, interview, candidate, interviewer)


async def update_interview(
    session: AsyncSession, interview_id: int, data: InterviewUpdate
) -> tuple[int, list[Notification]]:
    """HR tahriri. Vaqti yoki joyi o'zgarsa, suhbat o'tkazuvchiga xabar boradi."""
    interview = await _interview(session, interview_id)
    changes = data.model_dump(exclude_unset=True)
    before = (interview.scheduled_at, interview.location)
    apply_changes(interview, changes, required=("scheduled_at", "result"))
    moved = before != (interview.scheduled_at, interview.location)
    if not moved or interview.interviewer is None or interview.result != InterviewResult.PLANNED:
        return interview.candidate_id, []
    sent = await _notify_interview(session, interview, interview.candidate, interview.interviewer)
    return interview.candidate_id, sent


async def delete_interview(session: AsyncSession, interview_id: int) -> int:
    interview = await _interview(session, interview_id)
    await session.delete(interview)
    return interview.candidate_id


async def my_interviews(session: AsyncSession, user: User) -> list[Interview]:
    """Menga tayinlangan suhbatlar: avval rejadagilari, keyin oxirgi 30 kunlik tugaganlari."""
    return list(
        await session.scalars(
            select(Interview)
            .options(joinedload(Interview.candidate), joinedload(Interview.interviewer))
            .where(
                Interview.interviewer_id == user.id,
                or_(
                    Interview.result == InterviewResult.PLANNED,
                    Interview.scheduled_at > utcnow() - timedelta(days=30),
                ),
            )
            .order_by((Interview.result == InterviewResult.PLANNED).desc(), Interview.scheduled_at)
            .execution_options(populate_existing=True)
        )
    )


async def planned_interviews_count(session: AsyncSession, user: User) -> int:
    return (
        await session.scalar(
            select(func.count())
            .select_from(Interview)
            .where(Interview.interviewer_id == user.id, Interview.result == InterviewResult.PLANNED)
        )
        or 0
    )


async def give_feedback(
    session: AsyncSession, user: User, interview_id: int, data: InterviewFeedback
) -> list[Notification]:
    """Suhbat o'tkazuvchining xulosasi. Nomzodni qo'shgan HR'ga xabar boradi."""
    interview = await _interview(session, interview_id)
    if interview.interviewer_id != user.id:
        raise NotFound()
    if data.result not in (InterviewResult.PASSED, InterviewResult.FAILED):
        raise BadRequest("interview.result_required")
    interview.result = data.result
    interview.rating = data.rating
    interview.feedback = data.feedback
    owner_id = interview.candidate.created_by
    owner = await session.get(User, owner_id) if owner_id and owner_id != user.id else None
    if owner is None:
        return []
    return await notifications.notify(
        session,
        [owner],
        "interview_feedback",
        link=f"/candidates?open={interview.candidate_id}",
        name=interview.candidate.full_name,
        actor=user.full_name,
        result=t(f"interview.result.{data.result.value}", owner.language),
    )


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
