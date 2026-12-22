"""Onboarding va offboarding: jarayonni boshlash, bosqichlarni bajarish."""

from datetime import date, timedelta

from sqlalchemy import exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.core.database import utcnow
from app.core.exceptions import BadRequest, Forbidden, NotFound
from app.core.modules import Module
from app.core.permissions import Perm
from app.modules.assets.models import Asset
from app.modules.courses import service as courses
from app.modules.courses.models import Course, CourseEnrollment, CourseStatus
from app.modules.employees.models import Employee
from app.modules.employees.schemas import EmployeeMini
from app.modules.employees.service import close_account, get_employee
from app.modules.notifications import service as notifications
from app.modules.notifications.models import Notification
from app.modules.onboarding.models import (
    AssigneeKind,
    OnboardingProcess,
    OnboardingStep,
    OnboardingTemplate,
    OnboardingTemplateStep,
    ProcessKind,
    ProcessStatus,
    StepAction,
)
from app.modules.onboarding.schemas import (
    MyStep,
    ProcessDetail,
    ProcessRow,
    StepRead,
    StepUpdate,
    TemplateIn,
)
from app.modules.organization.toggles import enabled_modules, is_enabled
from app.modules.organization.tree import department_heads
from app.modules.users.models import User

# ── Shablonlar ──


def _template_query():
    return (
        select(OnboardingTemplate)
        .options(selectinload(OnboardingTemplate.steps).joinedload(OnboardingTemplateStep.assignee))
        .execution_options(populate_existing=True)
    )


async def list_templates(session: AsyncSession) -> list[OnboardingTemplate]:
    rows = await session.scalars(
        _template_query().order_by(OnboardingTemplate.kind.desc(), OnboardingTemplate.name)
    )
    return list(rows)


async def get_template(session: AsyncSession, template_id: int) -> OnboardingTemplate:
    template = await session.scalar(_template_query().where(OnboardingTemplate.id == template_id))
    if template is None:
        raise NotFound()
    return template


async def save_template(
    session: AsyncSession, data: TemplateIn, template_id: int | None = None
) -> OnboardingTemplate:
    steps = []
    for position, item in enumerate(data.steps):
        fields = item.model_dump()
        if item.assignee_kind != AssigneeKind.USER:
            fields["assignee_id"] = None
        elif not item.assignee_id or await session.get(User, item.assignee_id) is None:
            raise BadRequest("onboarding.assignee_required", step=item.title)
        if item.action != StepAction.COURSE:
            fields["course_id"] = None
        elif not item.course_id or await session.get(Course, item.course_id) is None:
            raise BadRequest("onboarding.course_required", step=item.title)
        steps.append(OnboardingTemplateStep(position=position, **fields))
    template = (
        await get_template(session, template_id) if template_id else OnboardingTemplate(steps=[])
    )
    for field, value in data.model_dump(exclude={"steps"}).items():
        setattr(template, field, value)
    template.steps = steps
    session.add(template)
    await session.flush()
    return template


async def delete_template(session: AsyncSession, template_id: int) -> None:
    await session.delete(await get_template(session, template_id))


# ── Jarayonni boshlash ──


async def _manager_of(session: AsyncSession, employee: Employee) -> int | None:
    """Rahbarning foydalanuvchi ID si: kartadagi rahbar yoki bo'lim boshlig'i."""
    candidates = [employee.manager_id] if employee.manager_id else []
    if employee.department_id:
        candidates += await department_heads(session, employee.department_id)
    for employee_id in candidates:
        if employee_id == employee.id:
            continue
        user_id = await session.scalar(
            select(User.id)
            .join(Employee, Employee.user_id == User.id)
            .where(Employee.id == employee_id, User.is_active.is_(True))
        )
        if user_id:
            return user_id
    return None


async def start(
    session: AsyncSession,
    actor: User,
    template: OnboardingTemplate,
    employee: Employee,
    start_date: date,
) -> tuple[OnboardingProcess, list[Notification]]:
    # Ikki kishi bir vaqtda boshlasa ham bitta jarayon ochilsin
    await session.execute(select(Employee.id).where(Employee.id == employee.id).with_for_update())
    if await session.scalar(
        select(OnboardingProcess.id).where(
            OnboardingProcess.employee_id == employee.id,
            OnboardingProcess.kind == template.kind,
            OnboardingProcess.status == ProcessStatus.ACTIVE,
        )
    ):
        raise BadRequest("onboarding.already_active")
    manager_id = await _manager_of(session, employee)
    owner = {
        AssigneeKind.EMPLOYEE: employee.user_id,
        AssigneeKind.MANAGER: manager_id,
        AssigneeKind.INITIATOR: actor.id,
    }

    people = {*owner.values(), *(s.assignee_id for s in template.steps)} - {None}
    active = set(
        await session.scalars(select(User.id).where(User.id.in_(people), User.is_active.is_(True)))
    )

    def assignee(step: OnboardingTemplateStep) -> int:
        # Mas'ul topilmasa (xodimda hisob yo'q yoki yopilgan) — boshlagan odam bajaradi
        user_id = owner.get(step.assignee_kind, step.assignee_id)
        return user_id if user_id in active else actor.id

    process = OnboardingProcess(
        kind=template.kind,
        name=template.name,
        employee_id=employee.id,
        start_date=start_date,
        created_by_id=actor.id,
        steps=[
            OnboardingStep(
                position=s.position,
                title=s.title,
                description=s.description,
                action=s.action,
                course_id=s.course_id,
                assignee_kind=s.assignee_kind,
                assignee_id=assignee(s),
                due_date=start_date + timedelta(days=s.due_days),
            )
            for s in template.steps
        ],
    )
    session.add(process)
    await session.flush()
    sent = await _assign_courses(session, process, employee, actor)
    by_user: dict[int, int] = {}
    for step in process.steps:
        if step.assignee_id and step.assignee_id != actor.id and step.done_at is None:
            by_user[step.assignee_id] = by_user.get(step.assignee_id, 0) + 1
    users = await session.scalars(select(User).where(User.id.in_(by_user)))
    for user in users.all():
        sent += await notifications.notify(
            session,
            [user],
            f"{process.kind.value}_started",
            link=f"/onboarding?open={process.id}",
            name=employee.full_name,
            count=by_user[user.id],
        )
    return process, sent + await _finish_if_done(session, process, actor)


async def account_linked(
    session: AsyncSession, actor: User, employee_id: int
) -> list[Notification]:
    """Xodimga hisob ochilganda (yoki yoqilganda): vaqtincha boshqa odamda turgan bosqichlari
    o'ziga o'tadi, kurslari tayinlanadi."""
    await session.flush()
    employee = await get_employee(session, employee_id)
    user = await session.get(User, employee.user_id) if employee.user_id else None
    if user is None or not user.is_active or not await is_enabled(session, Module.ONBOARDING):
        return []
    ids = await session.scalars(
        select(OnboardingProcess.id)
        .where(
            OnboardingProcess.employee_id == employee.id,
            OnboardingProcess.kind == ProcessKind.ONBOARDING,
            OnboardingProcess.status == ProcessStatus.ACTIVE,
        )
        .with_for_update()
    )
    sent: list[Notification] = []
    for process_id in ids.all():
        process = await session.scalar(_process_query().where(OnboardingProcess.id == process_id))
        assert process
        moved = [
            s
            for s in process.steps
            if s.assignee_kind == AssigneeKind.EMPLOYEE
            and s.done_at is None
            and s.assignee_id != user.id
        ]
        for step in moved:
            step.assignee_id = user.id
        sent += await _assign_courses(session, process, employee, actor)
        if count := sum(s.done_at is None for s in moved):
            sent += await notifications.notify(
                session,
                [user],
                "onboarding_started",
                link=f"/onboarding?open={process.id}",
                name=employee.full_name,
                count=count,
            )
        sent += await _finish_if_done(session, process, actor)
    return sent


async def cancel_active(session: AsyncSession, employee_id: int, *kinds: ProcessKind) -> None:
    """Xodim ishdan bo'shaganda yoki o'chirilganda: endi keraksiz jarayonlar to'xtatiladi."""
    rows = await session.scalars(
        select(OnboardingProcess)
        .where(
            OnboardingProcess.employee_id == employee_id,
            OnboardingProcess.kind.in_(kinds),
            OnboardingProcess.status == ProcessStatus.ACTIVE,
        )
        .with_for_update()
    )
    for process in rows:
        process.status = ProcessStatus.CANCELLED


async def _assign_courses(
    session: AsyncSession, process: OnboardingProcess, employee: Employee, actor: User
) -> list[Notification]:
    user = await session.get(User, employee.user_id) if employee.user_id else None
    if user is None or Module.COURSES not in await enabled_modules(session):
        return []
    sent: list[Notification] = []
    for step in process.steps:
        if step.course_id is None or step.done_at is not None:
            continue
        course = await session.get(Course, step.course_id)
        if course is None or course.status != CourseStatus.PUBLISHED:
            continue
        _, items = await courses.enroll_users(session, course, [user], step.due_date, actor.id)
        sent += items
        if await _course_done(session, course.id, user.id):  # oldin o'tgan bo'lsa
            step.done_at, step.done_by_id = utcnow(), user.id
    return sent


async def auto_start(
    session: AsyncSession, actor: User, employee: Employee, kind: ProcessKind
) -> list[Notification]:
    """Xodim qo'shilganda yoki bo'shaganda: «avtomatik» shablon bo'lsa, jarayon boshlanadi."""
    if Module.ONBOARDING not in await enabled_modules(session):
        return []
    template = await session.scalar(
        _template_query()
        .where(
            OnboardingTemplate.kind == kind,
            OnboardingTemplate.auto_start.is_(True),
            OnboardingTemplate.is_active.is_(True),
        )
        .order_by(OnboardingTemplate.id)
        .limit(1)
    )
    active = exists().where(
        OnboardingProcess.employee_id == employee.id,
        OnboardingProcess.kind == kind,
        OnboardingProcess.status == ProcessStatus.ACTIVE,
    )
    if template is None or await session.scalar(select(active)):
        return []
    today = date.today()
    day = employee.hire_date if kind == ProcessKind.ONBOARDING else employee.dismissal_date
    _, sent = await start(session, actor, template, employee, day or today)
    return sent


# ── O'qish ──


def _process_query():
    return (
        select(OnboardingProcess)
        .options(
            joinedload(OnboardingProcess.employee),
            joinedload(OnboardingProcess.created_by),
            selectinload(OnboardingProcess.steps).options(
                joinedload(OnboardingStep.assignee),
                joinedload(OnboardingStep.done_by),
                joinedload(OnboardingStep.course),
            ),
        )
        .execution_options(populate_existing=True)
    )


def _row(process: OnboardingProcess) -> ProcessRow:
    today = date.today()
    active = process.status == ProcessStatus.ACTIVE
    return ProcessRow(
        id=process.id,
        kind=process.kind,
        name=process.name,
        status=process.status,
        employee=EmployeeMini.model_validate(process.employee),
        start_date=process.start_date,
        steps_total=len(process.steps),
        steps_done=sum(s.done_at is not None for s in process.steps),
        overdue=sum(active and s.done_at is None and s.due_date < today for s in process.steps),
        completed_at=process.completed_at,
    )


async def list_processes(
    session: AsyncSession,
    kind: ProcessKind | None,
    status: ProcessStatus | None,
    employee_id: int | None = None,
) -> list[ProcessRow]:
    stmt = _process_query().order_by(OnboardingProcess.start_date.desc(), OnboardingProcess.id)
    if kind:
        stmt = stmt.where(OnboardingProcess.kind == kind)
    if status:
        stmt = stmt.where(OnboardingProcess.status == status)
    if employee_id:
        stmt = stmt.where(OnboardingProcess.employee_id == employee_id)
    return [_row(p) for p in await session.scalars(stmt.limit(300))]


async def _load(session: AsyncSession, user: User, process_id: int) -> OnboardingProcess:
    """Boshqaruvchi hammasini, qolganlar o'zi qatnashayotganini (xodim yoki mas'ul) ko'radi."""
    process = await session.scalar(_process_query().where(OnboardingProcess.id == process_id))
    if process is None:
        raise NotFound()
    involved = process.employee.user_id == user.id or any(
        s.assignee_id == user.id for s in process.steps
    )
    if not involved and not user.can(Perm.ONBOARDING_MANAGE):
        raise NotFound()
    return process


def _can_complete(process: OnboardingProcess, step: OnboardingStep, user: User) -> bool:
    if process.status != ProcessStatus.ACTIVE or step.done_at is not None:
        return False
    return step.assignee_id == user.id or user.can(Perm.ONBOARDING_MANAGE)


async def _assets_left(session: AsyncSession, employee_id: int) -> int:
    return (
        await session.scalar(select(func.count(Asset.id)).where(Asset.holder_id == employee_id))
        or 0
    )


async def detail(session: AsyncSession, user: User, process_id: int) -> ProcessDetail:
    process = await _load(session, user, process_id)
    steps = []
    for step in process.steps:
        item = StepRead.model_validate(step)
        item.can_complete = _can_complete(process, step, user)
        steps.append(item)
    left = 0
    if process.kind == ProcessKind.OFFBOARDING:
        left = await _assets_left(session, process.employee_id)
    return ProcessDetail(
        **_row(process).model_dump(),
        created_by=process.created_by,  # type: ignore[arg-type]
        steps=steps,
        assets_left=left,
    )


def _my_open(user_id: int):
    return (
        select(OnboardingStep)
        .join(OnboardingProcess, OnboardingProcess.id == OnboardingStep.process_id)
        .where(
            OnboardingStep.assignee_id == user_id,
            OnboardingStep.done_at.is_(None),
            OnboardingProcess.status == ProcessStatus.ACTIVE,
        )
    )


async def my_steps(session: AsyncSession, user: User) -> list[MyStep]:
    """Men bajarishim kerak bo'lgan bosqichlar."""
    rows = await session.scalars(
        _my_open(user.id)
        .options(
            joinedload(OnboardingStep.process).joinedload(OnboardingProcess.employee),
            joinedload(OnboardingStep.assignee),
            joinedload(OnboardingStep.done_by),
            joinedload(OnboardingStep.course),
        )
        .order_by(OnboardingStep.due_date, OnboardingStep.process_id, OnboardingStep.position)
    )
    return [
        MyStep(
            **StepRead.model_validate(s).model_dump(exclude={"can_complete"}),
            can_complete=True,
            process_id=s.process_id,
            kind=s.process.kind,
            employee=s.process.employee,  # type: ignore[arg-type]
        )
        for s in rows
    ]


async def my_count(session: AsyncSession, user: User) -> int:
    return await session.scalar(select(func.count()).select_from(_my_open(user.id).subquery())) or 0


# ── Bajarish ──


async def _course_done(session: AsyncSession, course_id: int, user_id: int | None) -> bool:
    return bool(
        await session.scalar(
            select(
                exists().where(
                    CourseEnrollment.course_id == course_id,
                    CourseEnrollment.user_id == user_id,
                    CourseEnrollment.completed_at.is_not(None),
                )
            )
        )
    )


async def _step(
    session: AsyncSession, user: User, step_id: int
) -> tuple[OnboardingProcess, OnboardingStep]:
    process_id = await session.scalar(
        select(OnboardingStep.process_id).where(OnboardingStep.id == step_id)
    )
    if process_id is None:
        raise NotFound()
    # Oxirgi ikki bosqich bir vaqtda belgilansa ham jarayon to'g'ri yakunlansin
    await session.execute(
        select(OnboardingProcess.id).where(OnboardingProcess.id == process_id).with_for_update()
    )
    process = await _load(session, user, process_id)
    return process, next(s for s in process.steps if s.id == step_id)


async def complete_step(
    session: AsyncSession, user: User, step_id: int, note: str | None
) -> tuple[int, list[Notification]]:
    process, step = await _step(session, user, step_id)
    if step.done_at is not None:
        return process.id, []
    if process.status != ProcessStatus.ACTIVE:
        raise BadRequest("onboarding.not_active")
    if not _can_complete(process, step, user):
        raise Forbidden()
    modules = await enabled_modules(session)
    if step.action == StepAction.RETURN_ASSETS and Module.ASSETS in modules:
        if left := await _assets_left(session, process.employee_id):
            raise BadRequest("onboarding.assets_left", count=left)
    elif step.action == StepAction.CLOSE_ACCOUNT:
        if not (user.can(Perm.USERS_MANAGE) or user.can(Perm.EMPLOYEES_WRITE)):
            raise Forbidden("onboarding.close_account_forbidden")
        employee = await get_employee(session, process.employee_id)
        await close_account(session, user, employee)
    elif (
        step.action == StepAction.COURSE
        and step.course_id
        and Module.COURSES in modules
        and process.employee.user_id
        and not await _course_done(session, step.course_id, process.employee.user_id)
        and not user.can(Perm.ONBOARDING_MANAGE)  # boshqaruvchi istisno qila oladi
    ):
        raise BadRequest("onboarding.course_not_finished")
    step.done_at = utcnow()
    step.done_by_id = user.id
    step.note = note
    return process.id, await _finish_if_done(session, process, user)


async def _finish_if_done(
    session: AsyncSession, process: OnboardingProcess, user: User
) -> list[Notification]:
    await session.flush()
    if any(s.done_at is None for s in process.steps):
        return []
    process.status = ProcessStatus.COMPLETED
    process.completed_at = utcnow()
    if process.created_by_id is None or process.created_by_id == user.id:
        return []
    creator = await session.get(User, process.created_by_id)
    employee = await session.get(Employee, process.employee_id)
    assert creator and employee
    return await notifications.notify(
        session,
        [creator],
        f"{process.kind.value}_finished",
        link=f"/onboarding?open={process.id}",
        name=employee.full_name,
    )


async def reopen_step(session: AsyncSession, user: User, step_id: int) -> int:
    """Xato belgilangan bosqichni qaytarish. Yopilgan hisob o'z-o'zidan ochilmaydi."""
    process, step = await _step(session, user, step_id)
    if process.status == ProcessStatus.CANCELLED:
        raise BadRequest("onboarding.not_active")
    if step.done_by_id != user.id and not user.can(Perm.ONBOARDING_MANAGE):
        raise Forbidden()
    step.done_at = step.done_by_id = None
    process.status = ProcessStatus.ACTIVE
    process.completed_at = None
    return process.id


async def update_step(
    session: AsyncSession, actor: User, step_id: int, data: StepUpdate
) -> tuple[int, list[Notification]]:
    process, step = await _step(session, actor, step_id)
    if process.status != ProcessStatus.ACTIVE or step.done_at is not None:
        raise BadRequest("onboarding.not_active")
    if data.due_date:
        step.due_date = data.due_date
    sent: list[Notification] = []
    if data.assignee_id and data.assignee_id != step.assignee_id:
        assignee = await session.get(User, data.assignee_id)
        if assignee is None or not assignee.is_active:
            raise BadRequest("common.invalid_reference", field="assignee_id")
        step.assignee_id = assignee.id
        step.assignee_kind = AssigneeKind.USER  # qo'lda tanlandi — endi o'zi almashmaydi
        if assignee.id != actor.id:
            sent = await notifications.notify(
                session,
                [assignee],
                f"{process.kind.value}_started",
                link=f"/onboarding?open={process.id}",
                name=process.employee.full_name,
                count=1,
            )
    return process.id, sent


async def cancel(session: AsyncSession, actor: User, process_id: int) -> None:
    await session.execute(
        select(OnboardingProcess.id).where(OnboardingProcess.id == process_id).with_for_update()
    )
    process = await _load(session, actor, process_id)
    if process.status != ProcessStatus.ACTIVE:
        raise BadRequest("onboarding.not_active")
    process.status = ProcessStatus.CANCELLED


async def course_completed(
    session: AsyncSession, course_id: int, user_id: int
) -> list[Notification]:
    """Kurs tugatilganda shu xodimning tegishli bosqichlari o'zi belgilanadi."""
    rows = await session.execute(
        select(OnboardingStep.id, OnboardingStep.process_id)
        .join(OnboardingProcess, OnboardingProcess.id == OnboardingStep.process_id)
        .join(Employee, Employee.id == OnboardingProcess.employee_id)
        .where(
            Employee.user_id == user_id,
            OnboardingStep.course_id == course_id,
            OnboardingStep.done_at.is_(None),
            OnboardingProcess.status == ProcessStatus.ACTIVE,
        )
    )
    user = await session.get(User, user_id)
    sent: list[Notification] = []
    for step_id, process_id in rows.all():
        await session.execute(
            select(OnboardingProcess.id).where(OnboardingProcess.id == process_id).with_for_update()
        )
        process = await session.scalar(_process_query().where(OnboardingProcess.id == process_id))
        assert process and user
        step = next(s for s in process.steps if s.id == step_id)
        step.done_at, step.done_by_id = utcnow(), user_id
        sent += await _finish_if_done(session, process, user)
    return sent
