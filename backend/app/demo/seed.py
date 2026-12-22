"""Demo ma'lumotlar: tashkilot, filiallar, bo'limlar, ~60 xodim, 6 ta akkaunt va vazifalar.

Ishga tushirish: `make demo` yoki `uv run python -m app.cli seed-demo`.
Har safar bazani tozalab, boshidan yaratadi.
"""

import random
import shutil
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import Base, utcnow
from app.core.security import hash_password
from app.demo import data
from app.demo.content import add_content
from app.demo.modules import add_modules
from app.modules.access.service import sync_system_roles
from app.modules.attachments.models import OwnerType
from app.modules.employees.enums import (
    EducationLevel,
    EmploymentStatus,
    EmploymentType,
    Gender,
    MaritalStatus,
    MilitaryStatus,
)
from app.modules.employees.models import Employee
from app.modules.organization.models import (
    Branch,
    Department,
    Organization,
    Position,
    PositionCategory,
)
from app.modules.tasks.models import Task, TaskPriority, TaskStatus
from app.modules.users.models import User

# Ma'lum lavozimdagi "asosiy" xodimlar (akkauntlarga bog'lanadi)
KEY_PEOPLE = (
    ("director", "ceo", "management", Gender.MALE),
    ("deputy", "deputy", "management", Gender.MALE),
    ("hr_head", "hr_head", "hr", Gender.FEMALE),
    ("chief_acc", "chief_acc", "finance", Gender.FEMALE),
    ("it_head", "it_head", "it", Gender.MALE),
    ("sales_head", "sales_head", "sales", Gender.MALE),
    ("marketing_head", "marketing_head", "marketing", Gender.FEMALE),
    ("developer", "developer", "dev", Gender.MALE),
)

# Qolgan xodimlar: (lavozim, bo'lim, soni)
STAFF = (
    ("hr_spec", "hr", 3),
    ("accountant", "finance", 4),
    ("developer", "dev", 8),
    ("sysadmin", "support", 2),
    ("support", "support", 4),
    ("sales_manager", "sales", 7),
    ("sales_manager", "sales_sam", 5),
    ("marketer", "marketing", 4),
    ("logist", "logistics", 3),
    ("driver", "logistics", 4),
    ("supply", "admin", 2),
    ("cleaner", "admin", 3),
)


async def reset(session: AsyncSession) -> None:
    """Barcha jadvallarni tozalaydi (alembic_version'dan tashqari)."""
    tables = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
    await session.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    # ID'lar 1 dan qayta boshlanadi — sessiyada eski obyektlar qolmasligi kerak
    session.expunge_all()
    # Bazadagi yozuvlari o'chgan biriktirilgan fayllar (faqat modul papkalari)
    storage = Path(settings.storage_dir)
    for owner in OwnerType:
        shutil.rmtree(storage / owner.value, ignore_errors=True)


class _Factory:
    def __init__(self, rng: random.Random) -> None:
        self.rng = rng
        self.used_pinfl: set[str] = set()
        self.counter = 0

    def person(self, gender: Gender) -> dict:
        rng = self.rng
        last = rng.choice(data.LAST_NAMES)
        father = rng.choice(data.MALE_NAMES)
        if gender == Gender.MALE:
            first, middle = rng.choice(data.MALE_NAMES), f"{father} o'g'li"
        else:
            first, middle, last = rng.choice(data.FEMALE_NAMES), f"{father} qizi", last + "a"
        birth = date(rng.randint(1968, 2003), rng.randint(1, 12), rng.randint(1, 28))
        region, districts = rng.choice(data.REGIONS)
        district = rng.choice(districts)
        university, specialty = rng.choice(data.UNIVERSITIES)
        pinfl = self._pinfl(gender, birth)
        phone = f"{data.DEMO_PHONE_PREFIX}{rng.randint(1000000, 9999999)}"
        street = rng.choice(("Navoiy", "Bobur", "Mustaqillik", "Shota Rustaveli", "Bunyodkor"))
        address = f"{region}, {district}, {street} ko'chasi, {rng.randint(1, 120)}-uy"
        married = birth.year < 1995 and rng.random() < 0.8
        return {
            "last_name": last,
            "first_name": first,
            "middle_name": middle,
            "gender": gender,
            "birth_date": birth,
            "birth_place": region,
            "nationality": "o'zbek",
            "citizenship": "O'zbekiston",
            "marital_status": MaritalStatus.MARRIED if married else MaritalStatus.SINGLE,
            "children_count": rng.randint(1, 4) if married else 0,
            "pinfl": pinfl,
            "inn": f"0{rng.randint(10_000_000, 99_999_999)}",
            "passport_series": rng.choice(("AA", "AB", "AC", "AD", "AE")),
            "passport_number": str(rng.randint(1_000_000, 9_999_999)),
            "passport_issued_by": f"{district} IIB",
            "passport_issued_date": date(
                rng.randint(2016, 2023), rng.randint(1, 12), rng.randint(1, 28)
            ),
            "phone": phone,
            "region": region,
            "district": district,
            "address_registered": address,
            "address_actual": address,
            "education_level": rng.choice(
                (
                    EducationLevel.BACHELOR,
                    EducationLevel.BACHELOR,
                    EducationLevel.MASTER,
                    EducationLevel.VOCATIONAL,
                )
            ),
            "education_institution": university,
            "specialty": specialty,
            "graduation_year": min(birth.year + 22, 2024),
            "languages": rng.choice(("o'zbek, rus", "o'zbek, rus, ingliz", "o'zbek, ingliz")),
            "military_status": (
                rng.choice((MilitaryStatus.SERVED, MilitaryStatus.EXEMPT, MilitaryStatus.RESERVE))
                if gender == Gender.MALE
                else MilitaryStatus.NOT_APPLICABLE
            ),
            "bank_name": rng.choice(("Kapitalbank", "Hamkorbank", "Ipoteka bank", "Agrobank")),
            "bank_account": "2020" + str(rng.randint(10**15, 10**16 - 1)),
            "bank_mfo": rng.choice(("01158", "00083", "00873", "00394")),
            "emergency_contact_name": f"{rng.choice(data.FEMALE_NAMES)} {last}",
            "emergency_contact_phone": f"{data.DEMO_PHONE_PREFIX}{rng.randint(1000000, 9999999)}",
            "emergency_contact_relation": rng.choice(
                ("turmush o'rtog'i", "onasi", "akasi", "opasi")
            ),
        }

    def _pinfl(self, gender: Gender, birth: date) -> str:
        while True:
            century = 3 if birth.year < 2000 else 5
            first = century + (0 if gender == Gender.MALE else 1)
            value = f"{first}{birth:%d%m%y}{self.rng.randint(1_000_000, 9_999_999)}"
            if value not in self.used_pinfl:
                self.used_pinfl.add(value)
                return value


async def seed(session: AsyncSession) -> dict[str, int]:
    """Demo ma'lumotlarni yaratadi. Natija: nechta nima yaratilgani."""
    rng = random.Random(2026)
    factory = _Factory(rng)
    today = date.today()
    await sync_system_roles(session)

    session.add(
        Organization(
            id=1,
            name_uz="Korxon Demo MChJ",
            name_ru="ООО «Korxon Demo»",
            short_name="Korxon Demo",
            legal_form="MChJ",
            description="Demo tashkilot: tizim imkoniyatlarini ko'rsatish uchun",
            inn="000123456",
            oked="62010",
            registration_number="1234567",
            registration_date=date(2015, 4, 1),
            bank_name="Kapitalbank",
            bank_account="20208000900123456001",
            bank_mfo="01158",
            director_name="Karimov Aziz Rustam o'g'li",
            region="Toshkent shahri",
            district="Yunusobod tumani",
            address_legal="Toshkent sh., Yunusobod t., Amir Temur ko'chasi, 108",
            address_actual="Toshkent sh., Yunusobod t., Amir Temur ko'chasi, 108",
            phone=data.DEMO_ORG_PHONE,
            email=f"info@{data.DEMO_DOMAIN}",
            website=f"https://{data.DEMO_DOMAIN}",
            work_week="5/2",
            work_hours="09:00-18:00",
        )
    )

    branches: dict[str, Branch] = {}
    for item in data.BRANCHES:
        fields = {k: v for k, v in item.items() if k != "key"}
        branches[item["key"]] = Branch(**fields)
    session.add_all(branches.values())
    await session.flush()

    departments: dict[str, Department] = {}
    for order, (key, uz, ru, code, parent, branch) in enumerate(data.DEPARTMENTS):
        dep = Department(
            name_uz=uz,
            name_ru=ru,
            code=code,
            parent_id=departments[parent].id if parent else None,
            branch_id=branches[branch].id,
            sort_order=order,
            location=f"{rng.randint(1, 5)}-qavat",
        )
        session.add(dep)
        await session.flush()
        departments[key] = dep

    positions: dict[str, Position] = {}
    for order, (key, uz, ru, dep, cat, lo, hi) in enumerate(data.POSITIONS):
        positions[key] = Position(
            title_uz=uz,
            title_ru=ru,
            code=key.upper().replace("_", "-"),
            department_id=departments[dep].id,
            category=PositionCategory(cat),
            min_salary=Decimal(lo),
            max_salary=Decimal(hi),
            sort_order=order,
        )
    session.add_all(positions.values())
    await session.flush()

    position_meta = {p[0]: p for p in data.POSITIONS}

    def make(
        pos_key: str, dep_key: str, gender: Gender, *, manager: Employee | None, senior: bool
    ) -> Employee:
        _, _, _, _, _, lo, hi = position_meta[pos_key]
        dep = departments[dep_key]
        hire = today - timedelta(
            days=rng.randint(30, 9 * 365) if senior else rng.randint(5, 6 * 365)
        )
        status = EmploymentStatus.ACTIVE
        if not senior:
            roll = rng.random()
            if (today - hire).days < 90:
                status = EmploymentStatus.PROBATION
            elif roll < 0.05:
                status = EmploymentStatus.ON_LEAVE
            elif roll < 0.08 and gender == Gender.FEMALE:
                status = EmploymentStatus.MATERNITY_LEAVE
            elif roll < 0.11:
                status = EmploymentStatus.DISMISSED
        salary = Decimal(rng.randrange(lo, hi + 1, 250_000))
        factory.counter += 1
        emp = Employee(
            **factory.person(gender),
            employee_number=f"{factory.counter:05d}",
            branch_id=dep.branch_id,
            department_id=dep.id,
            position_id=positions[pos_key].id,
            manager_id=manager.id if manager else None,
            employment_type=EmploymentType.FULL_TIME
            if rng.random() < 0.9
            else EmploymentType.PART_TIME,
            employment_status=status,
            hire_date=hire,
            probation_end_date=hire + timedelta(days=90),
            contract_number=f"MSh-{hire.year}/{factory.counter:03d}",
            contract_date=hire,
            work_schedule="5/2, 09:00-18:00",
            rate=Decimal("1.00"),
            salary=salary,
            salary_currency="UZS",
            office_location=f"{rng.randint(100, 520)}-xona",
            internal_phone=str(100 + factory.counter),
            work_phone=data.DEMO_ORG_PHONE,
            dismissal_date=today - timedelta(days=rng.randint(1, 60))
            if status == EmploymentStatus.DISMISSED
            else None,
        )
        login = f"{_slug(emp.first_name)}.{_slug(emp.last_name)}{factory.counter}"
        emp.email = f"{login}@{data.DEMO_DOMAIN}"
        session.add(emp)
        return emp

    key_people: dict[str, Employee] = {}
    for key, pos, dep, gender in KEY_PEOPLE:
        boss = key_people.get("director") if key != "director" else None
        if key == "developer":
            boss = key_people["it_head"]
        key_people[key] = make(pos, dep, gender, manager=boss, senior=True)
        await session.flush()

    heads = {
        "management": "director",
        "hr": "hr_head",
        "finance": "chief_acc",
        "it": "it_head",
        "dev": "it_head",
        "support": "it_head",
        "sales": "sales_head",
        "sales_sam": "sales_head",
        "marketing": "marketing_head",
    }
    for dep_key, person_key in heads.items():
        if dep_key in ("management", "hr", "finance", "it", "sales", "marketing"):
            departments[dep_key].head_employee_id = key_people[person_key].id
    branches["hq"].head_employee_id = key_people["director"].id

    staff_count = 0
    for pos, dep, count in STAFF:
        boss = key_people.get(heads.get(dep, "director"), key_people["deputy"])
        for _ in range(count):
            make(pos, dep, rng.choice((Gender.MALE, Gender.FEMALE)), manager=boss, senior=False)
            staff_count += 1
    await session.flush()

    password = hash_password(data.DEMO_PASSWORD)
    users: dict[str, User] = {}
    for account in data.DEMO_ACCOUNTS:
        employee = key_people.get(account.employee_key) if account.employee_key else None
        user = User(
            email=account.email,
            full_name=employee.full_name if employee else "Tizim administratori",
            password_hash=password,
            password_changed_at=utcnow(),
            role=account.role.value,
            language="uz",
        )
        session.add(user)
        await session.flush()
        if employee:
            employee.user_id = user.id
        users[account.email.split("@")[0]] = user

    _add_tasks(session, users, key_people)
    content = await add_content(session, users, departments)
    content |= await add_modules(session, users, departments, key_people)
    await session.commit()
    return {
        "branches": len(branches),
        "departments": len(departments),
        "positions": len(positions),
        "employees": len(key_people) + staff_count,
        "users": len(data.DEMO_ACCOUNTS),
        "tasks": len(data.DEMO_TASKS),
        **content,
    }


def _add_tasks(
    session: AsyncSession, users: dict[str, User], key_people: dict[str, Employee]
) -> None:
    accounts = {a.email.split("@")[0]: a.employee_key for a in data.DEMO_ACCOUNTS}
    today = date.today()
    for order, (title, description, status, priority, due, creator, assignee) in enumerate(
        data.DEMO_TASKS
    ):
        owner_key = accounts.get(assignee or creator)
        owner = key_people.get(owner_key) if owner_key else None
        task_status = TaskStatus(status)
        session.add(
            Task(
                title=title,
                description=description,
                status=task_status,
                priority=TaskPriority(priority),
                due_date=today + timedelta(days=due) if due is not None else None,
                creator_id=users[creator].id,
                assignee_id=users[assignee].id if assignee else None,
                department_id=owner.department_id if owner else None,
                sort_order=order,
                completed_at=utcnow() if task_status == TaskStatus.DONE else None,
            )
        )


def _slug(value: str) -> str:
    table = str.maketrans({"'": "", "ʻ": "", "ʼ": "", " ": ""})
    return value.translate(table).lower()
