"""Kurslar API."""

from fastapi import APIRouter, BackgroundTasks, Request, Response

from app.core import files
from app.core.deps import CurrentUser, SessionDep, require
from app.core.i18n import request_lang
from app.core.permissions import Perm
from app.modules.attachments.service import remove_files
from app.modules.courses import service
from app.modules.courses.models import CourseStatus
from app.modules.courses.schemas import (
    CertificateCheck,
    CourseDetail,
    CourseIn,
    CourseRead,
    EnrollIn,
    EnrollmentRow,
    EnrollResult,
)
from app.modules.notifications import service as notifications
from app.modules.users.models import User

router = APIRouter(prefix="/courses", tags=["courses"])

MANAGE = require(Perm.COURSES_MANAGE)


@router.get("", response_model=list[CourseRead])
async def list_courses(user: CurrentUser, session: SessionDep, manage: bool = False):
    """Menga tayinlangan va ochiq kurslar; `manage=true` — barchasi (boshqaruvchi)."""
    return await service.list_courses(session, user, manage)


@router.post("", response_model=CourseDetail, status_code=201)
async def create_course(data: CourseIn, session: SessionDep, actor: User = MANAGE):
    course, _ = await service.save(session, actor, data)
    await session.commit()
    return await service.detail(session, actor, course.id)


@router.get("/certificates/{code}", response_model=CertificateCheck)
async def check_certificate(code: str, session: SessionDep):
    """Sertifikat haqiqiyligini tekshirish (QR kod shu yerga olib keladi, kirish shart emas)."""
    return await service.check_certificate(session, code.lower())


@router.get("/certificates/{code}/pdf")
async def download_certificate(code: str, request: Request, user: CurrentUser, session: SessionDep):
    content = await service.certificate(session, user, code.lower(), request_lang(request))
    return files.download(content, f"sertifikat-{code.lower()}.pdf", "application/pdf")


@router.get("/{course_id}", response_model=CourseDetail)
async def get_course(course_id: int, user: CurrentUser, session: SessionDep):
    return await service.detail(session, user, course_id)


@router.put("/{course_id}", response_model=CourseDetail)
async def update_course(
    course_id: int,
    data: CourseIn,
    session: SessionDep,
    background: BackgroundTasks,
    actor: User = MANAGE,
):
    """Kurs va darslari to'liq yuboriladi; `id` si bor darslarning progressi saqlanadi."""
    _, paths = await service.save(session, actor, data, course_id)
    sent = await service.recheck(session, course_id)
    await session.commit()
    notifications.schedule_delivery(background, sent)
    background.add_task(remove_files, paths)
    return await service.detail(session, actor, course_id)


@router.delete("/{course_id}", status_code=204)
async def delete_course(
    course_id: int, session: SessionDep, background: BackgroundTasks, _: User = MANAGE
):
    paths = await service.delete(session, course_id)
    await session.commit()
    background.add_task(remove_files, paths)
    return Response(status_code=204)


@router.post("/{course_id}/status/{status}", response_model=CourseDetail)
async def set_status(
    course_id: int,
    status: CourseStatus,
    session: SessionDep,
    background: BackgroundTasks,
    actor: User = MANAGE,
):
    """Chop etish, arxivlash yoki qoralamaga qaytarish."""
    await service.set_status(session, course_id, status)
    await session.flush()
    sent = await service.recheck(session, course_id)
    await session.commit()
    notifications.schedule_delivery(background, sent)
    return await service.detail(session, actor, course_id)


@router.post("/{course_id}/enroll", response_model=CourseDetail)
async def self_enroll(course_id: int, user: CurrentUser, session: SessionDep):
    """Ochiq kursga o'zi yozilish."""
    await service.self_enroll(session, user, course_id)
    await session.commit()
    return await service.detail(session, user, course_id)


@router.post("/{course_id}/lessons/{lesson_id}/complete", response_model=CourseDetail)
async def complete_lesson(
    course_id: int,
    lesson_id: int,
    user: CurrentUser,
    session: SessionDep,
    background: BackgroundTasks,
):
    """Darsni o'tdim. Oxirgi darsdan keyin test tayinlanadi yoki kurs yakunlanadi."""
    sent = await service.complete_lesson(session, user, course_id, lesson_id)
    await session.commit()
    notifications.schedule_delivery(background, sent)
    return await service.detail(session, user, course_id)


@router.get("/{course_id}/enrollments", response_model=list[EnrollmentRow])
async def list_enrollments(course_id: int, session: SessionDep, _: User = MANAGE):
    """Kim o'qiyapti va natijasi."""
    return await service.enrollments(session, course_id)


@router.post("/{course_id}/enrollments", response_model=EnrollResult)
async def assign_course(
    course_id: int,
    data: EnrollIn,
    session: SessionDep,
    background: BackgroundTasks,
    actor: User = MANAGE,
):
    """Xodimlar yoki bo'limlarga tayinlash."""
    result, sent = await service.assign(session, actor, course_id, data)
    await session.commit()
    notifications.schedule_delivery(background, sent)
    return result


@router.delete("/{course_id}/enrollments/{enrollment_id}", status_code=204)
async def unenroll(course_id: int, enrollment_id: int, session: SessionDep, _: User = MANAGE):
    await service.unenroll(session, course_id, enrollment_id)
    await session.commit()
    return Response(status_code=204)
