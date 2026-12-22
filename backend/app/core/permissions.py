"""Ruxsatlar katalogi va tizim rollari (RBAC).

Foydalanuvchining amaldagi ruxsatlari = roli ∪ guruhlari ∪ shaxsiy «ruxsat» − shaxsiy «taqiq».
Rollar va guruhlar bazada saqlanadi va UI orqali tahrirlanadi (`app/modules/access`).
Bu yerdagi `DEFAULT_ROLE_PERMISSIONS` faqat tizim rollarining boshlang'ich qiymati.

Yangi modul qo'shilganda: `Perm` ga ruxsat, `PERMISSION_GROUPS` ga joyi va (kerak bo'lsa)
standart rollarga qo'shiladi; frontend'da `access.perms.<kod>` tarjimasi yoziladi.
"""

from enum import StrEnum


class Role(StrEnum):
    """Tizim rollari (o'chirib bo'lmaydi). Admin o'zi yangi rollar ham yarata oladi."""

    SUPER_ADMIN = "super_admin"
    ADMIN = "admin"
    DIRECTOR = "director"
    MANAGER = "manager"
    MODERATOR = "moderator"
    EMPLOYEE = "employee"


class Perm(StrEnum):
    """Tizimdagi ruxsatlar."""

    DASHBOARD_ORG = "dashboard.org"  # butun tashkilot statistikasi
    EMPLOYEES_READ_ALL = "employees.read_all"  # barcha xodimlarning to'liq ma'lumoti
    EMPLOYEES_READ_DEPARTMENT = "employees.read_department"  # o'z bo'limi xodimlari to'liq
    EMPLOYEES_WRITE = "employees.write"
    EMPLOYEES_DELETE = "employees.delete"
    EMPLOYEES_IMPORT = "employees.import"  # Excel import va eksport
    STRUCTURE_MANAGE = "structure.manage"  # filiallar, bo'limlar, lavozimlar
    TASKS_MANAGE_ALL = "tasks.manage_all"  # barcha vazifalarni ko'rish va tahrirlash
    ANNOUNCEMENTS_MANAGE = "announcements.manage"
    ASSESSMENTS_MANAGE = "assessments.manage"  # testlar yaratish, tayinlash, natijalar
    CANDIDATES_MANAGE = "candidates.manage"  # nomzodlar va ularning vaqtinchalik kirishi
    SURVEYS_MANAGE = "surveys.manage"
    REQUESTS_MANAGE = "requests.manage"  # barcha arizalar, HR bosqichida tasdiqlash
    REQUESTS_FINANCE = "requests.finance"  # xarajat va avans arizalarini tasdiqlash
    ASSETS_MANAGE = "assets.manage"  # aktivlar hisobi, berish va qaytarish
    BOOKINGS_MANAGE = "bookings.manage"  # xona/mashinalar ro'yxati, istalgan bronni bekor qilish
    ATTENDANCE_MANAGE = "attendance.manage"  # tabel tuzatish, ish kalendari va ish tartibi
    DOCUMENTS_MANAGE = "documents.manage"  # shablonlar, buyruq/shartnoma/ma'lumotnoma chiqarish
    ONBOARDING_MANAGE = "onboarding.manage"  # ishga kirish va bo'shash rejalari
    KNOWLEDGE_MANAGE = "knowledge.manage"  # bilimlar bazasi maqolalari
    HELPDESK_MANAGE = "helpdesk.manage"  # murojaat turlari, barcha murojaatlar
    COURSES_MANAGE = "courses.manage"  # kurslar yaratish, tayinlash, natijalar
    WAREHOUSE_MANAGE = "warehouse.manage"  # ombor: mahsulotlar, kirim va chiqim
    ORGANIZATION_MANAGE = "organization.manage"
    USERS_MANAGE = "users.manage"
    ACCESS_MANAGE = "access.manage"  # rollar, guruhlar, shaxsiy ruxsatlar
    AUDIT_READ = "audit.read"  # audit jurnalini ko'rish


ALL_PERMISSIONS: frozenset[str] = frozenset(p.value for p in Perm)

# UI'dagi ruxsatlar jadvali uchun: bo'lim → ruxsatlar (tartibi bilan)
PERMISSION_GROUPS: tuple[tuple[str, tuple[Perm, ...]], ...] = (
    ("dashboard", (Perm.DASHBOARD_ORG,)),
    (
        "employees",
        (
            Perm.EMPLOYEES_READ_ALL,
            Perm.EMPLOYEES_READ_DEPARTMENT,
            Perm.EMPLOYEES_WRITE,
            Perm.EMPLOYEES_DELETE,
            Perm.EMPLOYEES_IMPORT,
            Perm.STRUCTURE_MANAGE,
        ),
    ),
    ("tasks", (Perm.TASKS_MANAGE_ALL,)),
    ("announcements", (Perm.ANNOUNCEMENTS_MANAGE,)),
    ("assessments", (Perm.ASSESSMENTS_MANAGE, Perm.CANDIDATES_MANAGE)),
    ("surveys", (Perm.SURVEYS_MANAGE,)),
    ("requests", (Perm.REQUESTS_MANAGE, Perm.REQUESTS_FINANCE)),
    ("assets", (Perm.ASSETS_MANAGE,)),
    ("bookings", (Perm.BOOKINGS_MANAGE,)),
    ("attendance", (Perm.ATTENDANCE_MANAGE,)),
    ("documents", (Perm.DOCUMENTS_MANAGE,)),
    ("onboarding", (Perm.ONBOARDING_MANAGE,)),
    ("knowledge", (Perm.KNOWLEDGE_MANAGE,)),
    ("helpdesk", (Perm.HELPDESK_MANAGE,)),
    ("courses", (Perm.COURSES_MANAGE,)),
    ("warehouse", (Perm.WAREHOUSE_MANAGE,)),
    ("admin", (Perm.ORGANIZATION_MANAGE, Perm.USERS_MANAGE, Perm.ACCESS_MANAGE, Perm.AUDIT_READ)),
)

ROLE_NAMES: dict[Role, tuple[str, str]] = {
    Role.SUPER_ADMIN: ("Super admin", "Супер-админ"),
    Role.ADMIN: ("Administrator", "Администратор"),
    Role.DIRECTOR: ("Direktor", "Директор"),
    Role.MANAGER: ("Menejer", "Менеджер"),
    Role.MODERATOR: ("Moderator", "Модератор"),
    Role.EMPLOYEE: ("Xodim", "Сотрудник"),
}

DEFAULT_ROLE_PERMISSIONS: dict[Role, frozenset[Perm]] = {
    Role.SUPER_ADMIN: frozenset(Perm),
    Role.ADMIN: frozenset(Perm),
    Role.DIRECTOR: frozenset(
        {
            Perm.DASHBOARD_ORG,
            Perm.EMPLOYEES_READ_ALL,
            Perm.TASKS_MANAGE_ALL,
            Perm.ANNOUNCEMENTS_MANAGE,
            Perm.ASSESSMENTS_MANAGE,
            Perm.CANDIDATES_MANAGE,
            Perm.SURVEYS_MANAGE,
            Perm.REQUESTS_MANAGE,
            Perm.REQUESTS_FINANCE,
            Perm.DOCUMENTS_MANAGE,
            Perm.ONBOARDING_MANAGE,
            Perm.KNOWLEDGE_MANAGE,
            Perm.COURSES_MANAGE,
        }
    ),
    Role.MANAGER: frozenset({Perm.EMPLOYEES_READ_DEPARTMENT}),
    Role.MODERATOR: frozenset(
        {Perm.ANNOUNCEMENTS_MANAGE, Perm.SURVEYS_MANAGE, Perm.KNOWLEDGE_MANAGE}
    ),
    Role.EMPLOYEE: frozenset(),
}


def effective_permissions(
    role: str,
    role_perms: set[str] | frozenset[str],
    group_perms: set[str] | frozenset[str] = frozenset(),
    allow: set[str] | frozenset[str] = frozenset(),
    deny: set[str] | frozenset[str] = frozenset(),
) -> frozenset[str]:
    """Amaldagi ruxsatlar. Super admin hamma narsaga ega va unga taqiq qo'yib bo'lmaydi."""
    if role == Role.SUPER_ADMIN:
        return ALL_PERMISSIONS
    granted = set(role_perms) | set(group_perms) | set(allow)
    return frozenset(granted - set(deny)) & ALL_PERMISSIONS
