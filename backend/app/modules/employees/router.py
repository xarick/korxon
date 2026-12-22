"""Xodimlar API."""

from datetime import date
from typing import Literal

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    Query,
    Request,
    Response,
    UploadFile,
)

from app.core import images
from app.core.deps import CurrentUser, SessionDep, require
from app.core.exceptions import Forbidden
from app.core.i18n import request_lang
from app.core.permissions import Perm
from app.core.schemas import Page, PageParams, make_page, paginate
from app.modules.employees import import_export, service
from app.modules.employees.enums import EmploymentStatus, EmploymentType
from app.modules.employees.models import Employee
from app.modules.employees.schemas import EmployeeCreate, EmployeeRead, EmployeeUpdate, ImportReport
from app.modules.employees.service import EmployeeFilters, SortField, Viewer
from app.modules.notifications import service as notifications
from app.modules.onboarding import service as onboarding
from app.modules.onboarding.models import ProcessKind
from app.modules.users.models import User

router = APIRouter(prefix="/employees", tags=["employees"])


def filters(
    q: str | None = Query(None, max_length=100),
    department_id: int | None = None,
    include_subdepartments: bool = True,
    branch_id: int | None = None,
    position_id: int | None = None,
    status: EmploymentStatus | None = None,
    employment_type: EmploymentType | None = None,
    include_dismissed: bool = False,
    sort: SortField = "last_name",
    order: Literal["asc", "desc"] = "asc",
) -> EmployeeFilters:
    return EmployeeFilters(
        q=q,
        department_id=department_id,
        include_subdepartments=include_subdepartments,
        branch_id=branch_id,
        position_id=position_id,
        status=status,
        employment_type=employment_type,
        include_dismissed=include_dismissed,
        sort=sort,
        order=order,
    )


def _xlsx(content: bytes, name: str) -> Response:
    return Response(
        content,
        media_type=import_export.XLSX_MIME,
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


@router.get("", response_model=Page[EmployeeRead])
async def list_employees(
    user: CurrentUser,
    session: SessionDep,
    params: PageParams = Depends(),
    f: EmployeeFilters = Depends(filters),
):
    """Xodimlar ro'yxati. Har bir xodim ruxsatga qarab to'liq yoki qisqa ko'rinishda qaytadi."""
    viewer = await Viewer.of(session, user)
    items, total = await paginate(session, await service.list_query(session, f), params)
    return make_page([service.serialize(e, viewer) for e in items], total, params)


@router.post("", response_model=EmployeeRead, status_code=201)
async def create_employee(
    data: EmployeeCreate,
    session: SessionDep,
    background: BackgroundTasks,
    user: User = require(Perm.EMPLOYEES_WRITE),
):
    """Yangi xodim qo'shish. Avtomatik onboarding shabloni bo'lsa, jarayon ham boshlanadi."""
    employee = await service.create_employee(session, user, data)
    sent = []
    if employee.employment_status in (EmploymentStatus.ACTIVE, EmploymentStatus.PROBATION):
        sent = await onboarding.auto_start(session, user, employee, ProcessKind.ONBOARDING)
    await session.commit()
    notifications.schedule_delivery(background, sent)
    return service.serialize(
        await service.get_employee(session, employee.id), await Viewer.of(session, user)
    )


@router.get("/import/template")
async def import_template(
    request: Request, session: SessionDep, _: User = require(Perm.EMPLOYEES_IMPORT)
):
    """Import uchun Excel shablon."""
    lang = request_lang(request)
    content = await import_export.build_template(session, lang)
    return _xlsx(content, "korxon-xodimlar-shablon.xlsx")


@router.post("/import", response_model=ImportReport)
async def import_employees(
    request: Request,
    session: SessionDep,
    background: BackgroundTasks,
    file: UploadFile = File(...),
    dry_run: bool = Form(False),
    user: User = require(Perm.EMPLOYEES_IMPORT),
):
    """Excel fayldan import. `dry_run=true` — faqat tekshiradi, saqlamaydi."""
    content = await file.read()
    report = await import_export.import_employees(
        session, user, content, request_lang(request), dry_run
    )
    if not dry_run:
        created = await notifications.notify(
            session,
            [user],
            "import_done",
            link="/employees",
            created=report.created,
            updated=report.updated,
            failed=report.failed,
        )
        await session.commit()
        notifications.schedule_delivery(background, created)
    return report


@router.get("/export")
async def export_employees(
    request: Request,
    session: SessionDep,
    f: EmployeeFilters = Depends(filters),
    _: User = require(Perm.EMPLOYEES_IMPORT),
):
    """Filtrlangan xodimlarni Excel'ga eksport qilish."""
    stmt = await service.list_query(session, f)
    content = await import_export.export_employees(session, stmt, request_lang(request))
    return _xlsx(content, f"korxon-xodimlar-{date.today().isoformat()}.xlsx")


@router.get("/{employee_id}", response_model=EmployeeRead)
async def get_employee(employee_id: int, user: CurrentUser, session: SessionDep):
    """Xodim kartochkasi."""
    return service.serialize(
        await service.get_employee(session, employee_id), await Viewer.of(session, user)
    )


@router.patch("/{employee_id}", response_model=EmployeeRead)
async def update_employee(
    employee_id: int,
    data: EmployeeUpdate,
    session: SessionDep,
    background: BackgroundTasks,
    user: User = require(Perm.EMPLOYEES_WRITE),
):
    """Xodim ma'lumotlarini tahrirlash (faqat yuborilgan maydonlar o'zgaradi). Bo'shatilsa —
    hisobi yopiladi va avtomatik offboarding shabloni bo'lsa, jarayon boshlanadi."""
    before = (await service.get_employee(session, employee_id)).employment_status
    employee = await service.update_employee(session, user, employee_id, data)
    sent = []
    if EmploymentStatus.DISMISSED == employee.employment_status != before:
        await session.flush()
        await onboarding.cancel_active(session, employee.id, ProcessKind.ONBOARDING)
        sent = await onboarding.auto_start(session, user, employee, ProcessKind.OFFBOARDING)
    await session.commit()
    notifications.schedule_delivery(background, sent)
    return service.serialize(
        await service.get_employee(session, employee_id), await Viewer.of(session, user)
    )


@router.delete("/{employee_id}", status_code=204)
async def delete_employee(
    employee_id: int, session: SessionDep, actor: User = require(Perm.EMPLOYEES_DELETE)
):
    """Xodimni o'chirish (arxivga). Bog'langan hisob faolsizlantiriladi."""
    await service.delete_employee(session, actor, employee_id)
    await onboarding.cancel_active(session, employee_id, *ProcessKind)
    await session.commit()
    return Response(status_code=204)


async def _photo_owner(session: SessionDep, user: User, employee_id: int) -> Employee:
    """Rasmni HR yoki xodimning o'zi almashtiradi."""
    employee = await service.get_employee(session, employee_id)
    if not user.can(Perm.EMPLOYEES_WRITE) and employee.id != user.employee_id:
        raise Forbidden()
    return employee


@router.put("/{employee_id}/photo", response_model=EmployeeRead)
async def upload_photo(
    employee_id: int,
    user: CurrentUser,
    session: SessionDep,
    background: BackgroundTasks,
    file: UploadFile = File(...),
):
    """Xodim rasmini yuklash (JPG, PNG, WebP)."""
    employee = await _photo_owner(session, user, employee_id)
    old, new = employee.photo_url, await images.save(file)
    employee.photo_url = new
    try:
        await session.commit()
    except BaseException:
        images.remove(new)
        raise
    background.add_task(images.remove, old)
    return service.serialize(
        await service.get_employee(session, employee_id), await Viewer.of(session, user)
    )


@router.delete("/{employee_id}/photo", response_model=EmployeeRead)
async def delete_photo(
    employee_id: int, user: CurrentUser, session: SessionDep, background: BackgroundTasks
):
    """Rasmni o'chirish."""
    employee = await _photo_owner(session, user, employee_id)
    background.add_task(images.remove, employee.photo_url)
    employee.photo_url = None
    await session.commit()
    return service.serialize(
        await service.get_employee(session, employee_id), await Viewer.of(session, user)
    )
