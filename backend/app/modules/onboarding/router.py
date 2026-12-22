"""Onboarding va offboarding API."""

from fastapi import APIRouter, BackgroundTasks, Response

from app.core.deps import CurrentUser, SessionDep, require
from app.core.exceptions import BadRequest
from app.core.permissions import Perm
from app.modules.employees.service import get_employee
from app.modules.notifications import service as notifications
from app.modules.onboarding import defaults, service
from app.modules.onboarding.models import ProcessKind, ProcessStatus
from app.modules.onboarding.schemas import (
    CompleteIn,
    MyStep,
    ProcessDetail,
    ProcessRow,
    StartIn,
    StepUpdate,
    TemplateIn,
    TemplateRead,
)
from app.modules.users.models import User

router = APIRouter(prefix="/onboarding", tags=["onboarding"])

MANAGE = require(Perm.ONBOARDING_MANAGE)


@router.get("/templates", response_model=list[TemplateRead])
async def list_templates(session: SessionDep, _: User = MANAGE):
    return await service.list_templates(session)


@router.post("/templates", response_model=TemplateRead, status_code=201)
async def create_template(data: TemplateIn, session: SessionDep, _: User = MANAGE):
    template = await service.save_template(session, data)
    await session.commit()
    return await service.get_template(session, template.id)


@router.post("/templates/defaults", response_model=list[TemplateRead], status_code=201)
async def add_default_templates(session: SessionDep, _: User = MANAGE):
    """Namuna shablonlarni qo'shish (borlari takrorlanmaydi)."""
    await defaults.add_defaults(session)
    await session.commit()
    return await service.list_templates(session)


@router.put("/templates/{template_id}", response_model=TemplateRead)
async def update_template(
    template_id: int, data: TemplateIn, session: SessionDep, _: User = MANAGE
):
    """Ketayotgan jarayonlarga ta'sir qilmaydi."""
    await service.save_template(session, data, template_id)
    await session.commit()
    return await service.get_template(session, template_id)


@router.delete("/templates/{template_id}", status_code=204)
async def delete_template(template_id: int, session: SessionDep, _: User = MANAGE):
    await service.delete_template(session, template_id)
    await session.commit()
    return Response(status_code=204)


@router.get("/my-steps", response_model=list[MyStep])
async def my_steps(user: CurrentUser, session: SessionDep):
    """Men bajarishim kerak bo'lgan bosqichlar."""
    return await service.my_steps(session, user)


@router.get("/processes", response_model=list[ProcessRow])
async def list_processes(
    session: SessionDep,
    kind: ProcessKind | None = None,
    status: ProcessStatus | None = None,
    employee_id: int | None = None,
    _: User = MANAGE,
):
    return await service.list_processes(session, kind, status, employee_id)


@router.post("/processes", response_model=ProcessDetail, status_code=201)
async def start_process(
    data: StartIn, session: SessionDep, background: BackgroundTasks, actor: User = MANAGE
):
    """Jarayonni boshlash: bosqichlar tarqatiladi, mas'ullarga xabar boradi."""
    template = await service.get_template(session, data.template_id)
    if not template.is_active:
        raise BadRequest("common.invalid_reference", field="template_id")
    employee = await get_employee(session, data.employee_id)
    process, sent = await service.start(session, actor, template, employee, data.start_date)
    await session.commit()
    notifications.schedule_delivery(background, sent)
    return await service.detail(session, actor, process.id)


@router.get("/processes/{process_id}", response_model=ProcessDetail)
async def get_process(process_id: int, user: CurrentUser, session: SessionDep):
    return await service.detail(session, user, process_id)


@router.post("/processes/{process_id}/cancel", response_model=ProcessDetail)
async def cancel_process(process_id: int, session: SessionDep, actor: User = MANAGE):
    await service.cancel(session, actor, process_id)
    await session.commit()
    return await service.detail(session, actor, process_id)


@router.post("/steps/{step_id}/complete", response_model=ProcessDetail)
async def complete_step(
    step_id: int,
    data: CompleteIn,
    user: CurrentUser,
    session: SessionDep,
    background: BackgroundTasks,
):
    process_id, sent = await service.complete_step(session, user, step_id, data.note)
    await session.commit()
    notifications.schedule_delivery(background, sent)
    return await service.detail(session, user, process_id)


@router.post("/steps/{step_id}/reopen", response_model=ProcessDetail)
async def reopen_step(step_id: int, user: CurrentUser, session: SessionDep):
    process_id = await service.reopen_step(session, user, step_id)
    await session.commit()
    return await service.detail(session, user, process_id)


@router.patch("/steps/{step_id}", response_model=ProcessDetail)
async def update_step(
    step_id: int,
    data: StepUpdate,
    session: SessionDep,
    background: BackgroundTasks,
    actor: User = MANAGE,
):
    process_id, sent = await service.update_step(session, actor, step_id, data)
    await session.commit()
    notifications.schedule_delivery(background, sent)
    return await service.detail(session, actor, process_id)
