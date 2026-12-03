"""Testlarni boshqarish API (HR, `assessments.manage`)."""

from fastapi import APIRouter, BackgroundTasks, Query, Response

from app.core.deps import SessionDep, require
from app.core.permissions import Perm
from app.modules.assessments import service
from app.modules.assessments.models import AssessmentStatus, AttemptStatus
from app.modules.assessments.schemas import (
    AssessmentCreate,
    AssessmentDetail,
    AssessmentRead,
    AssessmentUpdate,
    AssignIn,
    AssignmentRow,
    AssignResult,
    AttemptReview,
    AttemptRow,
    GradesIn,
    QuestionsIn,
)
from app.modules.notifications import service as notifications
from app.modules.users.models import User

router = APIRouter(prefix="/assessments", tags=["assessments"])

MANAGE = require(Perm.ASSESSMENTS_MANAGE)


@router.get("", response_model=list[AssessmentRead])
async def list_assessments(
    session: SessionDep,
    status: AssessmentStatus | None = None,
    q: str | None = Query(None, max_length=100),
    _: User = MANAGE,
):
    """Testlar ro'yxati (savollar, tayinlanganlar va natijalar soni bilan)."""
    return await service.list_assessments(session, status, q)


@router.post("", response_model=AssessmentDetail, status_code=201)
async def create(data: AssessmentCreate, session: SessionDep, actor: User = MANAGE):
    """Yangi test (qoralama)."""
    item = await service.create(session, actor, data)
    await session.commit()
    return await service.detail(session, item.id)


@router.get("/attempts", response_model=list[AttemptRow])
async def list_attempts(
    session: SessionDep,
    assessment_id: int | None = None,
    status: AttemptStatus | None = None,
    _: User = MANAGE,
):
    """Topshirilgan urinishlar (masalan, tekshiruv kutayotganlar)."""
    return await service.list_attempts(session, assessment_id, status)


@router.get("/attempts/{attempt_id}", response_model=AttemptReview)
async def review(attempt_id: int, session: SessionDep, _: User = MANAGE):
    """Urinish: har bir savolga javob, to'g'ri variantlar va ballar."""
    return await service.review(session, attempt_id)


@router.post("/attempts/{attempt_id}/grade", response_model=AttemptReview)
async def grade(
    attempt_id: int,
    data: GradesIn,
    session: SessionDep,
    background: BackgroundTasks,
    actor: User = MANAGE,
):
    """Ochiq javoblarni baholash."""
    sent = await service.grade(session, actor, attempt_id, data)
    await session.commit()
    notifications.schedule_delivery(background, sent)
    return await service.review(session, attempt_id)


@router.get("/{assessment_id}", response_model=AssessmentDetail)
async def detail(assessment_id: int, session: SessionDep, _: User = MANAGE):
    """Test va savollari (to'g'ri javoblar bilan)."""
    return await service.detail(session, assessment_id)


@router.patch("/{assessment_id}", response_model=AssessmentDetail)
async def update(assessment_id: int, data: AssessmentUpdate, session: SessionDep, _: User = MANAGE):
    """Sozlamalar va holat (qoralama / e'lon qilingan / arxiv)."""
    await service.update(session, assessment_id, data)
    await session.commit()
    return await service.detail(session, assessment_id)


@router.put("/{assessment_id}/questions", response_model=AssessmentDetail)
async def replace_questions(
    assessment_id: int, data: QuestionsIn, session: SessionDep, _: User = MANAGE
):
    """Savollarni saqlash (ro'yxat to'liq almashtiriladi)."""
    await service.replace_questions(session, assessment_id, data.questions)
    await session.commit()
    return await service.detail(session, assessment_id)


@router.post("/{assessment_id}/duplicate", response_model=AssessmentDetail, status_code=201)
async def duplicate(assessment_id: int, session: SessionDep, actor: User = MANAGE):
    """Nusxa olish (topshirilgan testni o'zgartirish uchun)."""
    item = await service.duplicate(session, actor, assessment_id)
    await session.commit()
    return await service.detail(session, item.id)


@router.delete("/{assessment_id}", status_code=204)
async def delete(assessment_id: int, session: SessionDep, _: User = MANAGE):
    """O'chirish (hech kim topshirmagan bo'lsa; aks holda arxivlang)."""
    await service.delete(session, assessment_id)
    await session.commit()
    return Response(status_code=204)


@router.get("/{assessment_id}/assignments", response_model=list[AssignmentRow])
async def assignments(assessment_id: int, session: SessionDep, _: User = MANAGE):
    """Kimga tayinlangan va natijalari."""
    return await service.assignments(session, assessment_id)


@router.post("/{assessment_id}/assign", response_model=AssignResult)
async def assign(
    assessment_id: int,
    data: AssignIn,
    session: SessionDep,
    background: BackgroundTasks,
    actor: User = MANAGE,
):
    """Xodimlar, bo'limlar yoki nomzodlarga tayinlash. Xodimlarga bildirishnoma boradi."""
    result, sent = await service.assign(session, actor, assessment_id, data)
    await session.commit()
    notifications.schedule_delivery(background, sent)
    return result


@router.delete("/{assessment_id}/assignments/{assignment_id}", status_code=204)
async def unassign(assessment_id: int, assignment_id: int, session: SessionDep, _: User = MANAGE):
    """Tayinlashni bekor qilish (hali boshlanmagan bo'lsa)."""
    await service.unassign(session, assessment_id, assignment_id)
    await session.commit()
    return Response(status_code=204)
