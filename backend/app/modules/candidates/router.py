"""Nomzodlar API: HR uchun boshqarish va nomzodning o'zi uchun kirish."""

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request, Response

from app.core.deps import CurrentUser, SessionDep, require
from app.core.exceptions import Forbidden, Unauthorized
from app.core.permissions import Perm
from app.core.ratelimit import candidate_login_guard
from app.core.schemas import Page, PageParams, make_page, paginate
from app.modules.candidates import service
from app.modules.candidates.deps import CurrentCandidate
from app.modules.candidates.models import CandidateStatus, VacancyStatus
from app.modules.candidates.schemas import (
    AccessCredentials,
    AccessIn,
    CandidateCreate,
    CandidateDetail,
    CandidateLogin,
    CandidateMe,
    CandidateRead,
    CandidateToken,
    CandidateUpdate,
    HireIn,
    InterviewCreate,
    InterviewFeedback,
    InterviewUpdate,
    MyInterview,
    VacancyCreate,
    VacancyRead,
    VacancyUpdate,
)
from app.modules.notifications import service as notifications
from app.modules.onboarding import service as onboarding
from app.modules.onboarding.models import ProcessKind
from app.modules.users.models import User

router = APIRouter(prefix="/candidates", tags=["candidates"])
vacancies_router = APIRouter(prefix="/vacancies", tags=["candidates"])
interviews_router = APIRouter(prefix="/interviews", tags=["candidates"])
exam_auth_router = APIRouter(prefix="/exam", tags=["exam"])

MANAGE = require(Perm.CANDIDATES_MANAGE)


@router.get("", response_model=Page[CandidateRead])
async def list_candidates(
    session: SessionDep,
    params: PageParams = Depends(),
    q: str | None = Query(None, max_length=100),
    status: CandidateStatus | None = None,
    vacancy_id: int | None = None,
    _: User = MANAGE,
):
    """Nomzodlar ro'yxati."""
    items, total = await paginate(session, service.list_query(q, status, vacancy_id), params)
    return make_page(await service.serialize(session, items), total, params)


@router.post("", response_model=CandidateDetail, status_code=201)
async def create_candidate(data: CandidateCreate, session: SessionDep, actor: User = MANAGE):
    """Yangi nomzod (ixtiyoriy ravishda testlar bilan)."""
    candidate = await service.create(session, actor, data)
    await session.commit()
    return await service.detail(session, candidate.id)


@router.get("/{candidate_id}", response_model=CandidateDetail)
async def get_candidate(candidate_id: int, session: SessionDep, _: User = MANAGE):
    """Nomzod: testlari va natijalari."""
    return await service.detail(session, candidate_id)


@router.patch("/{candidate_id}", response_model=CandidateDetail)
async def update_candidate(
    candidate_id: int, data: CandidateUpdate, session: SessionDep, _: User = MANAGE
):
    """Nomzodni tahrirlash (holati: ishga olindi / rad etildi va h.k.)."""
    await service.update(session, candidate_id, data)
    await session.commit()
    return await service.detail(session, candidate_id)


@router.delete("/{candidate_id}", status_code=204)
async def delete_candidate(candidate_id: int, session: SessionDep, _: User = MANAGE):
    """Nomzodni va uning natijalarini o'chirish."""
    await service.delete(session, candidate_id)
    await session.commit()
    return Response(status_code=204)


@router.post("/{candidate_id}/access", response_model=AccessCredentials)
async def issue_access(candidate_id: int, data: AccessIn, session: SessionDep, _: User = MANAGE):
    """Vaqtinchalik login-parol berish (yoki yangilash). Parol faqat shu javobda ko'rinadi."""
    credentials = await service.issue_access(session, candidate_id, data.days)
    await session.commit()
    return credentials


@router.delete("/{candidate_id}/access", status_code=204)
async def revoke_access(candidate_id: int, session: SessionDep, _: User = MANAGE):
    """Kirishni darhol yopish."""
    await service.revoke_access(session, candidate_id)
    await session.commit()
    return Response(status_code=204)


@router.post("/{candidate_id}/hire", response_model=CandidateDetail)
async def hire_candidate(
    candidate_id: int,
    data: HireIn,
    session: SessionDep,
    background: BackgroundTasks,
    actor: User = MANAGE,
):
    """Ishga olish: xodim kartasi yaratiladi (va avtomatik onboarding boshlanadi).
    `employees.write` ruxsati ham kerak."""
    if not actor.can(Perm.EMPLOYEES_WRITE):
        raise Forbidden()
    employee = await service.hire(session, actor, candidate_id, data)
    sent = await onboarding.auto_start(session, actor, employee, ProcessKind.ONBOARDING)
    await session.commit()
    notifications.schedule_delivery(background, sent)
    return await service.detail(session, candidate_id)


@router.post("/{candidate_id}/interviews", response_model=CandidateDetail, status_code=201)
async def schedule_interview(
    candidate_id: int,
    data: InterviewCreate,
    session: SessionDep,
    background: BackgroundTasks,
    actor: User = MANAGE,
):
    """Suhbat belgilash. O'tkazuvchiga bildirishnoma boradi."""
    sent = await service.schedule_interview(session, actor, candidate_id, data)
    await session.commit()
    notifications.schedule_delivery(background, sent)
    return await service.detail(session, candidate_id)


# ── Vakansiyalar ──


@vacancies_router.get("", response_model=list[VacancyRead])
async def list_vacancies(
    session: SessionDep, status: VacancyStatus | None = None, _: User = MANAGE
):
    """Vakansiyalar va ulardagi nomzodlar soni."""
    return await service.list_vacancies(session, status)


@vacancies_router.post("", status_code=204)
async def create_vacancy(data: VacancyCreate, session: SessionDep, _: User = MANAGE):
    """Yangi vakansiya."""
    await service.create_vacancy(session, data)
    await session.commit()


@vacancies_router.patch("/{vacancy_id}", status_code=204)
async def update_vacancy(
    vacancy_id: int, data: VacancyUpdate, session: SessionDep, _: User = MANAGE
):
    """Vakansiyani tahrirlash yoki yopish."""
    await service.update_vacancy(session, vacancy_id, data)
    await session.commit()


@vacancies_router.delete("/{vacancy_id}", status_code=204)
async def delete_vacancy(vacancy_id: int, session: SessionDep, _: User = MANAGE):
    """Vakansiyani o'chirish. Nomzodlar qoladi."""
    await service.delete_vacancy(session, vacancy_id)
    await session.commit()


# ── Suhbatlar ──


@interviews_router.get("/mine", response_model=list[MyInterview])
async def my_interviews(user: CurrentUser, session: SessionDep):
    """Men o'tkazadigan suhbatlar."""
    return await service.my_interviews(session, user)


@interviews_router.post("/{interview_id}/feedback", status_code=204)
async def give_feedback(
    interview_id: int,
    data: InterviewFeedback,
    user: CurrentUser,
    session: SessionDep,
    background: BackgroundTasks,
):
    """Suhbat xulosasi (faqat o'tkazuvchi)."""
    sent = await service.give_feedback(session, user, interview_id, data)
    await session.commit()
    notifications.schedule_delivery(background, sent)


@interviews_router.patch("/{interview_id}", response_model=CandidateDetail)
async def update_interview(
    interview_id: int,
    data: InterviewUpdate,
    session: SessionDep,
    background: BackgroundTasks,
    _: User = MANAGE,
):
    """Suhbatni ko'chirish yoki natijasini yozish (HR)."""
    candidate_id, sent = await service.update_interview(session, interview_id, data)
    await session.commit()
    notifications.schedule_delivery(background, sent)
    return await service.detail(session, candidate_id)


@interviews_router.delete("/{interview_id}", response_model=CandidateDetail)
async def delete_interview(interview_id: int, session: SessionDep, _: User = MANAGE):
    """Suhbatni o'chirish."""
    candidate_id = await service.delete_interview(session, interview_id)
    await session.commit()
    return await service.detail(session, candidate_id)


@exam_auth_router.post("/login", response_model=CandidateToken)
async def exam_login(data: CandidateLogin, request: Request, session: SessionDep):
    """Nomzod kirishi (HR bergan vaqtinchalik login-parol bilan)."""
    ip = request.client.host if request.client else None
    candidate_login_guard.check(ip, data.login)
    try:
        token, expires_in = await service.login(session, data.login, data.password)
    except Unauthorized:
        candidate_login_guard.failed(ip, data.login)
        raise
    candidate_login_guard.succeeded(ip, data.login)
    await session.commit()
    return CandidateToken(access_token=token, expires_in=expires_in)


@exam_auth_router.get("/me", response_model=CandidateMe)
async def exam_me(candidate: CurrentCandidate):
    """Nomzod haqida qisqa ma'lumot."""
    return CandidateMe(
        id=candidate.id,
        full_name=candidate.full_name,
        position_title=candidate.position_title,
        access_expires_at=candidate.access_expires_at,
    )
