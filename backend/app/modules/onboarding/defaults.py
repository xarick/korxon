"""Namuna rejalar: ishga kirish va ishdan bo'shash."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.onboarding.models import (
    AssigneeKind,
    OnboardingTemplate,
    OnboardingTemplateStep,
    ProcessKind,
    StepAction,
)

EMPLOYEE, MANAGER, HR = AssigneeKind.EMPLOYEE, AssigneeKind.MANAGER, AssigneeKind.INITIATOR

# (nomi, turi, [(bosqich, mas'ul, kun, amal)])
DEFAULTS = (
    (
        "Yangi xodim",
        ProcessKind.ONBOARDING,
        [
            ("Portalda hisob ochish", HR, -1, StepAction.NONE),
            ("Ish joyi va texnikani tayyorlash", HR, -1, StepAction.NONE),
            ("Mehnat shartnomasi va buyruqni rasmiylashtirish", HR, 0, StepAction.NONE),
            ("Jamoa bilan tanishtirish, vazifalarni tushuntirish", MANAGER, 0, StepAction.NONE),
            ("Ichki tartib-qoidalar bilan tanishish", EMPLOYEE, 1, StepAction.NONE),
            ("Profilni to'ldirish: foto, aloqa ma'lumotlari", EMPLOYEE, 2, StepAction.NONE),
            ("Birinchi hafta yakuni bo'yicha suhbat", MANAGER, 7, StepAction.NONE),
            ("Sinov muddati bo'yicha xulosa", MANAGER, 80, StepAction.NONE),
        ],
    ),
    (
        "Ishdan bo'shash",
        ProcessKind.OFFBOARDING,
        [
            ("Ishlarni hamkasbiga topshirish", EMPLOYEE, -3, StepAction.NONE),
            ("Texnika va jihozlarni qaytarib olish", HR, 0, StepAction.RETURN_ASSETS),
            ("Buyruqni rasmiylashtirish", HR, 0, StepAction.NONE),
            ("Yakuniy hisob-kitob", HR, 0, StepAction.NONE),
            ("Portaldagi hisobni yopish", HR, 0, StepAction.CLOSE_ACCOUNT),
            ("Yakuniy suhbat", MANAGER, 0, StepAction.NONE),
        ],
    ),
)


async def add_defaults(session: AsyncSession) -> int:
    """Shu turdagi reja umuman bo'lmasa — namunasini qo'shadi."""
    existing = set(await session.scalars(select(OnboardingTemplate.kind)))
    missing = [d for d in DEFAULTS if d[1] not in existing]
    session.add_all(
        OnboardingTemplate(
            name=name,
            kind=kind,
            steps=[
                OnboardingTemplateStep(
                    position=index, title=title, assignee_kind=who, due_days=days, action=action
                )
                for index, (title, who, days, action) in enumerate(steps)
            ],
        )
        for name, kind, steps in missing
    )
    await session.flush()
    return len(missing)
