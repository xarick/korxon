"""Tizim holati va frontend uchun umumiy ma'lumotlar."""

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import text

from app.core.config import settings
from app.core.deps import SessionDep
from app.core.i18n import LANGUAGES
from app.demo.data import DEMO_ACCOUNTS, DEMO_PASSWORD
from app.modules.organization.models import Organization

router = APIRouter(tags=["system"])


class DemoAccount(BaseModel):
    login: str
    password: str
    role: str


class Meta(BaseModel):
    app_name: str
    version: str
    organization_name: str | None
    organization_name_ru: str | None
    logo_url: str | None
    languages: list[str]
    default_language: str
    demo_mode: bool
    demo_accounts: list[DemoAccount]
    telegram_enabled: bool
    email_enabled: bool
    telegram_bot_username: str | None


@router.get("/health")
async def health(session: SessionDep):
    """Sog'liq tekshiruvi (monitoring va Docker uchun)."""
    await session.execute(text("SELECT 1"))
    return {"status": "ok"}


@router.get("/meta", response_model=Meta)
async def meta(session: SessionDep):
    """Login sahifasi uchun ochiq ma'lumotlar: tashkilot nomi, tillar, demo akkauntlar."""
    org = await session.get(Organization, 1)
    return Meta(
        app_name=settings.app_name,
        version=settings.app_version,
        organization_name=org.name_uz if org else None,
        organization_name_ru=org.name_ru if org else None,
        logo_url=org.logo_url if org else None,
        languages=list(LANGUAGES),
        default_language=(org.default_language if org else None) or settings.default_language,
        demo_mode=settings.demo_mode,
        demo_accounts=[
            DemoAccount(login=a.email, password=DEMO_PASSWORD, role=a.role.value)
            for a in DEMO_ACCOUNTS
        ]
        if settings.demo_mode
        else [],
        telegram_enabled=settings.telegram_enabled,
        email_enabled=settings.email_enabled,
        telegram_bot_username=settings.telegram_bot_username or None,
    )
