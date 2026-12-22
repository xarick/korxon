"""Bilimlar bazasi sxemalari."""

from datetime import datetime

from pydantic import Field

from app.core.schemas import InputSchema, ReadSchema
from app.modules.access.audience import AudienceIn, AudienceRead
from app.modules.users.schemas import UserMini


class CategoryIn(InputSchema):
    name_uz: str = Field(min_length=1, max_length=100)
    name_ru: str | None = Field(None, max_length=100)
    sort_order: int = 0


class CategoryRead(ReadSchema):
    id: int
    name_uz: str
    name_ru: str | None
    sort_order: int
    articles_count: int = 0


class CategoryMini(ReadSchema):
    id: int
    name_uz: str
    name_ru: str | None


class ArticleIn(InputSchema):
    title: str = Field(min_length=1, max_length=255)
    body: str = Field(min_length=1, max_length=200_000)
    category_id: int | None = None
    is_published: bool = True
    is_pinned: bool = False
    audience: AudienceIn = AudienceIn()
    comment: str | None = Field(None, max_length=255)  # nima o'zgardi
    # Tahrir qaysi versiyadan boshlangan: orada boshqa odam saqlagan bo'lsa — 409
    base_version: int | None = None


class ArticleRow(ReadSchema):
    id: int
    title: str
    category: CategoryMini | None
    is_published: bool
    is_pinned: bool
    version: int
    author: UserMini | None
    created_at: datetime
    updated_at: datetime
    snippet: str = ""


class ArticleDetail(ArticleRow):
    body: str
    audience: AudienceRead | None = None  # faqat boshqaruvchiga


class VersionRow(ReadSchema):
    version: int
    title: str
    comment: str | None
    editor: UserMini | None
    created_at: datetime


class VersionDetail(VersionRow):
    body: str
