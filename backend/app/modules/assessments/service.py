"""Testlarni boshqarish (HR): yaratish, savollar, tayinlash, natijalar va qo'lda baholash."""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.core.database import utcnow
from app.core.exceptions import BadRequest, NotFound
from app.modules.assessments.models import (
    Assessment,
    AssessmentStatus,
    Assignment,
    Attempt,
    AttemptStatus,
    Question,
    QuestionKind,
    QuestionOption,
)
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
    AttemptSummary,
    CandidateMini,
    GradesIn,
    QuestionIn,
    QuestionRead,
    ReviewAnswer,
)
from app.modules.assessments.taking import recalculate
from app.modules.candidates.models import Candidate, CandidateStatus
from app.modules.courses.models import Course, CourseStatus
from app.modules.employees.models import Employee
from app.modules.notifications import service as notifications
from app.modules.notifications.models import Notification
from app.modules.organization.tree import department_subtree
from app.modules.users.models import User
from app.modules.users.schemas import UserMini


def _load():
    return selectinload(Assessment.questions).selectinload(Question.options)


async def _get(session: AsyncSession, assessment_id: int) -> Assessment:
    item = await session.scalar(
        select(Assessment)
        .options(_load())
        .where(Assessment.id == assessment_id)
        .execution_options(populate_existing=True)
    )
    if item is None:
        raise NotFound()
    return item


async def _counts(session: AsyncSession, ids: list[int]) -> dict[str, dict[int, int]]:
    if not ids:
        return {}

    async def grouped(column, *where) -> dict[int, int]:
        rows = await session.execute(
            select(column, func.count()).where(column.in_(ids), *where).group_by(column)
        )
        return dict(rows.all())

    points = await session.execute(
        select(Question.assessment_id, func.coalesce(func.sum(Question.points), 0))
        .where(Question.assessment_id.in_(ids))
        .group_by(Question.assessment_id)
    )
    return {
        "questions": await grouped(Question.assessment_id),
        "points": dict(points.all()),
        "assigned": await grouped(Assignment.assessment_id),
        "attempts": await grouped(
            Attempt.assessment_id, Attempt.status != AttemptStatus.IN_PROGRESS
        ),
        "any_attempts": await grouped(Attempt.assessment_id),
        "pending": await grouped(
            Attempt.assessment_id, Attempt.status == AttemptStatus.PENDING_REVIEW
        ),
    }


def _read(item: Assessment, counts: dict[str, dict[int, int]], cls=AssessmentRead):
    data = cls.model_validate(item)
    data.questions_count = counts.get("questions", {}).get(item.id, 0)
    data.total_points = int(counts.get("points", {}).get(item.id, 0))
    data.assigned_count = counts.get("assigned", {}).get(item.id, 0)
    data.attempts_count = counts.get("attempts", {}).get(item.id, 0)
    data.pending_review = counts.get("pending", {}).get(item.id, 0)
    data.editable = counts.get("any_attempts", {}).get(item.id, 0) == 0
    return data


async def list_assessments(
    session: AsyncSession, status: AssessmentStatus | None, q: str | None
) -> list[AssessmentRead]:
    stmt = select(Assessment).order_by(Assessment.updated_at.desc())
    if status:
        stmt = stmt.where(Assessment.status == status)
    for word in (q or "").split()[:5]:
        stmt = stmt.where(Assessment.title.ilike(f"%{word}%"))
    items = list(await session.scalars(stmt))
    counts = await _counts(session, [i.id for i in items])
    return [_read(i, counts) for i in items]


async def detail(session: AsyncSession, assessment_id: int) -> AssessmentDetail:
    item = await _get(session, assessment_id)
    return _read(item, await _counts(session, [item.id]), AssessmentDetail)


async def create(session: AsyncSession, actor: User, data: AssessmentCreate) -> Assessment:
    item = Assessment(**data.model_dump(), created_by=actor.id)
    session.add(item)
    await session.flush()
    return item


async def update(session: AsyncSession, assessment_id: int, data: AssessmentUpdate) -> None:
    item = await _get(session, assessment_id)
    changes = data.model_dump(exclude_unset=True)
    if changes.get("status") == AssessmentStatus.PUBLISHED and not item.questions:
        raise BadRequest("assessment.no_questions")
    if changes.get("status") not in (None, AssessmentStatus.PUBLISHED):
        await _ensure_not_in_course(session, assessment_id, published=True)
    for field, value in changes.items():
        if value is None and field != "time_limit_minutes":
            continue
        setattr(item, field, value)


async def _ensure_not_in_course(
    session: AsyncSession, assessment_id: int, published: bool = False
) -> None:
    """Kursning yakuniy testi yo'qolib qolsa, o'quvchilar kursni tugata olmaydi."""
    stmt = select(Course.title).where(Course.assessment_id == assessment_id)
    if published:
        stmt = stmt.where(Course.status == CourseStatus.PUBLISHED)
    if title := await session.scalar(stmt.limit(1)):
        raise BadRequest("assessment.used_by_course", course=title)


async def _has_attempts(session: AsyncSession, assessment_id: int) -> bool:
    return bool(
        await session.scalar(select(Attempt.id).where(Attempt.assessment_id == assessment_id))
    )


def _validate_question(index: int, q: QuestionIn) -> None:
    if q.kind == QuestionKind.TEXT:
        return
    if len(q.options) < 2:
        raise BadRequest("assessment.min_options", question=index + 1)
    correct = sum(o.is_correct for o in q.options)
    if correct == 0 or (q.kind == QuestionKind.SINGLE and correct != 1):
        raise BadRequest("assessment.correct_required", question=index + 1)


async def replace_questions(
    session: AsyncSession, assessment_id: int, questions: list[QuestionIn]
) -> None:
    """Savollar ro'yxatini to'liq almashtiradi (faqat hali hech kim topshirmagan bo'lsa)."""
    item = await _get(session, assessment_id)
    if await _has_attempts(session, assessment_id):
        raise BadRequest("assessment.has_attempts")
    if not questions:
        await _ensure_not_in_course(session, assessment_id, published=True)
    for index, q in enumerate(questions):
        _validate_question(index, q)
    item.questions.clear()
    await session.flush()
    for position, q in enumerate(questions):
        item.questions.append(
            Question(
                kind=q.kind,
                text=q.text,
                points=q.points,
                position=position,
                options=[]
                if q.kind == QuestionKind.TEXT
                else [
                    QuestionOption(text=o.text, is_correct=o.is_correct, position=i)
                    for i, o in enumerate(q.options)
                ],
            )
        )
    if not questions and item.status == AssessmentStatus.PUBLISHED:
        item.status = AssessmentStatus.DRAFT
    item.updated_at = utcnow()
    await session.flush()


async def duplicate(session: AsyncSession, actor: User, assessment_id: int) -> Assessment:
    source = await _get(session, assessment_id)
    copy = Assessment(
        title=f"{source.title} (2)"[:255],
        description=source.description,
        time_limit_minutes=source.time_limit_minutes,
        pass_percent=source.pass_percent,
        shuffle_questions=source.shuffle_questions,
        shuffle_options=source.shuffle_options,
        max_attempts=source.max_attempts,
        show_results=source.show_results,
        created_by=actor.id,
        questions=[
            Question(
                kind=q.kind,
                text=q.text,
                points=q.points,
                position=q.position,
                options=[
                    QuestionOption(text=o.text, is_correct=o.is_correct, position=o.position)
                    for o in q.options
                ],
            )
            for q in source.questions
        ],
    )
    session.add(copy)
    await session.flush()
    return copy


async def delete(session: AsyncSession, assessment_id: int) -> None:
    item = await _get(session, assessment_id)
    if await _has_attempts(session, assessment_id):
        raise BadRequest("assessment.archive_instead")
    await _ensure_not_in_course(session, assessment_id)
    await session.delete(item)


# ── Tayinlash ──


async def assign(
    session: AsyncSession, actor: User, assessment_id: int, data: AssignIn
) -> tuple[AssignResult, list[Notification]]:
    item = await _get(session, assessment_id)
    if item.status != AssessmentStatus.PUBLISHED:
        raise BadRequest("assessment.not_published")

    user_ids = set(data.user_ids)
    if data.department_ids:
        departments: set[int] = set()
        for dep in data.department_ids:
            departments.update(await department_subtree(session, dep))
        user_ids.update(
            await session.scalars(
                select(Employee.user_id).where(
                    Employee.department_id.in_(departments),
                    Employee.user_id.is_not(None),
                    Employee.deleted_at.is_(None),
                )
            )
        )
    users = (
        list(
            await session.scalars(
                select(User).where(User.id.in_(user_ids), User.is_active.is_(True))
            )
        )
        if user_ids
        else []
    )
    candidates = (
        list(await session.scalars(select(Candidate).where(Candidate.id.in_(data.candidate_ids))))
        if data.candidate_ids
        else []
    )
    if len(candidates) != len(set(data.candidate_ids)):
        raise BadRequest("common.invalid_reference", field="candidate_ids")

    existing = await session.execute(
        select(Assignment.user_id, Assignment.candidate_id).where(
            Assignment.assessment_id == assessment_id
        )
    )
    taken_users, taken_candidates = set(), set()
    for uid, cid in existing.all():
        (taken_users if uid else taken_candidates).add(uid or cid)

    new_users = [u for u in users if u.id not in taken_users]
    new_candidates = [c for c in candidates if c.id not in taken_candidates]
    for user in new_users:
        session.add(
            Assignment(
                assessment_id=item.id,
                user_id=user.id,
                due_date=data.due_date,
                assigned_by=actor.id,
            )
        )
    for candidate in new_candidates:
        session.add(
            Assignment(
                assessment_id=item.id,
                candidate_id=candidate.id,
                due_date=data.due_date,
                assigned_by=actor.id,
            )
        )
        if candidate.status == CandidateStatus.COMPLETED:
            candidate.status = CandidateStatus.TESTING
            candidate.access_closed_at = None
    await session.flush()
    sent = await notifications.notify(
        session,
        [u for u in new_users if u.id != actor.id],
        "assessment_assigned",
        link="/tests",
        title=item.title,
        due=data.due_date.strftime("%d.%m.%Y") if data.due_date else "—",
    )
    created = len(new_users) + len(new_candidates)
    skipped = len(users) + len(candidates) - created
    return AssignResult(created=created, skipped=skipped), sent


def _summary(a: Attempt) -> AttemptSummary:
    return AttemptSummary(
        id=a.id,
        status=a.status,
        started_at=a.started_at,
        submitted_at=a.submitted_at,
        score=a.score,
        max_score=a.max_score,
        percent=a.percent,
        passed=a.passed,
    )


def _taker_info(item: Assignment | Attempt) -> dict:
    return {
        "user": UserMini.model_validate(item.user) if item.user else None,
        "candidate": CandidateMini.model_validate(item.candidate) if item.candidate else None,
    }


async def assignments(session: AsyncSession, assessment_id: int) -> list[AssignmentRow]:
    await _get(session, assessment_id)
    rows = list(
        await session.scalars(
            select(Assignment)
            .options(joinedload(Assignment.user), joinedload(Assignment.candidate))
            .where(Assignment.assessment_id == assessment_id)
            .order_by(Assignment.created_at.desc(), Assignment.id.desc())
        )
    )
    attempts = list(
        await session.scalars(
            select(Attempt)
            .where(Attempt.assessment_id == assessment_id)
            .order_by(Attempt.started_at)
        )
    )
    result = []
    for row in rows:
        mine = [
            _summary(a)
            for a in attempts
            if (row.user_id and a.user_id == row.user_id)
            or (row.candidate_id and a.candidate_id == row.candidate_id)
        ]
        result.append(
            AssignmentRow(
                id=row.id,
                due_date=row.due_date,
                created_at=row.created_at,
                attempts=mine,
                **_taker_info(row),
            )
        )
    return result


async def unassign(session: AsyncSession, assessment_id: int, assignment_id: int) -> None:
    row = await session.get(Assignment, assignment_id)
    if row is None or row.assessment_id != assessment_id:
        raise NotFound()
    taker = (
        Attempt.user_id == row.user_id if row.user_id else Attempt.candidate_id == row.candidate_id
    )
    if await session.scalar(
        select(Attempt.id).where(Attempt.assessment_id == assessment_id, taker)
    ):
        raise BadRequest("assessment.has_attempts")
    await session.delete(row)


# ── Natijalar va baholash ──


def _row(attempt: Attempt) -> dict:
    return {
        **_summary(attempt).model_dump(),
        "assessment_id": attempt.assessment_id,
        "assessment_title": attempt.assessment.title,
        **_taker_info(attempt),
    }


async def list_attempts(
    session: AsyncSession,
    assessment_id: int | None,
    status: AttemptStatus | None,
    candidate_id: int | None = None,
    limit: int = 200,
) -> list[AttemptRow]:
    stmt = (
        select(Attempt)
        .options(
            joinedload(Attempt.user), joinedload(Attempt.candidate), joinedload(Attempt.assessment)
        )
        .where(Attempt.status != AttemptStatus.IN_PROGRESS)
        .order_by(Attempt.submitted_at.desc().nulls_last(), Attempt.id.desc())
        .limit(limit)
    )
    if assessment_id:
        stmt = stmt.where(Attempt.assessment_id == assessment_id)
    if status:
        stmt = stmt.where(Attempt.status == status)
    if candidate_id:
        stmt = stmt.where(Attempt.candidate_id == candidate_id)
    return [AttemptRow(**_row(a)) for a in await session.scalars(stmt)]


async def _attempt(session: AsyncSession, attempt_id: int) -> Attempt:
    attempt = await session.scalar(
        select(Attempt)
        .options(
            joinedload(Attempt.user),
            joinedload(Attempt.candidate),
            joinedload(Attempt.assessment),
            selectinload(Attempt.answers),
        )
        .where(Attempt.id == attempt_id)
        .execution_options(populate_existing=True)
    )
    if attempt is None:
        raise NotFound()
    return attempt


async def review(session: AsyncSession, attempt_id: int) -> AttemptReview:
    attempt = await _attempt(session, attempt_id)
    assessment = await _get(session, attempt.assessment_id)
    by_id = {q.id: q for q in assessment.questions}
    answers = {a.question_id: a for a in attempt.answers}
    items = []
    for qid in attempt.question_order:
        question = by_id.get(qid)
        if question is None:
            continue
        answer = answers.get(qid)
        items.append(
            ReviewAnswer(
                question=QuestionRead.model_validate(question),
                option_ids=answer.option_ids if answer else [],
                text=answer.text if answer else None,
                points=answer.points if answer else None,
            )
        )
    return AttemptReview(**_row(attempt), answers=items)


async def grade(
    session: AsyncSession, actor: User, attempt_id: int, data: GradesIn
) -> list[Notification]:
    """Ochiq javoblarni baholash (istalgan javob ballini qo'lda o'zgartirish ham mumkin)."""
    attempt = await _attempt(session, attempt_id)
    if attempt.status == AttemptStatus.IN_PROGRESS:
        raise BadRequest("assessment.attempt_not_submitted")
    assessment = await _get(session, attempt.assessment_id)
    points = {q.id: q.points for q in assessment.questions}
    answers = {a.question_id: a for a in attempt.answers}
    for g in data.grades:
        if g.question_id not in answers or g.question_id not in points:
            raise BadRequest("common.invalid_reference", field="question_id")
        if g.points > points[g.question_id]:
            raise BadRequest("assessment.points_too_high", max=points[g.question_id])
        answers[g.question_id].points = g.points
    was_graded = attempt.status == AttemptStatus.GRADED
    recalculate(attempt, assessment, list(answers.values()))
    attempt.reviewed_by = actor.id
    attempt.reviewed_at = utcnow()
    from app.modules.courses import service as courses  # aylanma import bo'lmasligi uchun

    sent = await courses.on_attempt_graded(session, attempt)
    if (
        attempt.status == AttemptStatus.GRADED
        and not was_graded
        and attempt.user is not None
        and assessment.show_results
    ):
        sent += await notifications.notify(
            session,
            [attempt.user],
            "assessment_graded",
            link="/tests",
            title=assessment.title,
            percent=attempt.percent,
        )
    return sent


async def pending_review_count(session: AsyncSession) -> int:
    return (
        await session.scalar(
            select(func.count())
            .select_from(Attempt)
            .where(Attempt.status == AttemptStatus.PENDING_REVIEW)
        )
        or 0
    )


async def notify_submitted(
    session: AsyncSession, attempt: Attempt, taker_name: str
) -> list[Notification]:
    """Test topshirilganda: ochiq javoblar bo'lsa, test muallifiga tekshirish so'rovi."""
    if attempt.status != AttemptStatus.PENDING_REVIEW:
        return []
    assessment = await session.get(Assessment, attempt.assessment_id)
    if assessment is None or assessment.created_by is None:
        return []
    author = await session.get(User, assessment.created_by)
    if author is None:
        return []
    return await notifications.notify(
        session,
        [author],
        "assessment_review",
        link=f"/tests/manage/{assessment.id}?tab=results",
        title=assessment.title,
        name=taker_name,
    )
