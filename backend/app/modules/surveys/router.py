"""So'rovnomalar API."""

from fastapi import APIRouter, BackgroundTasks, Response
from pydantic import BaseModel

from app.core.deps import CurrentUser, SessionDep, require
from app.core.permissions import Perm
from app.modules.notifications import service as notifications
from app.modules.surveys import service
from app.modules.surveys.models import SurveyStatus
from app.modules.surveys.schemas import (
    ResponseIn,
    SurveyCreate,
    SurveyDetail,
    SurveyOut,
    SurveyResults,
    SurveyUpdate,
)
from app.modules.users.models import User

router = APIRouter(prefix="/surveys", tags=["surveys"])

MANAGE = require(Perm.SURVEYS_MANAGE)


class StatusIn(BaseModel):
    status: SurveyStatus


@router.get("", response_model=list[SurveyOut])
async def list_surveys(user: CurrentUser, session: SessionDep, manage: bool = False):
    """Menga mo'ljallangan so'rovnomalar. `manage=true` — barchasi, qoralamalar bilan."""
    return await service.list_surveys(session, user, manage)


@router.post("", response_model=SurveyDetail, status_code=201)
async def create(data: SurveyCreate, session: SessionDep, actor: User = MANAGE):
    """Yangi so'rovnoma (qoralama)."""
    survey = await service.create(session, actor, data)
    await session.commit()
    return await service.detail(session, actor, survey.id)


@router.get("/{survey_id}", response_model=SurveyDetail)
async def detail(survey_id: int, user: CurrentUser, session: SessionDep):
    """So'rovnoma va savollari."""
    return await service.detail(session, user, survey_id)


@router.patch("/{survey_id}", response_model=SurveyDetail)
async def update(survey_id: int, data: SurveyUpdate, session: SessionDep, actor: User = MANAGE):
    """Tahrirlash (savollarni faqat qoralamada)."""
    await service.update(session, survey_id, data)
    await session.commit()
    return await service.detail(session, actor, survey_id)


@router.post("/{survey_id}/status", response_model=SurveyDetail)
async def set_status(
    survey_id: int,
    data: StatusIn,
    session: SessionDep,
    background: BackgroundTasks,
    actor: User = MANAGE,
):
    """Boshlash (auditoriyaga bildirishnoma), yopish yoki qoralamaga qaytarish."""
    sent = await service.set_status(session, actor, survey_id, data.status)
    await session.commit()
    notifications.schedule_delivery(background, sent)
    return await service.detail(session, actor, survey_id)


@router.delete("/{survey_id}", status_code=204)
async def delete(survey_id: int, session: SessionDep, _: User = MANAGE):
    """So'rovnomani javoblari bilan o'chirish."""
    await service.delete(session, survey_id)
    await session.commit()
    return Response(status_code=204)


@router.post("/{survey_id}/responses", status_code=204)
async def respond(survey_id: int, data: ResponseIn, user: CurrentUser, session: SessionDep):
    """Ovoz berish (bir marta)."""
    await service.respond(session, user, survey_id, data)
    await session.commit()
    return Response(status_code=204)


@router.get("/{survey_id}/results", response_model=SurveyResults)
async def results(survey_id: int, user: CurrentUser, session: SessionDep):
    """Natijalar (boshqaruvchiga; ruxsat berilgan bo'lsa — ovoz berganlarga ham)."""
    return await service.results(session, user, survey_id)
