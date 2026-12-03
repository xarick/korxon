"""Demo rejim uchun akkauntlar va tuzilma."""

from dataclasses import dataclass

from app.core.permissions import Role

DEMO_PASSWORD = "demo12345"

# Demo hech qachon haqiqiy odam yoki tashkilotga ishora qilmasligi kerak:
# - domen: example.com (RFC 2606) — hech kimga berilmaydi, xat hech kimga bormaydi;
# - telefon: +998 00 … — O'zbekistonda bunday operator kodi yo'q;
# - INN: 0 bilan boshlanadi — haqiqiy INN 0 bilan boshlanmaydi.
DEMO_DOMAIN = "korxon.example.com"
DEMO_PHONE_PREFIX = "+99800"
DEMO_ORG_PHONE = DEMO_PHONE_PREFIX + "0000100"


@dataclass(frozen=True)
class DemoAccount:
    email: str
    role: Role
    employee_key: str | None  # qaysi demo xodimga bog'lanadi


DEMO_ACCOUNTS: tuple[DemoAccount, ...] = (
    DemoAccount(f"superadmin@{DEMO_DOMAIN}", Role.SUPER_ADMIN, None),
    DemoAccount(f"admin@{DEMO_DOMAIN}", Role.ADMIN, "hr_head"),
    DemoAccount(f"director@{DEMO_DOMAIN}", Role.DIRECTOR, "director"),
    DemoAccount(f"manager@{DEMO_DOMAIN}", Role.MANAGER, "it_head"),
    DemoAccount(f"moderator@{DEMO_DOMAIN}", Role.MODERATOR, "marketing_head"),
    DemoAccount(f"xodim@{DEMO_DOMAIN}", Role.EMPLOYEE, "developer"),
)

# Doskadagi namunaviy vazifalar.
# title, description, status, priority, muddat (bugundan necha kun), yaratuvchi, ijrochi
# (yaratuvchi va ijrochi — DEMO_ACCOUNTS dagi email'ning "@" dan oldingi qismi)
DEMO_TASKS: tuple[tuple[str, str | None, str, str, int | None, str, str | None], ...] = (
    (
        "Ofis Wi-Fi tarmog'ini yangilash",
        "Yangi routerlarni o'rnatish va parolni almashtirish",
        "todo",
        "medium",
        7,
        "manager",
        "xodim",
    ),
    (
        "1C serverining zaxira nusxasi",
        "Har kuni kechasi avtomatik zaxira sozlansin",
        "in_progress",
        "high",
        2,
        "manager",
        "xodim",
    ),
    ("Portalga yangi xodimlarni kiritish", None, "todo", "low", 14, "director", "admin"),
    (
        "Yillik ta'tillar jadvalini tuzish",
        "Barcha bo'limlardan takliflarni yig'ish",
        "review",
        "high",
        3,
        "director",
        "admin",
    ),
    ("Saytdagi narxlarni yangilash", None, "in_progress", "urgent", -1, "director", "moderator"),
    (
        "Yangi kompyuterlar uchun narx so'rovi",
        "Kamida 3 ta yetkazib beruvchidan",
        "todo",
        "medium",
        None,
        "manager",
        None,
    ),
    ("Antivirus litsenziyasini uzaytirish", None, "done", "high", -5, "manager", "xodim"),
    ("Ijtimoiy tarmoqlar uchun oylik reja", None, "todo", "medium", 10, "moderator", "moderator"),
)

BRANCHES = (
    {
        "key": "hq",
        "name_uz": "Bosh ofis",
        "name_ru": "Головной офис",
        "code": "HQ",
        "region": "Toshkent shahri",
        "district": "Yunusobod tumani",
        "address": "Amir Temur ko'chasi, 108",
        "phone": DEMO_ORG_PHONE,
        "is_main": True,
    },
    {
        "key": "sam",
        "name_uz": "Samarqand filiali",
        "name_ru": "Самаркандский филиал",
        "code": "SAM",
        "region": "Samarqand viloyati",
        "district": "Samarqand shahri",
        "address": "Registon ko'chasi, 12",
        "phone": DEMO_PHONE_PREFIX + "0000200",
    },
)

# key, name_uz, name_ru, code, parent_key, branch_key
DEPARTMENTS = (
    ("management", "Rahbariyat", "Руководство", "MGT", None, "hq"),
    ("hr", "Kadrlar bo'limi", "Отдел кадров", "HR", None, "hq"),
    ("finance", "Buxgalteriya", "Бухгалтерия", "FIN", None, "hq"),
    ("it", "Axborot texnologiyalari bo'limi", "Отдел информационных технологий", "IT", None, "hq"),
    ("dev", "Dasturiy ta'minot guruhi", "Группа разработки", "IT-DEV", "it", "hq"),
    ("support", "Texnik yordam guruhi", "Группа техподдержки", "IT-SUP", "it", "hq"),
    ("sales", "Savdo bo'limi", "Отдел продаж", "SAL", None, "hq"),
    ("sales_sam", "Samarqand savdo guruhi", "Группа продаж Самарканд", "SAL-SAM", "sales", "sam"),
    ("marketing", "Marketing bo'limi", "Отдел маркетинга", "MKT", None, "hq"),
    ("logistics", "Logistika bo'limi", "Отдел логистики", "LOG", None, "sam"),
    ("admin", "Xo'jalik bo'limi", "Хозяйственный отдел", "ADM", None, "hq"),
)

# key, title_uz, title_ru, department_key, category, min_salary, max_salary
POSITIONS = (
    ("ceo", "Direktor", "Директор", "management", "leadership", 30_000_000, 45_000_000),
    (
        "deputy",
        "Direktor o'rinbosari",
        "Заместитель директора",
        "management",
        "leadership",
        22_000_000,
        30_000_000,
    ),
    (
        "hr_head",
        "Kadrlar bo'limi boshlig'i",
        "Начальник отдела кадров",
        "hr",
        "manager",
        14_000_000,
        18_000_000,
    ),
    (
        "hr_spec",
        "Kadrlar bo'yicha mutaxassis",
        "Специалист по кадрам",
        "hr",
        "specialist",
        7_000_000,
        10_000_000,
    ),
    (
        "chief_acc",
        "Bosh buxgalter",
        "Главный бухгалтер",
        "finance",
        "manager",
        15_000_000,
        20_000_000,
    ),
    ("accountant", "Buxgalter", "Бухгалтер", "finance", "specialist", 7_000_000, 11_000_000),
    (
        "it_head",
        "IT bo'limi boshlig'i",
        "Начальник отдела ИТ",
        "it",
        "manager",
        18_000_000,
        25_000_000,
    ),
    ("developer", "Dasturchi", "Программист", "dev", "specialist", 10_000_000, 20_000_000),
    (
        "sysadmin",
        "Tizim administratori",
        "Системный администратор",
        "support",
        "specialist",
        8_000_000,
        12_000_000,
    ),
    (
        "support",
        "Texnik yordam mutaxassisi",
        "Специалист техподдержки",
        "support",
        "technical",
        5_000_000,
        8_000_000,
    ),
    (
        "sales_head",
        "Savdo bo'limi boshlig'i",
        "Начальник отдела продаж",
        "sales",
        "manager",
        14_000_000,
        20_000_000,
    ),
    (
        "sales_manager",
        "Savdo menejeri",
        "Менеджер по продажам",
        "sales",
        "specialist",
        6_000_000,
        12_000_000,
    ),
    (
        "marketing_head",
        "Marketing bo'limi boshlig'i",
        "Начальник отдела маркетинга",
        "marketing",
        "manager",
        13_000_000,
        18_000_000,
    ),
    ("marketer", "Marketolog", "Маркетолог", "marketing", "specialist", 7_000_000, 11_000_000),
    ("logist", "Logist", "Логист", "logistics", "specialist", 6_000_000, 9_000_000),
    ("driver", "Haydovchi", "Водитель", "logistics", "worker", 4_500_000, 6_500_000),
    ("supply", "Ta'minotchi", "Снабженец", "admin", "specialist", 5_000_000, 8_000_000),
    ("cleaner", "Farrosh", "Уборщик", "admin", "worker", 3_000_000, 4_000_000),
)

MALE_NAMES = (
    "Aziz",
    "Bobur",
    "Jasur",
    "Sardor",
    "Otabek",
    "Rustam",
    "Sherzod",
    "Dilshod",
    "Akmal",
    "Farrux",
    "Javohir",
    "Ulug'bek",
    "Sanjar",
    "Islom",
    "Behzod",
    "Temur",
    "Anvar",
    "Murod",
    "Shoxrux",
    "Nodir",
    "Jamshid",
    "Doniyor",
    "Elyor",
    "Bekzod",
)
FEMALE_NAMES = (
    "Dilnoza",
    "Malika",
    "Nilufar",
    "Gulnora",
    "Madina",
    "Shahzoda",
    "Kamola",
    "Sevara",
    "Zarina",
    "Nodira",
    "Feruza",
    "Mohira",
    "Lola",
    "Dildora",
    "Sabina",
    "Yulduz",
)
LAST_NAMES = (
    "Karimov",
    "Toshmatov",
    "Rahimov",
    "Yusupov",
    "Abdullayev",
    "Ismoilov",
    "Qodirov",
    "Saidov",
    "Nazarov",
    "Ergashev",
    "Xolmatov",
    "Mirzayev",
    "Aliyev",
    "Sobirov",
    "Jo'rayev",
    "Hasanov",
    "Umarov",
    "Normatov",
    "Valiyev",
    "Tursunov",
    "Rasulov",
    "Sultonov",
    "Mahmudov",
    "Olimov",
)
REGIONS = (
    (
        "Toshkent shahri",
        ("Yunusobod tumani", "Chilonzor tumani", "Mirzo Ulug'bek tumani", "Yakkasaroy tumani"),
    ),
    ("Toshkent viloyati", ("Qibray tumani", "Zangiota tumani")),
    ("Samarqand viloyati", ("Samarqand shahri", "Urgut tumani")),
)
UNIVERSITIES = (
    ("Toshkent axborot texnologiyalari universiteti", "Dasturiy injiniring"),
    ("O'zbekiston Milliy universiteti", "Iqtisodiyot"),
    ("Toshkent davlat iqtisodiyot universiteti", "Buxgalteriya hisobi va audit"),
    ("Samarqand davlat universiteti", "Filologiya"),
    ("Westminster xalqaro universiteti", "Biznes boshqaruvi"),
    ("Inha universiteti", "Kompyuter injiniringi"),
)
