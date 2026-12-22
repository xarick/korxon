"""Bilimlar bazasi: qidiruv, ko'rish huquqi va versiyalar."""

import re

from sqlalchemy import ColumnElement, and_, case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.exceptions import BadRequest, Conflict, NotFound
from app.core.permissions import Perm
from app.core.schemas import PageParams, paginate
from app.modules.access import audience
from app.modules.access.audience import AudienceContext
from app.modules.attachments import service as attachments
from app.modules.attachments.models import OwnerType
from app.modules.knowledge.models import KnowledgeArticle, KnowledgeCategory, KnowledgeVersion
from app.modules.knowledge.schemas import (
    ArticleDetail,
    ArticleIn,
    ArticleRow,
    CategoryIn,
    CategoryRead,
)
from app.modules.users.models import User

SNIPPET = 180
_MARKUP = re.compile(r"[#*_`>|~]+|\[([^\]]*)\]\([^)]*\)|^\s*[-+]\s+", re.MULTILINE)


async def _visible(session: AsyncSession, user: User) -> ColumnElement[bool] | None:
    """Boshqaruvchi qoralamalarni ham ko'radi, qolganlar — chop etilgan va o'ziga ochig'ini."""
    if user.can(Perm.KNOWLEDGE_MANAGE):
        return None
    ctx = await AudienceContext.of(session, user)
    return and_(KnowledgeArticle.is_published.is_(True), audience.visible_to(KnowledgeArticle, ctx))


# ── Bo'limlar ──


async def list_categories(session: AsyncSession, user: User) -> list[CategoryRead]:
    count = select(KnowledgeArticle.category_id, func.count().label("n")).group_by(
        KnowledgeArticle.category_id
    )
    if (visible := await _visible(session, user)) is not None:
        count = count.where(visible)
    counts = {category_id: n for category_id, n in (await session.execute(count)).all()}
    rows = await session.scalars(
        select(KnowledgeCategory).order_by(KnowledgeCategory.sort_order, KnowledgeCategory.name_uz)
    )
    result = []
    for row in rows:
        data = CategoryRead.model_validate(row)
        data.articles_count = counts.get(row.id, 0)
        result.append(data)
    return result


async def save_category(
    session: AsyncSession, data: CategoryIn, category_id: int | None = None
) -> KnowledgeCategory:
    category = await session.get(KnowledgeCategory, category_id) if category_id else None
    if category_id and category is None:
        raise NotFound()
    category = category or KnowledgeCategory()
    for field, value in data.model_dump().items():
        setattr(category, field, value)
    session.add(category)
    await session.flush()
    return category


async def delete_category(session: AsyncSession, category_id: int) -> None:
    """Maqolalari o'chmaydi — «bo'limsiz» bo'lib qoladi."""
    category = await session.get(KnowledgeCategory, category_id)
    if category is None:
        raise NotFound()
    await session.delete(category)


# ── Maqolalar ──


def _snippet(body: str, words: list[str]) -> str:
    """Topilgan so'z atrofidagi matn (yoki maqola boshi), belgilashlarsiz."""
    text = " ".join(_MARKUP.sub(lambda m: m.group(1) or " ", body).split())
    low = text.lower()
    found = [i for w in words if (i := low.find(w.lower())) >= 0]
    start = max(min(found) - 60, 0) if found else 0
    cut = text[start : start + SNIPPET]
    return f"{'…' if start else ''}{cut}{'…' if start + SNIPPET < len(text) else ''}"


async def list_articles(
    session: AsyncSession,
    user: User,
    params: PageParams,
    q: str | None = None,
    category_id: int | None = None,
) -> tuple[list[ArticleRow], int]:
    stmt = select(KnowledgeArticle).options(
        joinedload(KnowledgeArticle.author), joinedload(KnowledgeArticle.category)
    )
    if (visible := await _visible(session, user)) is not None:
        stmt = stmt.where(visible)
    if category_id is not None:  # 0 — bo'limsizlar
        stmt = stmt.where(
            KnowledgeArticle.category_id == category_id
            if category_id
            else KnowledgeArticle.category_id.is_(None)
        )
    words = (q or "").split()[:6]
    order: list = [KnowledgeArticle.is_pinned.desc()]
    if words:
        for word in words:
            stmt = stmt.where(
                or_(
                    KnowledgeArticle.title.icontains(word, autoescape=True),
                    KnowledgeArticle.body.icontains(word, autoescape=True),
                )
            )
        # Sarlavhasida ko'proq so'z topilgani yuqorida
        rank = sum(
            (
                case((KnowledgeArticle.title.icontains(w, autoescape=True), 1), else_=0)
                for w in words[1:]
            ),
            case((KnowledgeArticle.title.icontains(words[0], autoescape=True), 1), else_=0),
        )
        order = [rank.desc()]
    stmt = stmt.order_by(*order, KnowledgeArticle.updated_at.desc(), KnowledgeArticle.id.desc())
    rows, total = await paginate(session, stmt, params)
    items = []
    for row in rows:
        data = ArticleRow.model_validate(row)
        data.snippet = _snippet(row.body, words)
        items.append(data)
    return items, total


async def _load(session: AsyncSession, article_id: int, lock: bool = False) -> KnowledgeArticle:
    if lock:
        await session.execute(
            select(KnowledgeArticle.id).where(KnowledgeArticle.id == article_id).with_for_update()
        )
    article = await session.scalar(
        select(KnowledgeArticle)
        .options(joinedload(KnowledgeArticle.author), joinedload(KnowledgeArticle.category))
        .where(KnowledgeArticle.id == article_id)
        .execution_options(populate_existing=True)
    )
    if article is None:
        raise NotFound()
    return article


async def get(session: AsyncSession, user: User, article_id: int) -> ArticleDetail:
    article = await _load(session, article_id)
    manage = user.can(Perm.KNOWLEDGE_MANAGE)
    if not manage:
        ctx = await AudienceContext.of(session, user)
        if not article.is_published or not audience.matches(article, ctx):
            raise NotFound()
    data = ArticleDetail(
        **ArticleRow.model_validate(article).model_dump(),
        body=article.body,
    )
    if manage:
        data.audience = await audience.read(session, article)
    return data


def _add_version(
    session: AsyncSession, article: KnowledgeArticle, editor: User, comment: str | None
) -> None:
    session.add(
        KnowledgeVersion(
            article_id=article.id,
            version=article.version,
            title=article.title,
            body=article.body,
            comment=comment,
            editor_id=editor.id,
        )
    )


async def save(
    session: AsyncSession, actor: User, data: ArticleIn, article_id: int | None = None
) -> KnowledgeArticle:
    """Sarlavha yoki matn o'zgarsa — yangi versiya; faqat sozlama o'zgarsa — versiyasiz."""
    if data.category_id and await session.get(KnowledgeCategory, data.category_id) is None:
        raise BadRequest("common.invalid_reference", field="category_id")
    if article_id:
        article = await _load(session, article_id, lock=True)
        if data.base_version is not None and data.base_version != article.version:
            raise Conflict("knowledge.changed")
        changed = (article.title, article.body) != (data.title, data.body)
        if changed:
            article.version += 1
    else:
        article = KnowledgeArticle(author_id=actor.id, version=1)
        changed = True
        session.add(article)
    for field in ("title", "body", "category_id", "is_published", "is_pinned"):
        setattr(article, field, getattr(data, field))
    await audience.apply(session, article, data.audience)
    await session.flush()
    if changed:
        _add_version(session, article, actor, data.comment)
        await session.flush()
    return article


async def versions(session: AsyncSession, article_id: int) -> list[KnowledgeVersion]:
    await _load(session, article_id)
    rows = await session.scalars(
        select(KnowledgeVersion)
        .options(joinedload(KnowledgeVersion.editor))
        .where(KnowledgeVersion.article_id == article_id)
        .order_by(KnowledgeVersion.version.desc())
    )
    return list(rows)


async def version(session: AsyncSession, article_id: int, number: int) -> KnowledgeVersion:
    row = await session.scalar(
        select(KnowledgeVersion)
        .options(joinedload(KnowledgeVersion.editor))
        .where(KnowledgeVersion.article_id == article_id, KnowledgeVersion.version == number)
    )
    if row is None:
        raise NotFound()
    return row


async def restore(
    session: AsyncSession, actor: User, article_id: int, number: int, comment: str
) -> None:
    """Eski versiyani tiklash — tarix o'chmaydi, u yangi versiya bo'lib yoziladi."""
    article = await _load(session, article_id, lock=True)
    old = await version(session, article_id, number)
    if (article.title, article.body) == (old.title, old.body):
        return
    article.title, article.body = old.title, old.body
    article.version += 1
    await session.flush()
    _add_version(session, article, actor, comment)


async def delete(session: AsyncSession, article_id: int) -> list:
    article = await _load(session, article_id)
    paths = await attachments.delete_for_owner(session, OwnerType.ARTICLE, article_id)
    await session.delete(article)
    return paths
