"""Bilimlar bazasi API."""

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request, Response

from app.core.deps import CurrentUser, SessionDep, require
from app.core.i18n import request_lang, t
from app.core.permissions import Perm
from app.core.schemas import Page, PageParams, make_page
from app.modules.attachments.service import remove_files
from app.modules.knowledge import service
from app.modules.knowledge.schemas import (
    ArticleDetail,
    ArticleIn,
    ArticleRow,
    CategoryIn,
    CategoryRead,
    VersionDetail,
    VersionRow,
)
from app.modules.users.models import User

router = APIRouter(prefix="/knowledge", tags=["knowledge"])

MANAGE = require(Perm.KNOWLEDGE_MANAGE)


@router.get("/categories", response_model=list[CategoryRead])
async def list_categories(user: CurrentUser, session: SessionDep):
    return await service.list_categories(session, user)


@router.post("/categories", response_model=CategoryRead, status_code=201)
async def create_category(data: CategoryIn, session: SessionDep, _: User = MANAGE):
    category = await service.save_category(session, data)
    await session.commit()
    return category


@router.put("/categories/{category_id}", response_model=CategoryRead)
async def update_category(
    category_id: int, data: CategoryIn, session: SessionDep, _: User = MANAGE
):
    category = await service.save_category(session, data, category_id)
    await session.commit()
    return category


@router.delete("/categories/{category_id}", status_code=204)
async def delete_category(category_id: int, session: SessionDep, _: User = MANAGE):
    await service.delete_category(session, category_id)
    await session.commit()
    return Response(status_code=204)


@router.get("/articles", response_model=Page[ArticleRow])
async def list_articles(
    user: CurrentUser,
    session: SessionDep,
    params: PageParams = Depends(),
    q: str | None = Query(None, max_length=100),
    category_id: int | None = None,
):
    """Maqolalar va qidiruv (sarlavha va matn bo'yicha). `category_id=0` — bo'limsizlar."""
    items, total = await service.list_articles(session, user, params, q, category_id)
    return make_page(items, total, params)


@router.post("/articles", response_model=ArticleDetail, status_code=201)
async def create_article(data: ArticleIn, session: SessionDep, actor: User = MANAGE):
    article = await service.save(session, actor, data)
    await session.commit()
    return await service.get(session, actor, article.id)


@router.get("/articles/{article_id}", response_model=ArticleDetail)
async def get_article(article_id: int, user: CurrentUser, session: SessionDep):
    return await service.get(session, user, article_id)


@router.put("/articles/{article_id}", response_model=ArticleDetail)
async def update_article(
    article_id: int, data: ArticleIn, session: SessionDep, actor: User = MANAGE
):
    """Matn o'zgarsa, eski holati versiyalar tarixida qoladi."""
    await service.save(session, actor, data, article_id)
    await session.commit()
    return await service.get(session, actor, article_id)


@router.delete("/articles/{article_id}", status_code=204)
async def delete_article(
    article_id: int, session: SessionDep, background: BackgroundTasks, _: User = MANAGE
):
    paths = await service.delete(session, article_id)
    await session.commit()
    background.add_task(remove_files, paths)
    return Response(status_code=204)


@router.get("/articles/{article_id}/versions", response_model=list[VersionRow])
async def list_versions(article_id: int, session: SessionDep, _: User = MANAGE):
    return await service.versions(session, article_id)


@router.get("/articles/{article_id}/versions/{number}", response_model=VersionDetail)
async def get_version(article_id: int, number: int, session: SessionDep, _: User = MANAGE):
    return await service.version(session, article_id, number)


@router.post("/articles/{article_id}/versions/{number}/restore", response_model=ArticleDetail)
async def restore_version(
    article_id: int, number: int, request: Request, session: SessionDep, actor: User = MANAGE
):
    comment = t("knowledge.restored", request_lang(request), version=number)
    await service.restore(session, actor, article_id, number, comment)
    await session.commit()
    return await service.get(session, actor, article_id)
