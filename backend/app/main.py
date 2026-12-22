"""FastAPI ilovasi.

Yangi modul qo'shish: `app/modules/<nom>/` papkasi (models, schemas, service, router),
modelni `app/models.py` ga, nomini `app/core/modules.py` ga, routerni pastdagi
`MODULE_ROUTERS` ro'yxatiga qo'shing.
"""

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

import app.models
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.modules import Module
from app.modules.access.router import router as access_router
from app.modules.announcements.router import router as announcements_router
from app.modules.assessments import jobs as assessment_jobs
from app.modules.assessments.router import router as assessments_router
from app.modules.assessments.taking_router import candidate_router, employee_router
from app.modules.assets.router import router as assets_router
from app.modules.attachments.router import router as attachments_router
from app.modules.attendance.router import router as attendance_router
from app.modules.audit import service as audit
from app.modules.audit.router import router as audit_router
from app.modules.auth.router import router as auth_router
from app.modules.bookings.router import router as bookings_router
from app.modules.candidates.router import exam_auth_router, interviews_router, vacancies_router
from app.modules.candidates.router import router as candidates_router
from app.modules.courses.router import router as courses_router
from app.modules.dashboard.router import router as dashboard_router
from app.modules.documents.router import router as documents_router
from app.modules.employees.router import router as employees_router
from app.modules.helpdesk.router import router as helpdesk_router
from app.modules.knowledge.router import router as knowledge_router
from app.modules.notifications.router import router as notifications_router
from app.modules.notifications.router import telegram_router
from app.modules.onboarding.router import router as onboarding_router
from app.modules.organization.router import router as organization_router
from app.modules.organization.toggles import gate
from app.modules.reminders import service as reminders
from app.modules.reminders.router import router as reminders_router
from app.modules.requests.router import router as requests_router
from app.modules.surveys.router import router as surveys_router
from app.modules.system.router import router as system_router
from app.modules.tasks.router import projects_router
from app.modules.tasks.router import router as tasks_router
from app.modules.users.router import router as users_router
from app.modules.warehouse.router import router as warehouse_router

API_PREFIX = "/api/v1"

# Asosiy qism — har doim ishlaydi
ROUTERS = (
    system_router,
    auth_router,
    users_router,
    access_router,
    organization_router,
    employees_router,
    reminders_router,
    attachments_router,
    audit_router,
    dashboard_router,
    notifications_router,
    telegram_router,
)

# Yoqib-o'chiriladigan modullar (`app/core/modules.py`)
MODULE_ROUTERS = (
    (tasks_router, gate(Module.TASKS)),
    (projects_router, gate(Module.TASKS)),
    (announcements_router, gate(Module.ANNOUNCEMENTS)),
    (assessments_router, gate(Module.ASSESSMENTS)),
    (employee_router, gate(Module.ASSESSMENTS)),
    (candidates_router, gate(Module.CANDIDATES)),
    (vacancies_router, gate(Module.CANDIDATES)),
    (interviews_router, gate(Module.CANDIDATES)),
    (exam_auth_router, gate(Module.CANDIDATES)),
    (candidate_router, gate(Module.CANDIDATES)),
    (surveys_router, gate(Module.SURVEYS)),
    (requests_router, gate(Module.REQUESTS)),
    (assets_router, gate(Module.ASSETS)),
    (bookings_router, gate(Module.BOOKINGS)),
    # Ish kalendari va ish tartibi arizalar uchun ham kerak
    (
        attendance_router,
        gate(Module.ATTENDANCE, exempt=("/attendance/calendar", "/attendance/rules")),
    ),
    (documents_router, gate(Module.DOCUMENTS)),
    (onboarding_router, gate(Module.ONBOARDING)),
    (knowledge_router, gate(Module.KNOWLEDGE)),
    (helpdesk_router, gate(Module.HELPDESK)),
    (courses_router, gate(Module.COURSES)),
    (warehouse_router, gate(Module.WAREHOUSE)),
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Fon vazifalari: muddati o'tgan test urinishlarini yakunlash va kunlik eslatmalar."""
    tasks = []
    if settings.environment != "test":
        tasks = [
            asyncio.create_task(assessment_jobs.run_forever()),
            asyncio.create_task(reminders.run_forever()),
        ]
    yield
    for task in tasks:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


def create_app() -> FastAPI:
    """Ilovani yig'adi."""
    application = FastAPI(
        title=f"{settings.app_name} API",
        version=settings.app_version,
        description="Tashkilotlar uchun open source ichki portal",
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Content-Disposition"],
    )
    register_exception_handlers(application)

    @application.middleware("http")
    async def audit_context(request: Request, call_next):
        # Shu so'rov ichidagi o'zgarishlar audit jurnaliga IP va brauzer bilan yoziladi
        audit.start(
            request.client.host if request.client else None, request.headers.get("user-agent")
        )
        return await call_next(request)

    for router in ROUTERS:
        application.include_router(router, prefix=API_PREFIX)
    for router, module_gate in MODULE_ROUTERS:
        application.include_router(router, prefix=API_PREFIX, dependencies=[module_gate])
    return application


app = create_app()
