"""Xodim ma'lumotlaridagi tanlov qiymatlari va ularning uz/ru nomlari (Excel uchun)."""

from enum import StrEnum


class Gender(StrEnum):
    MALE = "male"
    FEMALE = "female"


class MaritalStatus(StrEnum):
    SINGLE = "single"
    MARRIED = "married"
    DIVORCED = "divorced"
    WIDOWED = "widowed"


class EducationLevel(StrEnum):
    SECONDARY = "secondary"  # o'rta
    VOCATIONAL = "vocational"  # o'rta maxsus
    INCOMPLETE_HIGHER = "incomplete_higher"  # tugallanmagan oliy
    BACHELOR = "bachelor"
    MASTER = "master"
    PHD = "phd"
    DOCTOR = "doctor"  # fan doktori (DSc)


class EmploymentType(StrEnum):
    FULL_TIME = "full_time"
    PART_TIME = "part_time"
    CONTRACT = "contract"  # fuqarolik-huquqiy shartnoma
    INTERNSHIP = "internship"
    REMOTE = "remote"


class EmploymentStatus(StrEnum):
    ACTIVE = "active"
    PROBATION = "probation"  # sinov muddati
    ON_LEAVE = "on_leave"  # ta'tilda
    MATERNITY_LEAVE = "maternity_leave"  # dekret ta'tili
    SUSPENDED = "suspended"
    DISMISSED = "dismissed"  # ishdan bo'shagan


class MilitaryStatus(StrEnum):
    SERVED = "served"
    NOT_SERVED = "not_served"
    EXEMPT = "exempt"
    RESERVE = "reserve"
    NOT_APPLICABLE = "not_applicable"


# Excel import/eksport uchun nomlar: qiymat -> (uz, ru)
ENUM_LABELS: dict[type[StrEnum], dict[str, tuple[str, str]]] = {
    Gender: {"male": ("Erkak", "Мужской"), "female": ("Ayol", "Женский")},
    MaritalStatus: {
        "single": ("Turmush qurmagan", "Не в браке"),
        "married": ("Turmush qurgan", "В браке"),
        "divorced": ("Ajrashgan", "В разводе"),
        "widowed": ("Beva", "Вдовец/вдова"),
    },
    EducationLevel: {
        "secondary": ("O'rta", "Среднее"),
        "vocational": ("O'rta maxsus", "Среднее специальное"),
        "incomplete_higher": ("Tugallanmagan oliy", "Неоконченное высшее"),
        "bachelor": ("Oliy (bakalavr)", "Высшее (бакалавр)"),
        "master": ("Oliy (magistr)", "Высшее (магистр)"),
        "phd": ("PhD", "PhD"),
        "doctor": ("Fan doktori (DSc)", "Доктор наук (DSc)"),
    },
    EmploymentType: {
        "full_time": ("To'liq stavka", "Полная занятость"),
        "part_time": ("Yarim stavka", "Частичная занятость"),
        "contract": ("Shartnoma asosida", "По договору"),
        "internship": ("Amaliyot", "Стажировка"),
        "remote": ("Masofaviy", "Удалённо"),
    },
    EmploymentStatus: {
        "active": ("Ishlamoqda", "Работает"),
        "probation": ("Sinov muddatida", "Испытательный срок"),
        "on_leave": ("Ta'tilda", "В отпуске"),
        "maternity_leave": ("Dekret ta'tilida", "В декретном отпуске"),
        "suspended": ("Vaqtincha to'xtatilgan", "Отстранён"),
        "dismissed": ("Ishdan bo'shagan", "Уволен"),
    },
    MilitaryStatus: {
        "served": ("Xizmat qilgan", "Служил"),
        "not_served": ("Xizmat qilmagan", "Не служил"),
        "exempt": ("Ozod etilgan", "Освобождён"),
        "reserve": ("Zaxirada", "В запасе"),
        "not_applicable": ("Tegishli emas", "Не применимо"),
    },
}


def enum_label(enum_cls: type[StrEnum], value: str | None, lang: str) -> str | None:
    """Enum qiymatining tildagi nomi."""
    if value is None:
        return None
    labels = ENUM_LABELS.get(enum_cls, {}).get(str(value))
    if not labels:
        return str(value)
    return labels[1] if lang == "ru" else labels[0]


def parse_enum(enum_cls: type[StrEnum], raw: str) -> str | None:
    """Excel'dagi matnni enum qiymatiga aylantiradi: kod, uz yoki ru nomi qabul qilinadi."""
    needle = raw.strip().lower()
    for value, (uz, ru) in ENUM_LABELS.get(enum_cls, {}).items():
        if needle in (value, uz.lower(), ru.lower()):
            return value
    return None
