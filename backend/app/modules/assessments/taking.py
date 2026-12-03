"""Test topshirish: xodim va nomzod uchun umumiy logika.

Vaqt chegarasi serverda tekshiriladi: muddat o'tgach javob qabul qilinmaydi va urinish keyingi
murojaatda avtomatik yakunlanadi. To'g'ri javoblar topshiruvchiga hech qachon yuborilmaydi.
"""

import random
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import utcnow
from app.core.exceptions import BadRequest, NotFound
from app.modules.assessments.models import (
    Answer,
    Assessment,
    AssessmentStatus,
    Assignment,
    Attempt,
    AttemptStatus,
    Question,
    QuestionKind,
)
from app.modules.assessments.schemas import (
    AttemptView,
    MyAssessment,
    MyResult,
    SavedAnswer,
    TakeOption,
    TakeQuestion,
)

# Tarmoq kechikishi uchun: muddatdan keyin shuncha vaqt ichida kelgan javob qabul qilinadi
GRACE = timedelta(seconds=15)


@dataclass(frozen=True)
class Taker:
    """Testni kim topshirmoqda: xodim (`user_id`) yoki nomzod (`candidate_id`)."""

    user_id: int | None = None
    candidate_id: int | None = None

    @property
    def is_candidate(self) -> bool:
        return self.candidate_id is not None

    def owns(self, model) -> ColumnElement[bool]:
        if self.candidate_id is not None:
            return model.candidate_id == self.candidate_id
        return model.user_id == self.user_id


def _load_assessment():
    return selectinload(Assessment.questions).selectinload(Question.options)


async def _assessment(session: AsyncSession, assessment_id: int) -> Assessment:
    item = await session.scalar(
        select(Assessment).options(_load_assessment()).where(Assessment.id == assessment_id)
    )
    if item is None:
        raise NotFound()
    return item


def result_for(taker: Taker, assessment: Assessment, attempt: Attempt) -> MyResult | None:
    """Natija faqat xodimga, test sozlamasi ruxsat bersa va baholangan bo'lsa ko'rsatiladi."""
    if taker.is_candidate or not assessment.show_results:
        return None
    if attempt.status != AttemptStatus.GRADED:
        return None
    return MyResult(
        score=attempt.score,
        max_score=attempt.max_score,
        percent=attempt.percent,
        passed=attempt.passed,
    )


async def my_assessments(session: AsyncSession, taker: Taker) -> list[MyAssessment]:
    rows = await session.execute(
        select(Assignment, Assessment)
        .join(Assessment, Assessment.id == Assignment.assessment_id)
        .where(taker.owns(Assignment), Assessment.status == AssessmentStatus.PUBLISHED)
        .order_by(Assignment.due_date.nulls_last(), Assignment.id.desc())
    )
    pairs = rows.all()
    if not pairs:
        return []
    ids = [a.id for _, a in pairs]
    counts = dict(
        (
            await session.execute(
                select(Question.assessment_id, func.count())
                .where(Question.assessment_id.in_(ids))
                .group_by(Question.assessment_id)
            )
        ).all()
    )
    attempts: dict[int, list[Attempt]] = {}
    for attempt in await session.scalars(
        select(Attempt)
        .where(taker.owns(Attempt), Attempt.assessment_id.in_(ids))
        .order_by(Attempt.started_at)
    ):
        await _expire_if_needed(session, attempt)
        attempts.setdefault(attempt.assessment_id, []).append(attempt)

    result = []
    for assignment, assessment in pairs:
        mine = attempts.get(assessment.id, [])
        last = mine[-1] if mine else None
        in_progress = last if last and last.status == AttemptStatus.IN_PROGRESS else None
        result.append(
            MyAssessment(
                assessment_id=assessment.id,
                title=assessment.title,
                description=assessment.description,
                time_limit_minutes=assessment.time_limit_minutes,
                questions_count=counts.get(assessment.id, 0),
                max_attempts=assessment.max_attempts,
                due_date=assignment.due_date,
                attempts_used=len(mine),
                in_progress_attempt_id=in_progress.id if in_progress else None,
                last_status=last.status if last else None,
                can_start=in_progress is not None or len(mine) < assessment.max_attempts,
                result=result_for(taker, assessment, last) if last else None,
            )
        )
    return result


async def start(session: AsyncSession, taker: Taker, assessment_id: int) -> Attempt:
    """Yangi urinish boshlaydi (tugallanmagani bo'lsa — o'shani qaytaradi)."""
    # Qatorni qulflash: ikki marta bosilgan «Boshlash» ikkita urinish yaratmasin
    assignment = await session.scalar(
        select(Assignment)
        .where(taker.owns(Assignment), Assignment.assessment_id == assessment_id)
        .with_for_update()
    )
    assessment = await _assessment(session, assessment_id)
    if assignment is None or assessment.status != AssessmentStatus.PUBLISHED:
        raise NotFound()

    previous = list(
        await session.scalars(
            select(Attempt).where(taker.owns(Attempt), Attempt.assessment_id == assessment_id)
        )
    )
    for attempt in previous:
        await _expire_if_needed(session, attempt)
        if attempt.status == AttemptStatus.IN_PROGRESS:
            return attempt
    if len(previous) >= assessment.max_attempts:
        raise BadRequest("assessment.no_attempts_left")
    if not assessment.questions:
        raise BadRequest("assessment.no_questions")

    questions = list(assessment.questions)
    if assessment.shuffle_questions:
        random.shuffle(questions)
    option_order: dict[str, list[int]] = {}
    for question in questions:
        options = [o.id for o in question.options]
        if assessment.shuffle_options:
            random.shuffle(options)
        option_order[str(question.id)] = options

    now = utcnow()
    attempt = Attempt(
        assessment_id=assessment.id,
        user_id=taker.user_id,
        candidate_id=taker.candidate_id,
        started_at=now,
        deadline_at=(
            now + timedelta(minutes=assessment.time_limit_minutes)
            if assessment.time_limit_minutes
            else None
        ),
        max_score=float(sum(q.points for q in assessment.questions)),
        question_order=[q.id for q in questions],
        option_order=option_order,
    )
    session.add(attempt)
    await session.flush()
    return attempt


async def _own_attempt(session: AsyncSession, taker: Taker, attempt_id: int) -> Attempt:
    # Urinish qatori qulflanadi: parallel javob saqlash, yakunlash va muddat tugashi
    # bir-birini kutadi (ikki marta yakunlanmaydi, javob ikki marta yozilmaydi)
    attempt = await session.scalar(
        select(Attempt)
        .options(selectinload(Attempt.answers))
        .where(Attempt.id == attempt_id, taker.owns(Attempt))
        .with_for_update(of=Attempt)
        .execution_options(populate_existing=True)
    )
    if attempt is None:
        raise NotFound()
    return attempt


async def view(session: AsyncSession, taker: Taker, attempt_id: int) -> AttemptView:
    attempt = await _own_attempt(session, taker, attempt_id)
    await _expire_if_needed(session, attempt)
    assessment = await _assessment(session, attempt.assessment_id)
    by_id = {q.id: q for q in assessment.questions}
    questions = []
    for qid in attempt.question_order:
        question = by_id.get(qid)
        if question is None:
            continue
        options = {o.id: o for o in question.options}
        order = attempt.option_order.get(str(qid), list(options))
        questions.append(
            TakeQuestion(
                id=question.id,
                kind=question.kind,
                text=question.text,
                points=question.points,
                options=[TakeOption(id=i, text=options[i].text) for i in order if i in options],
            )
        )
    return AttemptView(
        id=attempt.id,
        assessment_id=assessment.id,
        title=assessment.title,
        description=assessment.description,
        status=attempt.status,
        started_at=attempt.started_at,
        deadline_at=attempt.deadline_at,
        submitted_at=attempt.submitted_at,
        server_time=utcnow(),
        questions=questions,
        answers=[
            SavedAnswer(question_id=a.question_id, option_ids=a.option_ids, text=a.text)
            for a in attempt.answers
        ],
        result=result_for(taker, assessment, attempt),
    )


async def save_answer(
    session: AsyncSession,
    taker: Taker,
    attempt_id: int,
    question_id: int,
    option_ids: list[int],
    text: str | None,
) -> None:
    attempt = await _own_attempt(session, taker, attempt_id)
    if await _expire_if_needed(session, attempt) or attempt.status != AttemptStatus.IN_PROGRESS:
        raise BadRequest("assessment.attempt_closed")
    question = await session.get(Question, question_id)
    if question is None or question_id not in attempt.question_order:
        raise NotFound()
    selected = sorted(set(option_ids))
    if question.kind == QuestionKind.TEXT:
        selected = []
    else:
        text = None
        allowed = set(attempt.option_order.get(str(question_id), []))
        if not set(selected) <= allowed:
            raise BadRequest("common.invalid_reference", field="option_ids")
        if question.kind == QuestionKind.SINGLE and len(selected) > 1:
            raise BadRequest("assessment.single_choice")

    answer = next((a for a in attempt.answers if a.question_id == question_id), None)
    if answer is None:
        answer = Answer(attempt_id=attempt.id, question_id=question_id)
        session.add(answer)
    answer.option_ids = selected
    answer.text = text


async def submit(session: AsyncSession, taker: Taker, attempt_id: int) -> Attempt:
    """Urinishni yakunlaydi. Takroriy bosish xavfsiz: yakunlangan urinishga tegilmaydi."""
    attempt = await _own_attempt(session, taker, attempt_id)
    await finish_attempt(session, attempt)
    return attempt


async def finish_attempt(session: AsyncSession, attempt: Attempt) -> bool:
    """Urinishni yakunlaydi va HR'ni xabardor qiladi (`events.attempt_finished`).

    Urinish qatori qulflanib, holati qayta tekshiriladi: bir vaqtda kelgan «Yakunlash», muddat
    tugashi va fon vazifasi uni ikki marta yakunlay olmaydi. Aynan shu chaqiruvda yakunlangan
    bo'lsa True.
    """
    await session.refresh(attempt, ["status"], with_for_update=True)
    if attempt.status != AttemptStatus.IN_PROGRESS:
        return False
    await finalize(session, attempt)
    from app.modules.assessments import events  # aylanma import bo'lmasligi uchun

    await events.attempt_finished(session, attempt)
    return True


async def _expire_if_needed(session: AsyncSession, attempt: Attempt) -> bool:
    """Muddati o'tgan urinishni yakunlaydi. Yakunlangan bo'lsa True."""
    if (
        attempt.status == AttemptStatus.IN_PROGRESS
        and attempt.deadline_at is not None
        and utcnow() > attempt.deadline_at + GRACE
    ):
        return await finish_attempt(session, attempt)
    return False


def _grade_choice(question: Question, selected: list[int]) -> float:
    correct = {o.id for o in question.options if o.is_correct}
    return float(question.points) if correct and set(selected) == correct else 0.0


async def finalize(session: AsyncSession, attempt: Attempt) -> None:
    """Urinishni yakunlaydi: tanlov savollari avtomatik baholanadi, ochiq javoblar — HR'ga."""
    assessment = await _assessment(session, attempt.assessment_id)
    answers = {
        a.question_id: a
        for a in await session.scalars(select(Answer).where(Answer.attempt_id == attempt.id))
    }
    pending = False
    for question in assessment.questions:
        if question.id not in attempt.question_order:
            continue
        answer = answers.get(question.id)
        if answer is None:
            answer = Answer(attempt_id=attempt.id, question_id=question.id, option_ids=[])
            session.add(answer)
            answers[question.id] = answer
        if question.kind == QuestionKind.TEXT:
            if (answer.text or "").strip():
                answer.points = None
                pending = True
            else:
                answer.points = 0.0
        else:
            answer.points = _grade_choice(question, answer.option_ids)
    attempt.submitted_at = utcnow()
    await session.flush()
    recalculate(attempt, assessment, list(answers.values()), pending)


def recalculate(
    attempt: Attempt, assessment: Assessment, answers: list[Answer], pending: bool | None = None
) -> None:
    """Ball, foiz va o'tdi/o'tmadi. Baholanmagan javob bo'lsa — tekshiruv kutiladi."""
    if pending is None:
        pending = any(a.points is None for a in answers)
    attempt.score = float(sum(a.points or 0 for a in answers))
    attempt.status = AttemptStatus.PENDING_REVIEW if pending else AttemptStatus.GRADED
    if pending:
        attempt.percent = None
        attempt.passed = None
        return
    attempt.percent = round(attempt.score / attempt.max_score * 100, 1) if attempt.max_score else 0
    attempt.passed = attempt.percent >= assessment.pass_percent
