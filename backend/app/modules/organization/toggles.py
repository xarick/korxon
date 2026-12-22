"""Modullarni yoqish va o'chirish (`Organization.settings["disabled_modules"]`)."""

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.core.exceptions import BadRequest, Forbidden
from app.core.modules import REQUIRES, Module
from app.modules.organization.models import Organization

KEY = "disabled_modules"


async def enabled_modules(session: AsyncSession) -> frozenset[Module]:
    raw = await session.scalar(select(Organization.settings).order_by(Organization.id).limit(1))
    disabled = (raw or {}).get(KEY) or []
    return frozenset(m for m in Module if m.value not in disabled)


async def is_enabled(session: AsyncSession, module: Module) -> bool:
    return module in await enabled_modules(session)


async def ensure_enabled(session: AsyncSession, *modules: Module) -> None:
    if set(modules) - await enabled_modules(session):
        raise Forbidden("module.disabled")


async def save(session: AsyncSession, enabled: set[Module]) -> None:
    for module in enabled:
        for needed in REQUIRES.get(module, ()):
            if needed not in enabled:
                raise BadRequest("module.requires", module=module.value, needed=needed.value)
    org = await session.scalar(select(Organization).order_by(Organization.id).limit(1))
    if org is None:
        raise BadRequest("attendance.no_organization")
    org.settings = {
        **(org.settings or {}),
        KEY: [m.value for m in Module if m not in enabled],
    }


def gate(*modules: Module, exempt: tuple[str, ...] = ()):
    """Router uchun dependency: modul o'chirilgan bo'lsa — 403 `module.disabled`.

    `exempt` — boshqa modullarga ham kerak yo'llar (masalan, ariza kunlarini sanash uchun
    ish kalendari).
    """

    async def _check(request: Request, session: AsyncSession = Depends(get_session)) -> None:
        if not any(part in request.url.path for part in exempt):
            await ensure_enabled(session, *modules)

    return Depends(_check)
