"""Kurslar: darslarni o'tish, yakuniy test, sertifikat va tayinlash.

Kurs yakunlanadi: barcha darslar o'tilgan va (test bo'lsa) testdan o'tilgan. Test natijasi
testlar modulidan `on_attempt_graded` orqali keladi.
"""

import asyncio
import io
import secrets
from datetime import date

import segno
from sqlalchemy import and_, exists, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.core.config import settings
from app.core.database import utcnow
from app.core.docgen import Pdf
from app.core.exceptions import BadRequest, Forbidden, NotFound
from app.core.i18n import t
from app.core.permissions import Perm
from app.modules.assessments.models import (
    Assessment,
    AssessmentStatus,
    Assignment,
    Attempt,
    AttemptStatus,
)
from app.modules.attachments import service as attachments
from app.modules.attachments.models import OwnerType
from app.modules.courses.models import (
    Course,
    CourseEnrollment,
    CourseLesson,
    CourseStatus,
    LessonProgress,
)
from app.modules.courses.schemas import (
    CertificateCheck,
    CourseDetail,
    CourseIn,
    CourseRead,
    EnrollIn,
    EnrollmentRow,
    EnrollResult,
    LessonRead,
)
from app.modules.employees.models import Employee
from app.modules.notifications import service as notifications
from app.modules.notifications.models import Notification
from app.modules.organization.models import Organization
from app.modules.organization.tree import department_subtree
from app.modules.users.models import User

# ── O'qish ──


async def _load(session: AsyncSession, course_id: int) -> Course:
    course = await session.scalar(
        select(Course)
        .options(selectinload(Course.lessons), joinedload(Course.assessment))
        .where(Course.id == course_id)
        .execution_options(populate_existing=True)
    )
    if course is None:
        raise NotFound()
    return course


async def _enrollment(
    session: AsyncSession, course_id: int, user_id: int, lock: bool = False
) -> CourseEnrollment | None:
    stmt = select(CourseEnrollment).where(
        CourseEnrollment.course_id == course_id, CourseEnrollment.user_id == user_id
    )
    if lock:
        stmt = stmt.with_for_update()
    return await session.scalar(stmt)


async def _done_lessons(session: AsyncSession, enrollment_id: int) -> set[int]:
    return set(
        await session.scalars(
            select(LessonProgress.lesson_id).where(LessonProgress.enrollment_id == enrollment_id)
        )
    )


async def _progress_counts(session: AsyncSession, enrollment_ids: list[int]) -> dict[int, int]:
    if not enrollment_ids:
        return {}
    rows = await session.execute(
        select(LessonProgress.enrollment_id, func.count())
        .where(LessonProgress.enrollment_id.in_(enrollment_ids))
        .group_by(LessonProgress.enrollment_id)
    )
    return {enrollment_id: n for enrollment_id, n in rows.all()}


def _fill(data: CourseRead, course: Course, mine: CourseEnrollment | None, done: int) -> None:
    data.lessons_count = len(course.lessons)
    data.duration_minutes = sum(lesson.duration_minutes or 0 for lesson in course.lessons)
    if mine:
        data.enrolled = True
        data.lessons_done = done
        data.due_date = mine.due_date
        data.completed_at = mine.completed_at
        data.certificate_code = mine.certificate_code


def _read(course: Course, cls: type[CourseRead] = CourseRead) -> CourseRead:
    data = CourseRead(
        **{
            f: getattr(course, f)
            for f in (
                *("id", "title", "description", "status"),
                *("is_open", "is_sequential", "has_certificate", "assessment"),
            )
        }
    )
    return data if cls is CourseRead else cls(**data.model_dump())


async def list_courses(session: AsyncSession, user: User, manage: bool) -> list[CourseRead]:
    """Menga tayinlangan va ochiq kurslar; `manage` — barchasi statistikasi bilan."""
    if manage and not user.can(Perm.COURSES_MANAGE):
        raise Forbidden()
    stmt = (
        select(Course, CourseEnrollment)
        .options(selectinload(Course.lessons), joinedload(Course.assessment))
        .outerjoin(
            CourseEnrollment,
            and_(CourseEnrollment.course_id == Course.id, CourseEnrollment.user_id == user.id),
        )
        .order_by(CourseEnrollment.completed_at.is_not(None), Course.created_at.desc())
    )
    if not manage:
        # Arxivlangan kurs uni boshlaganlarda ko'rinadi (sertifikati bor)
        stmt = stmt.where(
            or_(
                and_(Course.status == CourseStatus.PUBLISHED, Course.is_open.is_(True)),
                and_(Course.status != CourseStatus.DRAFT, CourseEnrollment.id.is_not(None)),
            )
        )
    rows = (await session.execute(stmt)).all()
    done = await _progress_counts(session, [e.id for _, e in rows if e])
    stats: dict[int, tuple[int, int]] = {}
    if manage:
        stats = {
            course_id: (total, completed)
            for course_id, total, completed in await session.execute(
                select(
                    CourseEnrollment.course_id,
                    func.count(),
                    func.count(CourseEnrollment.completed_at),
                ).group_by(CourseEnrollment.course_id)
            )
        }
    result = []
    for course, mine in rows:
        data = _read(course)
        _fill(data, course, mine, done.get(mine.id, 0) if mine else 0)
        if manage:
            data.enrolled_count, data.completed_count = stats.get(course.id, (0, 0))
        result.append(data)
    return result


async def detail(session: AsyncSession, user: User, course_id: int) -> CourseDetail:
    course = await _load(session, course_id)
    mine = await _enrollment(session, course_id, user.id)
    manage = user.can(Perm.COURSES_MANAGE)
    visible = course.status != CourseStatus.DRAFT and (
        mine is not None or (course.is_open and course.status == CourseStatus.PUBLISHED)
    )
    if not manage and not visible:
        raise NotFound()
    done = await _done_lessons(session, mine.id) if mine else set()
    data = _read(course, CourseDetail)
    assert isinstance(data, CourseDetail)
    _fill(data, course, mine, len(done))
    blocked = False
    for lesson in course.lessons:
        item = LessonRead.model_validate(lesson)
        item.done = lesson.id in done
        if not manage:
            # Yozilmagan odam faqat mavzularni ko'radi
            item.locked = mine is None or (course.is_sequential and blocked and not item.done)
            if item.locked:
                item.body = item.video_url = None
        blocked = blocked or not item.done
        data.lessons.append(item)
    data.test_pending = bool(
        mine
        and not mine.completed_at
        and course.assessment_id
        and course.lessons
        and all(lesson.id in done for lesson in course.lessons)
    )
    return data


async def lesson_access(session: AsyncSession, user: User, lesson_id: int) -> None:
    """Dars fayllarini ko'rish: darsning o'zi ochiq bo'lishi kerak."""
    course_id = await session.scalar(
        select(CourseLesson.course_id).where(CourseLesson.id == lesson_id)
    )
    if course_id is None:
        raise NotFound()
    course = await detail(session, user, course_id)
    if any(lesson.id == lesson_id and lesson.locked for lesson in course.lessons):
        raise NotFound()


async def unfinished(session: AsyncSession, user: User) -> list[CourseEnrollment]:
    rows = await session.scalars(
        select(CourseEnrollment)
        .options(joinedload(CourseEnrollment.course))
        .join(Course, Course.id == CourseEnrollment.course_id)
        .where(
            CourseEnrollment.user_id == user.id,
            CourseEnrollment.completed_at.is_(None),
            Course.status == CourseStatus.PUBLISHED,
        )
        .order_by(CourseEnrollment.due_date.nulls_last(), CourseEnrollment.id)
    )
    return list(rows)


# ── Boshqarish ──


async def save(
    session: AsyncSession, actor: User, data: CourseIn, course_id: int | None = None
) -> tuple[Course, list]:
    """Kurs va darslari. O'chirilgan darslarning fayl yo'llari ham qaytadi."""
    if data.assessment_id and await session.get(Assessment, data.assessment_id) is None:
        raise BadRequest("common.invalid_reference", field="assessment_id")
    if course_id:
        course = await _load(session, course_id)
        if course.status == CourseStatus.PUBLISHED and data.assessment_id != course.assessment_id:
            await _ensure_test_published(session, data.assessment_id)
    else:
        course = Course(created_by_id=actor.id, lessons=[])
        session.add(course)
    for field, value in data.model_dump(exclude={"lessons"}).items():
        setattr(course, field, value)

    current = {lesson.id: lesson for lesson in course.lessons}
    kept = [item.id for item in data.lessons if item.id]
    if len(set(kept)) != len(kept) or set(kept) - set(current):
        raise BadRequest("common.invalid_reference", field="lessons")
    if course.status == CourseStatus.PUBLISHED and not data.lessons:
        raise BadRequest("course.no_lessons")
    paths = []
    for lesson_id in set(current) - set(kept):
        paths += await attachments.delete_for_owner(session, OwnerType.LESSON, lesson_id)
    lessons = []
    for position, item in enumerate(data.lessons):
        lesson = current[item.id] if item.id else CourseLesson()
        lesson.position = position
        for field, value in item.model_dump(exclude={"id"}).items():
            setattr(lesson, field, value)
        lessons.append(lesson)
    course.lessons = lessons
    await session.flush()
    return course, paths


async def _ensure_test_published(session: AsyncSession, assessment_id: int | None) -> None:
    test = await session.get(Assessment, assessment_id) if assessment_id else None
    if test and test.status != AssessmentStatus.PUBLISHED:
        raise BadRequest("course.test_not_published")


async def set_status(session: AsyncSession, course_id: int, status: CourseStatus) -> None:
    course = await _load(session, course_id)
    if status == CourseStatus.PUBLISHED:
        if not course.lessons:
            raise BadRequest("course.no_lessons")
        await _ensure_test_published(session, course.assessment_id)
    elif status == CourseStatus.DRAFT and await session.scalar(
        select(CourseEnrollment.id).where(CourseEnrollment.course_id == course_id).limit(1)
    ):
        raise BadRequest("course.has_students")
    course.status = status


async def delete(session: AsyncSession, course_id: int) -> list:
    """O'quvchisi bor kurs o'chirilmaydi (sertifikatlar yo'qolmasin) — arxivlanadi."""
    course = await _load(session, course_id)
    if await session.scalar(
        select(CourseEnrollment.id).where(CourseEnrollment.course_id == course_id).limit(1)
    ):
        raise BadRequest("course.has_students")
    paths = []
    for lesson in course.lessons:
        paths += await attachments.delete_for_owner(session, OwnerType.LESSON, lesson.id)
    await session.delete(course)
    return paths


async def enroll_users(
    session: AsyncSession, course: Course, users: list[User], due: date | None, actor_id: int | None
) -> tuple[int, list[Notification]]:
    """Kursga yozadi (allaqachon yozilganlarini o'tkazib yuboradi) va xabar beradi."""
    if course.status != CourseStatus.PUBLISHED:
        raise BadRequest("course.not_published")
    if not users:
        return 0, []
    added = set(
        await session.scalars(
            insert(CourseEnrollment)
            .values([{"course_id": course.id, "user_id": u.id, "due_date": due} for u in users])
            .on_conflict_do_nothing()
            .returning(CourseEnrollment.user_id)
        )
    )
    sent = await notifications.notify(
        session,
        [u for u in users if u.id in added and u.id != actor_id],
        "course_assigned",
        link=f"/courses/{course.id}",
        title=course.title,
        due=f"{due:%d.%m.%Y}" if due else "—",
    )
    return len(added), sent


async def assign(
    session: AsyncSession, actor: User, course_id: int, data: EnrollIn
) -> tuple[EnrollResult, list[Notification]]:
    course = await _load(session, course_id)
    user_ids = set(data.user_ids)
    departments: set[int] = set()
    for department_id in data.department_ids:
        departments.update(await department_subtree(session, department_id))
    if departments:
        user_ids.update(
            await session.scalars(
                select(Employee.user_id).where(
                    Employee.department_id.in_(departments),
                    Employee.user_id.is_not(None),
                    Employee.deleted_at.is_(None),
                )
            )
        )
    users = list(
        await session.scalars(select(User).where(User.id.in_(user_ids), User.is_active.is_(True)))
    )
    created, sent = await enroll_users(session, course, users, data.due_date, actor.id)
    return EnrollResult(created=created, skipped=len(users) - created), sent


async def self_enroll(session: AsyncSession, user: User, course_id: int) -> None:
    course = await _load(session, course_id)
    if course.status != CourseStatus.PUBLISHED or not course.is_open:
        raise NotFound()
    await enroll_users(session, course, [user], None, user.id)


async def unenroll(session: AsyncSession, course_id: int, enrollment_id: int) -> None:
    enrollment = await session.get(CourseEnrollment, enrollment_id)
    if enrollment is None or enrollment.course_id != course_id:
        raise NotFound()
    if enrollment.completed_at:
        raise BadRequest("course.already_completed")
    await session.delete(enrollment)


async def enrollments(session: AsyncSession, course_id: int) -> list[EnrollmentRow]:
    course = await _load(session, course_id)
    rows = list(
        await session.scalars(
            select(CourseEnrollment)
            .join(User, User.id == CourseEnrollment.user_id)
            .options(joinedload(CourseEnrollment.user))
            .where(CourseEnrollment.course_id == course_id)
            .order_by(User.full_name)
        )
    )
    done = await _progress_counts(session, [r.id for r in rows])
    best: dict[int, float] = {}
    if course.assessment_id:
        results = await session.execute(
            select(Attempt.user_id, func.max(Attempt.percent))
            .where(
                Attempt.assessment_id == course.assessment_id,
                Attempt.user_id.in_([r.user_id for r in rows]),
                Attempt.status == AttemptStatus.GRADED,
            )
            .group_by(Attempt.user_id)
        )
        best = {user_id: percent for user_id, percent in results.all() if user_id}
    return [
        EnrollmentRow(
            id=r.id,
            user=r.user,  # type: ignore[arg-type]
            due_date=r.due_date,
            created_at=r.created_at,
            lessons_done=done.get(r.id, 0),
            completed_at=r.completed_at,
            test_percent=best.get(r.user_id),
        )
        for r in rows
    ]


# ── O'tish ──


async def complete_lesson(
    session: AsyncSession, user: User, course_id: int, lesson_id: int
) -> list[Notification]:
    course = await _load(session, course_id)
    enrollment = await _enrollment(session, course_id, user.id, lock=True)
    ids = [lesson.id for lesson in course.lessons]
    if enrollment is None or course.status != CourseStatus.PUBLISHED or lesson_id not in ids:
        raise NotFound()
    done = await _done_lessons(session, enrollment.id)
    if course.is_sequential and set(ids[: ids.index(lesson_id)]) - done:
        raise BadRequest("course.lesson_locked")
    if lesson_id not in done:
        session.add(LessonProgress(enrollment_id=enrollment.id, lesson_id=lesson_id))
        await session.flush()
    return await _advance(session, course, enrollment, user)


async def _advance(
    session: AsyncSession, course: Course, enrollment: CourseEnrollment, user: User
) -> list[Notification]:
    """Shartlar bajarilgan bo'lsa kursni yakunlaydi; test qolgan bo'lsa uni tayinlaydi."""
    if enrollment.completed_at or not course.lessons:
        return []
    done = await _done_lessons(session, enrollment.id)
    if any(lesson.id not in done for lesson in course.lessons):
        return []
    if course.assessment_id and not await _test_passed(session, course.assessment_id, user.id):
        added = await session.scalar(
            insert(Assignment)
            .values(
                assessment_id=course.assessment_id,
                user_id=user.id,
                due_date=enrollment.due_date,
                assigned_by=course.created_by_id,
            )
            .on_conflict_do_nothing()
            .returning(Assignment.id)
        )
        if not added:
            return []
        return await notifications.notify(
            session, [user], "course_test", link="/tests", title=course.title
        )
    enrollment.completed_at = utcnow()
    if course.has_certificate:
        enrollment.certificate_code = secrets.token_hex(8)
    await session.flush()
    from app.modules.onboarding import service as onboarding  # aylanma import bo'lmasligi uchun

    sent = await onboarding.course_completed(session, course.id, user.id)
    return sent + await notifications.notify(
        session, [user], "course_completed", link=f"/courses/{course.id}", title=course.title
    )


async def recheck(session: AsyncSession, course_id: int) -> list[Notification]:
    """Kurs o'zgargach: qolgan darsi yoki testi olib tashlangan o'quvchilar kursni tugatadi,
    yangi test qo'yilgan bo'lsa — darslarni bitirganlarga tayinlanadi."""
    course = await _load(session, course_id)
    if course.status != CourseStatus.PUBLISHED or not course.lessons:
        return []
    done = (
        select(func.count())
        .where(LessonProgress.enrollment_id == CourseEnrollment.id)
        .correlate(CourseEnrollment)
        .scalar_subquery()
    )
    rows = await session.scalars(
        select(CourseEnrollment)
        .where(
            CourseEnrollment.course_id == course_id,
            CourseEnrollment.completed_at.is_(None),
            done >= len(course.lessons),
        )
        .order_by(CourseEnrollment.id)
        .with_for_update()
    )
    sent: list[Notification] = []
    for enrollment in rows.all():
        user = await session.get(User, enrollment.user_id)
        assert user
        sent += await _advance(session, course, enrollment, user)
    return sent


async def _test_passed(session: AsyncSession, assessment_id: int, user_id: int) -> bool:
    return bool(
        await session.scalar(
            select(
                exists().where(
                    Attempt.assessment_id == assessment_id,
                    Attempt.user_id == user_id,
                    Attempt.status == AttemptStatus.GRADED,
                    Attempt.passed.is_(True),
                )
            )
        )
    )


async def on_attempt_graded(session: AsyncSession, attempt: Attempt) -> list[Notification]:
    """Test baholanganda chaqiriladi: shu test bilan tugaydigan kurslar yakunlanadi."""
    if attempt.user_id is None or attempt.status != AttemptStatus.GRADED or not attempt.passed:
        return []
    await session.flush()
    user = await session.get(User, attempt.user_id)
    course_ids = await session.scalars(
        select(Course.id)
        .join(CourseEnrollment, CourseEnrollment.course_id == Course.id)
        .where(
            Course.assessment_id == attempt.assessment_id,
            CourseEnrollment.user_id == attempt.user_id,
            CourseEnrollment.completed_at.is_(None),
        )
    )
    sent: list[Notification] = []
    for course_id in course_ids.all():
        enrollment = await _enrollment(session, course_id, attempt.user_id, lock=True)
        if user and enrollment:
            sent += await _advance(session, await _load(session, course_id), enrollment, user)
    return sent


# ── Sertifikat ──


async def _by_code(session: AsyncSession, code: str) -> CourseEnrollment:
    enrollment = await session.scalar(
        select(CourseEnrollment)
        .options(joinedload(CourseEnrollment.course), joinedload(CourseEnrollment.user))
        .where(CourseEnrollment.certificate_code == code)
    )
    if enrollment is None:
        raise NotFound()
    return enrollment


async def check_certificate(session: AsyncSession, code: str) -> CertificateCheck:
    enrollment = await _by_code(session, code)
    assert enrollment.completed_at
    org = await session.scalar(select(Organization).order_by(Organization.id).limit(1))
    return CertificateCheck(
        full_name=enrollment.user.full_name,
        course=enrollment.course.title,
        completed_at=enrollment.completed_at,
        organization=org.name_uz if org else None,
    )


async def certificate(session: AsyncSession, user: User, code: str, lang: str) -> bytes:
    """Sertifikat PDF: egasi yoki kurs boshqaruvchisi yuklab oladi."""
    enrollment = await _by_code(session, code)
    if enrollment.user_id != user.id and not user.can(Perm.COURSES_MANAGE):
        raise NotFound()
    data = await check_certificate(session, code)
    return await asyncio.to_thread(_certificate_pdf, data, code, lang)


def _certificate_pdf(data: CertificateCheck, code: str, lang: str) -> bytes:
    pdf = Pdf("landscape")
    pdf.set_auto_page_break(False)
    pdf.set_margins(25, 20, 25)
    pdf.add_page()
    pdf.set_draw_color(37, 99, 235)
    pdf.set_line_width(1.2)
    pdf.rect(10, 10, pdf.w - 20, pdf.h - 20)
    pdf.set_line_width(0.3)
    pdf.rect(13, 13, pdf.w - 26, pdf.h - 26)

    def centered(text: str, size: int, style: str = "", gap: float = 0) -> None:
        pdf.set_font("Serif", style, size)
        pdf.multi_cell(0, size * 0.5, text, align="C", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(gap)

    pdf.set_y(30)
    centered(data.organization or "", 14, gap=8)
    pdf.set_text_color(37, 99, 235)
    centered(t("course.certificate.title", lang), 34, "B", 8)
    pdf.set_text_color(30, 41, 59)
    centered(t("course.certificate.given", lang), 14, gap=4)
    centered(data.full_name, 26, "B", 6)
    centered(t("course.certificate.for", lang), 14, gap=4)
    centered(data.course, 20, "I")

    url = f"{settings.public_url.rstrip('/')}/verify/{code}"
    qr = io.BytesIO()
    segno.make(url, error="m").save(qr, kind="png", scale=6, border=1)
    pdf.image(qr, x=pdf.w - 53, y=pdf.h - 53, w=30)
    pdf.set_font("Serif", "", 11)
    pdf.set_xy(25, pdf.h - 40)
    pdf.cell(150, 6, f"{t('course.certificate.date', lang)}: {data.completed_at:%d.%m.%Y}")
    pdf.set_xy(25, pdf.h - 33)
    pdf.cell(150, 6, f"№ {code.upper()}")
    return bytes(pdf.output())
