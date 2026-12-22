"""Demo: hujjatlar, onboarding, bilimlar bazasi, helpdesk, kurs va ombor."""

from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import utcnow
from app.modules.access.audience import AudienceIn
from app.modules.access.service import load_permissions
from app.modules.assessments.models import Assessment
from app.modules.courses.models import Course, CourseEnrollment, CourseLesson, CourseStatus
from app.modules.documents import defaults as document_defaults
from app.modules.documents import service as documents
from app.modules.documents.models import DocumentKind, DocumentTemplate
from app.modules.documents.schemas import DocumentCreate
from app.modules.employees.models import Employee
from app.modules.helpdesk.models import (
    HelpdeskCategory,
    HelpdeskEvent,
    HelpdeskTicket,
    TicketEventKind,
    TicketPriority,
    TicketStatus,
)
from app.modules.knowledge.models import KnowledgeArticle, KnowledgeCategory, KnowledgeVersion
from app.modules.onboarding import defaults as onboarding_defaults
from app.modules.onboarding import service as onboarding
from app.modules.onboarding.models import OnboardingTemplate, ProcessKind
from app.modules.organization.models import Department
from app.modules.users.models import User
from app.modules.warehouse import service as warehouse
from app.modules.warehouse.models import MovementKind, Warehouse, WarehouseProduct
from app.modules.warehouse.schemas import MovementIn

POLICY = """# ICHKI MEHNAT TARTIBI QOIDALARI

## 1. Ish vaqti

1.1. Ish kuni 09:00 dan 18:00 gacha, tushlik 13:00–14:00.

1.2. Kechikish yoki kelmaslik haqida rahbarga oldindan xabar beriladi.

## 2. Axborot xavfsizligi

- Parollar hech kimga berilmaydi.
- Ish hujjatlari shaxsiy pochtaga yuborilmaydi.


Rahbar || {{rahbar}}
"""

# (bo'lim, sarlavha, mahkamlanganmi, matn)
ARTICLES = (
    (
        "it",
        "VPN'ga ulanish",
        True,
        """Uydan ishlash uchun kompaniya tarmog'iga VPN orqali ulaniladi.

## Qadamlar

1. **WireGuard** dasturini o'rnating.
2. IT bo'limidan olingan sozlama faylini oching.
3. `Activate` tugmasini bosing.

| Belgi | Ma'nosi |
| --- | --- |
| Yashil | Ulangan |
| Kulrang | O'chiq |

> Ulanmasa — **Yordam** bo'limidan IT'ga murojaat yuboring.
""",
    ),
    (
        "it",
        "Yangi parol qanday bo'lishi kerak",
        False,
        """- Kamida 12 belgi
- Har bir xizmat uchun alohida parol
- Parol menejeridan foydalaning

Parolingiz boshqalarga ma'lum bo'lib qolgan bo'lsa, uni **darhol** almashtiring.
""",
    ),
    (
        "hr",
        "Ta'til olish tartibi",
        True,
        """1. **Arizalar** sahifasida yangi ariza yarating va sanani tanlang.
2. Avval rahbaringiz, keyin kadrlar bo'limi tasdiqlaydi.
3. Tasdiqlangach, buyruq chiqadi — u bilan **Hujjatlar** sahifasida tanishasiz.

Arizani ta'tildan kamida **5 ish kuni** oldin yuboring.
""",
    ),
)

LESSONS = (
    (
        "Parollar",
        10,
        "Kuchli parol — himoyaning birinchi qadami.\n\n"
        "- Uzun bo'lsin: 12 belgidan ko'p\n- Takrorlanmasin\n- Parol menejerida saqlansin",
    ),
    (
        "Fishing xatlari",
        15,
        "Fishing — ishonchli tashkilot nomidan yozilgan soxta xat.\n\n"
        "## Belgilari\n\n1. Shoshiltiradi\n2. Havola manzili g'alati\n3. Parol yoki kod so'raydi",
    ),
    (
        "Ish joyidagi xavfsizlik",
        10,
        "Joyingizdan turganda ekranni qulflang: **Win + L**.\n\n"
        "Topilgan fleshkani kompyuterga ulamang.",
    ),
)

# (nomi, toifa, birlik, narx, eng kam, kirim, chiqim)
PRODUCTS = (
    ("A4 qog'oz, 500 varaq", "Kanselyariya", "pachka", 55000, 20, 60, 25),
    ("Ruchka, ko'k", "Kanselyariya", "dona", 3000, 50, 200, 80),
    ("Printer kartriji HP 85A", "IT", "dona", 420000, 5, 8, 5),
    ("Tarmoq kabeli UTP cat6", "IT", "metr", 4500, 100, 305, 60),
    ("Suyuq sovun, 5 l", "Xo'jalik", "dona", 48000, 4, 12, 3),
    ("Qog'oz sochiq", "Xo'jalik", "quti", 90000, 6, 10, 7),
)


async def add_modules(
    session: AsyncSession,
    users: dict[str, User],
    departments: dict[str, Department],
    people: dict[str, Employee],
) -> dict[str, int]:
    for user in users.values():
        await session.refresh(user, ["employee"])
        await load_permissions(session, user)
    today = date.today()
    return {
        "documents": await _documents(session, users, people, today),
        "articles": await _knowledge(session, users),
        "tickets": await _helpdesk(session, users, departments),
        "courses": await _course(session, users, today),
        "processes": await _onboarding(session, users, people, today),
        "products": await _warehouse(session, users),
    }


async def _documents(session, users, people, today: date) -> int:
    await document_defaults.add_defaults(session)
    admin = users["admin"]
    template = await session.scalar(
        select(DocumentTemplate).where(DocumentTemplate.kind == DocumentKind.REFERENCE)
    )
    items = [
        DocumentCreate(
            kind=DocumentKind.POLICY,
            title="Ichki mehnat tartibi qoidalari",
            doc_date=today - timedelta(days=4),
            body=POLICY,
            requires_ack=True,
            audience=AudienceIn(all=True),
        ),
        DocumentCreate(
            template_id=template.id,
            title="Ish joyidan ma'lumotnoma — {{xodim}}",
            doc_date=today,
            employee_ids=[people["developer"].id],
            values={"qayerga": "bankka"},
        ),
    ]
    count = 0
    for data in items:
        for doc in await documents.create(session, admin, data):
            await documents.issue(session, admin, doc.id, None)
            count += 1
    return count


async def _knowledge(session, users) -> int:
    author = users["moderator"]
    categories = {
        "it": KnowledgeCategory(name_uz="IT yo'riqnomalari", name_ru="Инструкции IT", sort_order=1),
        "hr": KnowledgeCategory(name_uz="Kadrlar", name_ru="Кадры", sort_order=2),
    }
    session.add_all(categories.values())
    await session.flush()
    for key, title, pinned, body in ARTICLES:
        article = KnowledgeArticle(
            category_id=categories[key].id,
            title=title,
            body=body,
            is_published=True,
            is_pinned=pinned,
            author_id=author.id,
        )
        session.add(article)
        await session.flush()
        session.add(
            KnowledgeVersion(
                article_id=article.id, version=1, title=title, body=body, editor_id=author.id
            )
        )
    return len(ARTICLES)


async def _helpdesk(session, users, departments) -> int:
    it = HelpdeskCategory(
        name_uz="Kompyuter va dasturlar",
        name_ru="Компьютеры и программы",
        department_id=departments["it"].id,
        sla_hours=8,
    )
    facility = HelpdeskCategory(
        name_uz="Xo'jalik ishlari",
        name_ru="Хозяйственные вопросы",
        department_id=departments["admin"].id,
        sla_hours=24,
    )
    session.add_all([it, facility])
    await session.flush()
    now = utcnow()
    printer = HelpdeskTicket(
        category_id=it.id,
        title="Printer qog'oz tortmayapti",
        description="Buxgalteriyadagi printer har safar qog'ozni tiqib qo'yyapti.",
        location="3-qavat, 305-xona",
        priority=TicketPriority.HIGH,
        requester_id=users["admin"].id,
        due_at=now + timedelta(hours=6),
    )
    monitor = HelpdeskTicket(
        category_id=it.id,
        title="Ikkinchi monitor kerak",
        status=TicketStatus.WAITING,
        requester_id=users["moderator"].id,
        assignee_id=users["manager"].id,
        due_at=now + timedelta(hours=2),
    )
    lamp = HelpdeskTicket(
        category_id=facility.id,
        title="Majlis xonasida chiroq yonmayapti",
        status=TicketStatus.RESOLVED,
        requester_id=users["xodim"].id,
        resolved_at=now - timedelta(hours=1),
        created_at=now - timedelta(hours=9),
    )
    session.add_all([printer, monitor, lamp])
    await session.flush()
    session.add(
        HelpdeskEvent(
            ticket_id=monitor.id,
            author_id=users["manager"].id,
            kind=TicketEventKind.COMMENT,
            body="Qaysi o'lcham qulay: 24 yoki 27 dyuym?",
        )
    )
    return 3


async def _course(session, users, today: date) -> int:
    course = Course(
        title="Axborot xavfsizligi",
        description="Har bir xodim bilishi kerak bo'lgan asosiy qoidalar. Yakunida qisqa test.",
        status=CourseStatus.PUBLISHED,
        is_open=True,
        assessment_id=await session.scalar(select(Assessment.id).order_by(Assessment.id).limit(1)),
        created_by_id=users["admin"].id,
        lessons=[
            CourseLesson(position=i, title=title, duration_minutes=minutes, body=body)
            for i, (title, minutes, body) in enumerate(LESSONS)
        ],
    )
    session.add(course)
    await session.flush()
    for login in ("xodim", "manager"):
        session.add(
            CourseEnrollment(
                course_id=course.id, user_id=users[login].id, due_date=today + timedelta(days=14)
            )
        )
    return 1


async def _onboarding(session, users, people, today: date) -> int:
    await onboarding_defaults.add_defaults(session)
    template_id = await session.scalar(
        select(OnboardingTemplate.id).where(OnboardingTemplate.kind == ProcessKind.ONBOARDING)
    )
    template = await onboarding.get_template(session, template_id)
    process, _ = await onboarding.start(
        session, users["admin"], template, people["developer"], today - timedelta(days=2)
    )
    for step in process.steps[:3]:
        step.done_at, step.done_by_id = utcnow(), users["admin"].id
    return 1


async def _warehouse(session, users) -> int:
    main = Warehouse(name="Asosiy ombor", address="Toshkent, 1-qavat")
    branch = Warehouse(name="Samarqand ombori")
    session.add_all([main, branch])
    await session.flush()
    actor = users["admin"]
    for index, (name, category, unit, price, minimum, came, went) in enumerate(PRODUCTS, start=1):
        product = WarehouseProduct(
            sku=f"M-{index:05d}",
            name=name,
            category=category,
            unit=unit,
            min_quantity=Decimal(minimum),
        )
        session.add(product)
        await session.flush()
        base = {"product_id": product.id, "warehouse_id": main.id}
        await warehouse.move(
            session,
            actor,
            MovementIn(
                **base,
                kind=MovementKind.IN,
                quantity=Decimal(came),
                price=Decimal(price),
                partner="«Ofis Ta'minot» MChJ",
                document_no=f"YX-{100 + index}",
            ),
        )
        await warehouse.move(
            session,
            actor,
            MovementIn(**base, kind=MovementKind.OUT, quantity=Decimal(went), partner="Bo'limlar"),
        )
    return len(PRODUCTS)
