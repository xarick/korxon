"""So'rovnomalar: ro'yxat, ovoz berish, natijalar va boshqarish."""

from collections import Counter

from sqlalchemy import exists, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import utcnow
from app.core.exceptions import BadRequest, Conflict, NotFound
from app.core.permissions import Perm
from app.modules.access import audience
from app.modules.access.audience import AudienceContext
from app.modules.notifications import service as notifications
from app.modules.notifications.models import Notification
from app.modules.surveys.models import (
    Survey,
    SurveyAnswer,
    SurveyOption,
    SurveyParticipant,
    SurveyQuestion,
    SurveyQuestionKind,
    SurveyResponse,
    SurveyStatus,
)
from app.modules.surveys.schemas import (
    OptionResult,
    QuestionResult,
    ResponseIn,
    SurveyCreate,
    SurveyDetail,
    SurveyOptionOut,
    SurveyOut,
    SurveyQuestionIn,
    SurveyQuestionOut,
    SurveyResults,
    SurveyUpdate,
    TextAnswer,
)
from app.modules.users.models import User
from app.modules.users.schemas import UserMini

CHOICE = (SurveyQuestionKind.SINGLE, SurveyQuestionKind.MULTIPLE)


def is_open(survey: Survey) -> bool:
    return survey.status == SurveyStatus.ACTIVE and (
        survey.ends_at is None or survey.ends_at > utcnow()
    )


def _load():
    return selectinload(Survey.questions).selectinload(SurveyQuestion.options)


async def _get(session: AsyncSession, survey_id: int) -> Survey:
    survey = await session.scalar(
        select(Survey)
        .options(_load())
        .where(Survey.id == survey_id)
        .execution_options(populate_existing=True)
    )
    if survey is None:
        raise NotFound()
    return survey


async def _responded(session: AsyncSession, survey_id: int, user_id: int) -> bool:
    return bool(
        await session.scalar(
            select(
                exists().where(
                    SurveyParticipant.survey_id == survey_id, SurveyParticipant.user_id == user_id
                )
            )
        )
    )


async def _check_visible(session: AsyncSession, user: User, survey: Survey) -> None:
    if user.can(Perm.SURVEYS_MANAGE):
        return
    if survey.status == SurveyStatus.DRAFT:
        raise NotFound()
    if not audience.matches(survey, await AudienceContext.of(session, user)):
        raise NotFound()


async def _out(
    session: AsyncSession, survey: Survey, user: User, responded: bool, cls=SurveyOut, **extra
):
    manager = user.can(Perm.SURVEYS_MANAGE)
    author = await session.get(User, survey.created_by) if survey.created_by else None
    data = cls(
        id=survey.id,
        title=survey.title,
        description=survey.description,
        status=survey.status,
        is_open=is_open(survey),
        is_anonymous=survey.is_anonymous,
        results_visible=survey.results_visible,
        ends_at=survey.ends_at,
        published_at=survey.published_at,
        created_at=survey.created_at,
        author=UserMini.model_validate(author) if author else None,
        questions_count=len(survey.questions),
        has_responded=responded,
        can_see_results=manager or (survey.results_visible and responded),
        **extra,
    )
    if manager:
        data.responses_count = await session.scalar(
            select(func.count()).where(SurveyResponse.survey_id == survey.id)
        )
        data.audience = await audience.read(session, survey)
    return data


async def list_surveys(session: AsyncSession, user: User, manage: bool) -> list[SurveyOut]:
    stmt = select(Survey).options(_load()).order_by(Survey.created_at.desc())
    if not (manage and user.can(Perm.SURVEYS_MANAGE)):
        ctx = await AudienceContext.of(session, user)
        stmt = stmt.where(Survey.status != SurveyStatus.DRAFT, audience.visible_to(Survey, ctx))
    surveys = list(await session.scalars(stmt.limit(200)))
    responded = set(
        await session.scalars(
            select(SurveyParticipant.survey_id).where(SurveyParticipant.user_id == user.id)
        )
    )
    return [await _out(session, s, user, s.id in responded) for s in surveys]


async def detail(session: AsyncSession, user: User, survey_id: int) -> SurveyDetail:
    survey = await _get(session, survey_id)
    await _check_visible(session, user, survey)
    questions = [
        SurveyQuestionOut(
            id=q.id,
            kind=q.kind,
            text=q.text,
            required=q.required,
            options=[SurveyOptionOut(id=o.id, text=o.text) for o in q.options],
        )
        for q in survey.questions
    ]
    responded = await _responded(session, survey.id, user.id)
    return await _out(session, survey, user, responded, SurveyDetail, questions=questions)


async def pending_for(session: AsyncSession, user: User) -> list[Survey]:
    """Ochiq va hali javob berilmagan so'rovnomalar (dashboard uchun)."""
    ctx = await AudienceContext.of(session, user)
    stmt = (
        select(Survey)
        .where(
            Survey.status == SurveyStatus.ACTIVE,
            (Survey.ends_at.is_(None)) | (Survey.ends_at > utcnow()),
            audience.visible_to(Survey, ctx),
            ~exists().where(
                SurveyParticipant.survey_id == Survey.id, SurveyParticipant.user_id == user.id
            ),
        )
        .order_by(Survey.ends_at.nulls_last(), Survey.created_at.desc())
    )
    return list(await session.scalars(stmt))


# ── Ovoz berish ──


async def respond(session: AsyncSession, user: User, survey_id: int, data: ResponseIn) -> None:
    survey = await _get(session, survey_id)
    await _check_visible(session, user, survey)
    if not is_open(survey):
        raise BadRequest("survey.closed")
    if not audience.matches(survey, await AudienceContext.of(session, user)):
        raise NotFound()
    if await _responded(session, survey.id, user.id):
        raise Conflict("survey.already_responded")

    questions = {q.id: q for q in survey.questions}
    given = {a.question_id: a for a in data.answers}
    if set(given) - set(questions):
        raise BadRequest("common.invalid_reference", field="question_id")

    answers: list[SurveyAnswer] = []
    for question in survey.questions:
        a = given.get(question.id)
        option_ids = sorted(set(a.option_ids)) if a else []
        text = (a.text or "").strip() if a else ""
        rating = a.rating if a else None
        valid_options = {o.id for o in question.options}
        empty = True
        if question.kind in CHOICE:
            if not set(option_ids) <= valid_options:
                raise BadRequest("common.invalid_reference", field="option_ids")
            if question.kind == SurveyQuestionKind.SINGLE and len(option_ids) > 1:
                raise BadRequest("survey.single_choice")
            empty = not option_ids
        elif question.kind == SurveyQuestionKind.TEXT:
            empty = not text
        else:
            empty = rating is None
        if empty:
            if question.required:
                raise BadRequest("survey.answer_required", question=question.position + 1)
            continue
        answers.append(
            SurveyAnswer(
                question_id=question.id,
                option_ids=option_ids if question.kind in CHOICE else [],
                text=text if question.kind == SurveyQuestionKind.TEXT else None,
                rating=rating if question.kind == SurveyQuestionKind.RATING else None,
            )
        )

    session.add(SurveyParticipant(survey_id=survey.id, user_id=user.id))
    session.add(
        SurveyResponse(
            survey_id=survey.id,
            user_id=None if survey.is_anonymous else user.id,
            created_at=None if survey.is_anonymous else utcnow(),
            answers=answers,
        )
    )
    try:
        await session.flush()
    except IntegrityError as e:
        raise Conflict("survey.already_responded") from e


# ── Natijalar ──


async def results(session: AsyncSession, user: User, survey_id: int) -> SurveyResults:
    survey = await _get(session, survey_id)
    await _check_visible(session, user, survey)
    manager = user.can(Perm.SURVEYS_MANAGE)
    if not manager and not (
        survey.results_visible and await _responded(session, survey.id, user.id)
    ):
        raise NotFound()

    responses = list(
        await session.scalars(
            select(SurveyResponse)
            .options(selectinload(SurveyResponse.answers))
            .where(SurveyResponse.survey_id == survey.id)
        )
    )
    authors: dict[int, User] = {}
    if manager and not survey.is_anonymous:
        ids = {r.user_id for r in responses if r.user_id}
        if ids:
            authors = {u.id: u for u in await session.scalars(select(User).where(User.id.in_(ids)))}

    by_question: dict[int, list[tuple[SurveyResponse, SurveyAnswer]]] = {}
    for response in responses:
        for answer in response.answers:
            by_question.setdefault(answer.question_id, []).append((response, answer))

    items = []
    for question in survey.questions:
        rows = by_question.get(question.id, [])
        result = QuestionResult(
            id=question.id, kind=question.kind, text=question.text, answered=len(rows)
        )
        if question.kind in CHOICE:
            counts = Counter(i for _, a in rows for i in a.option_ids)
            result.options = [
                OptionResult(id=o.id, text=o.text, count=counts.get(o.id, 0))
                for o in question.options
            ]
        elif question.kind == SurveyQuestionKind.RATING:
            ratings = [a.rating for _, a in rows if a.rating]
            result.rating_counts = {i: ratings.count(i) for i in range(1, 6)}
            result.rating_avg = round(sum(ratings) / len(ratings), 2) if ratings else None
        else:
            # Matnli javoblarni faqat boshqaruvchi ko'radi (oddiy qatnashchiga — faqat raqamlar)
            if manager:
                result.texts = [
                    TextAnswer(
                        text=a.text or "",
                        author=UserMini.model_validate(authors[r.user_id])
                        if r.user_id in authors
                        else None,
                    )
                    for r, a in rows
                ]
        items.append(result)

    audience_count = len(await audience.resolve_users(session, survey)) if manager else None
    return SurveyResults(
        survey_id=survey.id,
        responses=len(responses),
        audience_count=audience_count,
        questions=items,
    )


# ── Boshqarish ──


def _validate_questions(questions: list[SurveyQuestionIn]) -> None:
    for index, q in enumerate(questions):
        options = [o.strip() for o in q.options if o.strip()]
        if q.kind in CHOICE and len(options) < 2:
            raise BadRequest("survey.min_options", question=index + 1)


def _build_questions(questions: list[SurveyQuestionIn]) -> list[SurveyQuestion]:
    return [
        SurveyQuestion(
            kind=q.kind,
            text=q.text,
            required=q.required,
            position=position,
            options=[
                SurveyOption(text=text.strip(), position=i)
                for i, text in enumerate(o for o in q.options if o.strip())
            ]
            if q.kind in CHOICE
            else [],
        )
        for position, q in enumerate(questions)
    ]


async def create(session: AsyncSession, actor: User, data: SurveyCreate) -> Survey:
    _validate_questions(data.questions)
    survey = Survey(
        title=data.title,
        description=data.description,
        is_anonymous=data.is_anonymous,
        results_visible=data.results_visible,
        ends_at=data.ends_at,
        created_by=actor.id,
        questions=_build_questions(data.questions),
    )
    await audience.apply(session, survey, data.audience)
    session.add(survey)
    await session.flush()
    return survey


async def update(session: AsyncSession, survey_id: int, data: SurveyUpdate) -> None:
    survey = await _get(session, survey_id)
    changes = data.model_dump(exclude_unset=True)
    if data.questions is not None:
        if survey.status != SurveyStatus.DRAFT:
            raise BadRequest("survey.not_draft")
        _validate_questions(data.questions)
        survey.questions.clear()
        await session.flush()
        survey.questions.extend(_build_questions(data.questions))
    # Ovoz berish boshlangach anonimlikni o'zgartirib bo'lmaydi
    anonymity_changed = changes.get("is_anonymous") not in (None, survey.is_anonymous)
    if anonymity_changed and survey.status != SurveyStatus.DRAFT:
        raise BadRequest("survey.not_draft")
    for field in ("title", "is_anonymous", "results_visible"):
        if changes.get(field) is not None:
            setattr(survey, field, changes[field])
    for field in ("description", "ends_at"):
        if field in changes:
            setattr(survey, field, changes[field])
    if data.audience is not None:
        await audience.apply(session, survey, data.audience)


async def set_status(
    session: AsyncSession, actor: User, survey_id: int, status: SurveyStatus
) -> list[Notification]:
    survey = await _get(session, survey_id)
    has_responses = await session.scalar(
        select(SurveyResponse.id).where(SurveyResponse.survey_id == survey_id)
    )
    if status == SurveyStatus.DRAFT and has_responses:
        raise BadRequest("survey.has_responses")
    if status == SurveyStatus.ACTIVE and not survey.questions:
        raise BadRequest("survey.no_questions")
    first_publish = status == SurveyStatus.ACTIVE and survey.published_at is None
    survey.status = status
    if not first_publish:
        return []
    survey.published_at = utcnow()
    recipients = [u for u in await audience.resolve_users(session, survey) if u.id != actor.id]
    return await notifications.notify(
        session,
        recipients,
        "survey_new",
        link=f"/surveys/{survey.id}",
        title=survey.title,
    )


async def delete(session: AsyncSession, survey_id: int) -> None:
    await session.delete(await _get(session, survey_id))
