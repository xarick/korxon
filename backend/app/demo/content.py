"""Demo kontent: e'lonlar, testlar, nomzod, so'rovnoma va ruxsatlar guruhi."""

import random
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import utcnow
from app.core.permissions import Perm
from app.demo import data
from app.modules.access.models import UserGroup, group_members
from app.modules.announcements.models import Announcement
from app.modules.assessments.models import (
    Assessment,
    AssessmentStatus,
    Assignment,
    Question,
    QuestionKind,
    QuestionOption,
)
from app.modules.assets.models import (
    Asset,
    AssetCategory,
    AssetEvent,
    AssetEventKind,
    AssetStatus,
)
from app.modules.attendance.calendar import WorkCalendar, fill_fixed_holidays, load_rules
from app.modules.attendance.models import Attendance, AttendanceSource
from app.modules.bookings.models import Booking, BookingResource, ResourceKind
from app.modules.candidates.models import Candidate
from app.modules.employees.enums import EmploymentStatus
from app.modules.employees.models import Employee
from app.modules.organization.models import Department
from app.modules.requests.models import (
    ApprovalStage,
    ApprovalStatus,
    EmployeeRequest,
    RequestApproval,
    RequestStatus,
    RequestType,
)
from app.modules.surveys.models import Survey, SurveyOption, SurveyQuestion, SurveyQuestionKind
from app.modules.users.models import User

# (matn, turi, ball, [(variant, to'g'rimi), ...])
SECURITY_TEST: list[tuple[str, QuestionKind, int, list[tuple[str, bool]]]] = [
    (
        "Qaysi parol eng ishonchli?",
        QuestionKind.SINGLE,
        1,
        [("12345678", False), ("Toshkent2024", False), ("t7#Kq!m2-Vx9", True), ("parol", False)],
    ),
    (
        "Fishing (phishing) xatining belgilarini tanlang",
        QuestionKind.MULTIPLE,
        2,
        [
            ("Shoshilinch harakat talab qilinadi", True),
            ("Yuboruvchi manzili g'alati", True),
            ("Hamkasbingizdan kutilgan hujjat", False),
            ("Parol yoki karta ma'lumoti so'raladi", True),
        ],
    ),
    (
        "Begona fleshkani topib oldingiz. Nima qilasiz?",
        QuestionKind.SINGLE,
        1,
        [
            ("Kompyuterga ulab, egasini topaman", False),
            ("IT bo'limiga topshiraman", True),
            ("O'zimga olaman", False),
        ],
    ),
    (
        "Ish joyidan ketayotganda kompyuterni qanday qoldirasiz?",
        QuestionKind.SINGLE,
        1,
        [("Ekranni bloklayman (Win+L)", True), ("Yoqiq qoldiraman", False)],
    ),
    (
        "Shubhali xat kelganda qanday harakat qilishingizni qisqacha yozing",
        QuestionKind.TEXT,
        5,
        [],
    ),
]

SALES_TEST = [
    (
        "Mijoz e'tirozi bilan ishlashning birinchi qadami?",
        QuestionKind.SINGLE,
        1,
        [("Darhol chegirma taklif qilish", False), ("Tinglash va aniqlashtirish", True)],
    ),
    (
        "CRM nima uchun kerak? (bir nechta)",
        QuestionKind.MULTIPLE,
        2,
        [
            ("Mijozlar tarixini saqlash", True),
            ("Savdo voronkasini kuzatish", True),
            ("Buxgalteriya balansini topshirish", False),
        ],
    ),
    ("Oxirgi ish joyingizdagi eng katta savdo yutug'ingiz haqida yozing", QuestionKind.TEXT, 5, []),
]


def _assessment(title: str, description: str, questions, author: User, **fields) -> Assessment:
    return Assessment(
        title=title,
        description=description,
        created_by=author.id,
        questions=[
            Question(
                kind=kind,
                text=text,
                points=points,
                position=i,
                options=[
                    QuestionOption(text=o, is_correct=ok, position=j)
                    for j, (o, ok) in enumerate(options)
                ],
            )
            for i, (text, kind, points, options) in enumerate(questions)
        ],
        **fields,
    )


async def add_content(
    session: AsyncSession, users: dict[str, User], departments: dict[str, Department]
) -> dict[str, int]:
    hr, director, manager = users["admin"], users["director"], users["manager"]
    now = utcnow()

    session.add_all(
        [
            Announcement(
                title="Korxon portaliga xush kelibsiz!",
                body=(
                    "Hurmatli hamkasblar!\n\nEndi vazifalar, e'lonlar, testlar va so'rovnomalar "
                    "bitta joyda. Profilingizni tekshiring va Telegram botni ulang — muhim "
                    "xabarlar telefoningizga keladi."
                ),
                is_pinned=True,
                author_id=director.id,
            ),
            Announcement(
                title="Juma kuni soat 15:00 da umumiy yig'ilish",
                body=(
                    "Kun tartibi: yarim yillik natijalar, yangi ofis, savol-javob. "
                    "Qatnashish majburiy."
                ),
                is_important=True,
                author_id=director.id,
                expires_at=now + timedelta(days=10),
            ),
            Announcement(
                title="Server texnik xizmati: shanba 22:00–02:00",
                body="Bu vaqtda 1C va pochta ishlamaydi. Muhim fayllarni oldindan saqlab qo'ying.",
                author_id=manager.id,
                audience_all=False,
                audience_departments=[departments["it"].id, departments["finance"].id],
            ),
        ]
    )

    security = _assessment(
        "Axborot xavfsizligi asoslari",
        "Har bir xodim uchun majburiy test. 15 daqiqa, o'tish bali — 70%.",
        SECURITY_TEST,
        hr,
        status=AssessmentStatus.PUBLISHED,
        time_limit_minutes=15,
        pass_percent=70,
        shuffle_options=True,
    )
    sales = _assessment(
        "Savdo menejeri vakansiyasi uchun test",
        "Nomzodlar uchun kirish testi.",
        SALES_TEST,
        hr,
        status=AssessmentStatus.PUBLISHED,
        time_limit_minutes=20,
        pass_percent=60,
    )
    draft = _assessment(
        "Excel bo'yicha bilim testi (qoralama)", "Tayyorlanmoqda", SECURITY_TEST[:1], hr
    )
    session.add_all([security, sales, draft])
    candidate = Candidate(
        full_name="Rahimova Dilnoza Botir qizi",
        phone=data.DEMO_PHONE_PREFIX + "1234567",
        email=f"dilnoza@{data.DEMO_DOMAIN}",
        position_title="Savdo menejeri",
        notes="hh.uz orqali. Tajriba — 3 yil.",
        created_by=hr.id,
    )
    session.add(candidate)
    await session.flush()

    due = date.today() + timedelta(days=5)
    session.add_all(
        [
            Assignment(assessment_id=security.id, user_id=u.id, due_date=due, assigned_by=hr.id)
            for key, u in users.items()
            if key not in ("superadmin",)
        ]
        + [Assignment(assessment_id=sales.id, candidate_id=candidate.id, assigned_by=hr.id)]
    )

    session.add_all(
        [
            Survey(
                title="Ofis sharoitlari qanchalik qulay?",
                description="Anonim so'rovnoma: javobingiz kim tomonidan berilgani saqlanmaydi.",
                status="active",
                is_anonymous=True,
                results_visible=True,
                published_at=now,
                ends_at=now + timedelta(days=14),
                created_by=hr.id,
                questions=[
                    SurveyQuestion(
                        kind=SurveyQuestionKind.RATING, text="Ish joyingizni baholang", position=0
                    ),
                    SurveyQuestion(
                        kind=SurveyQuestionKind.SINGLE,
                        text="Ofisga qanday kelasiz?",
                        position=1,
                        options=[
                            SurveyOption(text=t, position=i)
                            for i, t in enumerate(
                                ["Jamoat transporti", "Shaxsiy avtomobil", "Piyoda", "Taksi"]
                            )
                        ],
                    ),
                    SurveyQuestion(
                        kind=SurveyQuestionKind.MULTIPLE,
                        text="Nimalar yetishmaydi?",
                        position=2,
                        required=False,
                        options=[
                            SurveyOption(text=t, position=i)
                            for i, t in enumerate(
                                ["Dam olish xonasi", "Avtoturargoh", "Sport zal", "Tezroq internet"]
                            )
                        ],
                    ),
                    SurveyQuestion(
                        kind=SurveyQuestionKind.TEXT,
                        text="Takliflaringiz",
                        position=3,
                        required=False,
                    ),
                ],
            ),
            Survey(
                title="Korporativ tadbir uchun joy tanlash",
                status="draft",
                is_anonymous=False,
                created_by=hr.id,
                questions=[
                    SurveyQuestion(
                        kind=SurveyQuestionKind.SINGLE,
                        text="Qayerda o'tkazamiz?",
                        position=0,
                        options=[
                            SurveyOption(text=t, position=i)
                            for i, t in enumerate(["Chorvoq", "Shahar restorani"])
                        ],
                    )
                ],
            ),
        ]
    )

    group = UserGroup(
        name_uz="Ishga qabul komissiyasi",
        name_ru="Комиссия по найму",
        description="Nomzodlar bilan ishlaydi va testlarni baholaydi",
        permissions=[Perm.CANDIDATES_MANAGE.value, Perm.ASSESSMENTS_MANAGE.value],
    )
    session.add(group)
    await session.flush()
    await session.execute(
        insert(group_members).values([{"group_id": group.id, "user_id": manager.id}])
    )
    requests = await _add_requests(session, users)
    assets = await _add_assets(session, users)
    bookings = await _add_bookings(session, users)
    attendance = await _add_attendance(session)
    return {
        "announcements": 3,
        "assessments": 3,
        "candidates": 1,
        "surveys": 2,
        "requests": requests,
        "assets": assets,
        "bookings": bookings,
        "attendance": attendance,
    }


async def _add_requests(session: AsyncSession, users: dict[str, User]) -> int:
    """Arizalar: rahbar, HR va moliya kutayotganlari, tasdiqlangan va rad etilganlari."""
    hr, director, manager = users["admin"], users["director"], users["manager"]
    xodim, moderator = users["xodim"], users["moderator"]
    today = date.today()
    now = utcnow()

    rows = await session.execute(
        select(Employee.user_id, Employee.department_id).where(Employee.user_id.is_not(None))
    )
    department_of = {user_id: department_id for user_id, department_id in rows.all()}

    def step(n, stage, status, approver=None, decided_by=None, comment=None):
        return RequestApproval(
            step=n,
            stage=stage,
            status=status,
            approver_id=approver.id if approver else None,
            decided_by_id=decided_by.id if decided_by else None,
            decided_at=now if decided_by else None,
            comment=comment,
        )

    def period(start: int, days: int) -> dict:
        begin = today + timedelta(days=start)
        return {"start_date": begin, "end_date": begin + timedelta(days=days - 1), "days": days}

    A, P, W, R = (
        ApprovalStatus.APPROVED,
        ApprovalStatus.PENDING,
        ApprovalStatus.WAITING,
        ApprovalStatus.REJECTED,
    )
    items = [
        # Xodimning ta'tili — rahbari (menejer) qarorini kutmoqda
        EmployeeRequest(
            type=RequestType.VACATION,
            requester_id=xodim.id,
            reason="Oilaviy dam olish",
            approvals=[
                step(1, ApprovalStage.MANAGER, P, approver=manager),
                step(2, ApprovalStage.HR, W),
            ],
            **period(21, 7),
        ),
        # Menejerning ta'tili — tasdiqlangan (kalendarda ko'rinadi)
        EmployeeRequest(
            type=RequestType.VACATION,
            requester_id=manager.id,
            status=RequestStatus.APPROVED,
            decided_at=now,
            approvals=[
                step(1, ApprovalStage.MANAGER, A, approver=director, decided_by=director),
                step(2, ApprovalStage.HR, A, decided_by=hr, comment="Yaxshi dam oling!"),
            ],
            **period(5, 10),
        ),
        # Moderator kasal — tasdiqlangan
        EmployeeRequest(
            type=RequestType.SICK_LEAVE,
            requester_id=moderator.id,
            status=RequestStatus.APPROVED,
            decided_at=now,
            reason="Kasallik varag'i №4521",
            approvals=[step(1, ApprovalStage.HR, A, decided_by=hr)],
            **period(-2, 4),
        ),
        # Menejerning xarajati — moliya (direktor) qarorini kutmoqda
        EmployeeRequest(
            type=RequestType.EXPENSE,
            requester_id=manager.id,
            amount=Decimal("1250000"),
            currency="UZS",
            reason="Server uchun SSD disk (chek №0187)",
            approvals=[
                step(1, ApprovalStage.MANAGER, A, approver=director, decided_by=director),
                step(2, ApprovalStage.FINANCE, P),
            ],
        ),
        # Xodimning avansi — rad etilgan
        EmployeeRequest(
            type=RequestType.ADVANCE,
            requester_id=xodim.id,
            status=RequestStatus.REJECTED,
            decided_at=now,
            amount=Decimal("3000000"),
            currency="UZS",
            approvals=[
                step(
                    1,
                    ApprovalStage.MANAGER,
                    R,
                    approver=manager,
                    decided_by=manager,
                    comment="Oy oxirida qayta yuboring",
                ),
                step(2, ApprovalStage.FINANCE, ApprovalStatus.SKIPPED),
            ],
        ),
    ]
    for item in items:
        item.department_id = department_of.get(item.requester_id)
    session.add_all(items)
    return len(items)


async def _add_assets(session: AsyncSession, users: dict[str, User]) -> int:
    """Inventar: xodimlarga berilgan noutbuklar, ombordagi monitorlar, ta'mirdagi printer."""
    hr = users["admin"]
    rows = await session.execute(
        select(Employee.user_id, Employee.id).where(Employee.user_id.is_not(None))
    )
    employee_of = {user_id: employee_id for user_id, employee_id in rows.all()}
    today = date.today()
    items: list[tuple[dict, str | None, AssetStatus]] = [
        (
            {
                "name": "Noutbuk Lenovo ThinkPad T14",
                "category": AssetCategory.LAPTOP,
                "brand": "Lenovo",
                "model": "T14 Gen 4",
                "serial_number": "PF4KX81Q",
                "purchase_price": Decimal("14500000"),
                "warranty_until": today + timedelta(days=20),
            },
            "xodim",
            AssetStatus.IN_USE,
        ),
        (
            {
                "name": 'Monitor Dell 27"',
                "category": AssetCategory.MONITOR,
                "brand": "Dell",
                "model": "P2723D",
                "serial_number": "CN0D27-2210",
                "purchase_price": Decimal("3900000"),
            },
            "xodim",
            AssetStatus.IN_USE,
        ),
        (
            {
                "name": "MacBook Air 13",
                "category": AssetCategory.LAPTOP,
                "brand": "Apple",
                "model": "M2",
                "serial_number": "C02H7XQ1",
                "purchase_price": Decimal("16800000"),
            },
            "manager",
            AssetStatus.IN_USE,
        ),
        (
            {
                "name": "iPhone 14 (xizmat telefoni)",
                "category": AssetCategory.PHONE,
                "brand": "Apple",
                "purchase_price": Decimal("9900000"),
            },
            "director",
            AssetStatus.IN_USE,
        ),
        (
            {
                "name": 'Monitor Samsung 24"',
                "category": AssetCategory.MONITOR,
                "brand": "Samsung",
                "location": "Ombor, 1-qavat",
                "purchase_price": Decimal("2100000"),
            },
            None,
            AssetStatus.IN_STOCK,
        ),
        (
            {
                "name": "Printer HP LaserJet Pro",
                "category": AssetCategory.PRINTER,
                "brand": "HP",
                "model": "M404dn",
                "location": "2-qavat, qabulxona",
                "purchase_price": Decimal("4300000"),
            },
            None,
            AssetStatus.REPAIR,
        ),
        (
            {
                "name": "Ofis kreslosi",
                "category": AssetCategory.FURNITURE,
                "location": "305-xona",
                "purchase_price": Decimal("1200000"),
            },
            None,
            AssetStatus.IN_STOCK,
        ),
        (
            {
                "name": "Router MikroTik hAP ax3",
                "category": AssetCategory.NETWORK,
                "brand": "MikroTik",
                "location": "Server xonasi",
                "purchase_price": Decimal("2700000"),
            },
            None,
            AssetStatus.IN_STOCK,
        ),
    ]
    for number, (fields, holder_key, status) in enumerate(items, start=1):
        holder = employee_of.get(users[holder_key].id) if holder_key else None
        asset = Asset(
            inventory_number=f"INV-{number:05d}",
            status=status,
            holder_id=holder,
            assigned_at=today - timedelta(days=30 * number) if holder else None,
            purchase_date=today - timedelta(days=200 + 40 * number),
            **fields,
        )
        session.add(asset)
        await session.flush()
        session.add(AssetEvent(asset_id=asset.id, kind=AssetEventKind.CREATED, actor_id=hr.id))
        if holder:
            session.add(
                AssetEvent(
                    asset_id=asset.id,
                    kind=AssetEventKind.ASSIGNED,
                    employee_id=holder,
                    actor_id=hr.id,
                )
            )
        if status == AssetStatus.REPAIR:
            session.add(
                AssetEvent(
                    asset_id=asset.id,
                    kind=AssetEventKind.REPAIR,
                    actor_id=hr.id,
                    note="Qog'oz tiqilib qolyapti",
                )
            )
    return len(items)


async def _add_bookings(session: AsyncSession, users: dict[str, User]) -> int:
    """Xonalar, mashina, proyektor va shu hafta uchun bir nechta bron (Toshkent vaqti)."""
    big = BookingResource(
        name="Katta majlis xonasi", kind=ResourceKind.ROOM, capacity=16, location="3-qavat"
    )
    small = BookingResource(
        name="Kichik xona «Samarqand»", kind=ResourceKind.ROOM, capacity=6, location="2-qavat"
    )
    car = BookingResource(
        name="Chevrolet Cobalt (01 A 000 AA)",
        kind=ResourceKind.VEHICLE,
        capacity=4,
        description="Xizmat safarlari uchun. Kalit qabulxonada.",
    )
    projector = BookingResource(name="Proyektor Epson", kind=ResourceKind.EQUIPMENT)
    session.add_all([big, small, car, projector])
    await session.flush()

    tz = ZoneInfo("Asia/Tashkent")
    today = datetime.now(tz).date()

    def at(day: int, hour: int, minute: int = 0) -> datetime:
        return datetime.combine(today + timedelta(days=day), time(hour, minute), tzinfo=tz)

    rows = [
        (big, "director", "Haftalik rahbariyat yig'ilishi", at(1, 9), at(1, 10)),
        (big, "manager", "Loyiha bo'yicha demo", at(1, 14), at(1, 15, 30)),
        (small, "xodim", "Nomzod bilan suhbat", at(1, 11), at(1, 12)),
        (small, "manager", "1:1 uchrashuv", at(2, 10), at(2, 10, 30)),
        (car, "moderator", "Soliq inspeksiyasiga hujjat topshirish", at(2, 9), at(2, 13)),
        (projector, "manager", "Mijoz ofisida taqdimot", at(3, 13), at(3, 17)),
    ]
    session.add_all(
        Booking(resource_id=r.id, user_id=users[key].id, title=title, start_at=s, end_at=e)
        for r, key, title, s, e in rows
    )
    return len(rows)


async def _add_attendance(session: AsyncSession) -> int:
    """Bayramlar (joriy va keyingi yil) va o'tgan oy boshidan bugungacha davomat.

    Ko'pchilik o'z vaqtida keladi, ba'zilar kechikadi, kamdan-kam kelmaydi; tasdiqlangan
    ta'til va boshqa arizalar kunlarida yozuv bo'lmaydi (tabelda ariza turi ko'rinadi).
    """
    rules = await load_rules(session)
    today = datetime.now(rules.tz).date()
    for year in (today.year, today.year + 1):
        await fill_fixed_holidays(session, year)
    start = (today.replace(day=1) - timedelta(days=1)).replace(day=1)
    cal = await WorkCalendar.load(session, start, today, rules)
    leaves = {
        (r.requester_id, r.start_date, r.end_date)
        for r in await session.scalars(
            select(EmployeeRequest).where(
                EmployeeRequest.status == RequestStatus.APPROVED,
                EmployeeRequest.start_date.is_not(None),
            )
        )
    }
    employees = await session.scalars(
        select(Employee).where(
            Employee.deleted_at.is_(None),
            Employee.employment_status.in_((EmploymentStatus.ACTIVE, EmploymentStatus.PROBATION)),
        )
    )
    rng = random.Random(7)
    now = datetime.now(rules.tz)
    rows = []
    for employee in employees:
        on_leave = [(s, e) for uid, s, e in leaves if uid == employee.user_id and employee.user_id]
        day = max(start, employee.hire_date or start)
        while day <= today:
            skip = not cal.is_workday(day) or any(s <= day <= e for s, e in on_leave)
            roll = rng.random()
            day, current = day + timedelta(days=1), day
            if skip or roll < 0.04:  # ~4% — sababsiz kelmagan
                continue
            late = roll > 0.85  # ~15% — kechikkan
            arrive = datetime.combine(current, rules.start, tzinfo=rules.tz) + timedelta(
                minutes=rng.randint(12, 55) if late else rng.randint(-25, 8)
            )
            leave = datetime.combine(current, rules.end, tzinfo=rules.tz) + timedelta(
                minutes=rng.randint(-10, 50)
            )
            if current == today:
                if arrive > now or roll < 0.2:
                    continue  # hali kelmagan
                leave = None
            rows.append(
                {
                    "employee_id": employee.id,
                    "date": current,
                    "check_in_at": arrive,
                    "check_out_at": leave,
                    "in_source": rng.choice((AttendanceSource.WEB, AttendanceSource.TELEGRAM)),
                    "out_source": AttendanceSource.WEB if leave else None,
                }
            )
    if rows:
        await session.execute(insert(Attendance), rows)
    return len(rows)
