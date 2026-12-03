"""Umumiy Pydantic bazaviy sxemalar va sahifalash."""

from typing import Any, TypeVar

from fastapi import Query
from pydantic import BaseModel, ConfigDict, model_validator
from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequest

T = TypeVar("T")


class InputSchema(BaseModel):
    """Kiruvchi ma'lumot: bo'sh satrlar None'ga aylanadi, bo'shliqlar kesiladi."""

    model_config = ConfigDict(str_strip_whitespace=True)

    @model_validator(mode="before")
    @classmethod
    def _empty_strings_to_none(cls, data: Any) -> Any:
        if isinstance(data, dict):
            return {
                k: (None if isinstance(v, str) and not v.strip() else v) for k, v in data.items()
            }
        return data


class ReadSchema(BaseModel):
    """ORM obyektlaridan o'qiladigan chiquvchi sxema."""

    model_config = ConfigDict(from_attributes=True)


class Page[T](BaseModel):
    """Sahifalangan ro'yxat."""

    items: list[T]
    total: int
    page: int
    page_size: int
    pages: int


class PageParams:
    """`?page=1&page_size=20` parametrlari."""

    def __init__(
        self,
        page: int = Query(1, ge=1),
        page_size: int = Query(20, ge=1, le=200),
    ) -> None:
        self.page = page
        self.page_size = page_size


async def paginate(session: AsyncSession, stmt: Select, params: PageParams) -> tuple[list, int]:
    """So'rovni sahifalaydi va (elementlar, jami) qaytaradi."""
    total = await session.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    result = await session.scalars(
        stmt.offset((params.page - 1) * params.page_size).limit(params.page_size)
    )
    return list(result.unique().all()), total or 0


def make_page(items: list, total: int, params: PageParams) -> dict:
    """Page sxemasi uchun lug'at."""
    pages = (total + params.page_size - 1) // params.page_size if total else 0
    return {
        "items": items,
        "total": total,
        "page": params.page,
        "page_size": params.page_size,
        "pages": pages,
    }


def apply_changes(obj: Any, changes: dict[str, Any], required: tuple[str, ...] = ()) -> None:
    """Obyektga o'zgarishlarni yozadi. Majburiy maydonni bo'shatishga yo'l qo'ymaydi."""
    for field, value in changes.items():
        if value is None and field in required:
            raise BadRequest("common.field_required", field=field)
        setattr(obj, field, value)
