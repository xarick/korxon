"""Yoqib-o'chiriladigan modullar.

Asosiy qism (xodimlar, tuzilma, foydalanuvchilar, ruxsatlar, audit, bildirishnomalar) har doim
ishlaydi. Qolganini har bir tashkilot o'ziga kerakligicha qoldiradi: o'chirilgan modulning
API si yopiladi va u menyuda ko'rinmaydi, ma'lumotlari esa saqlanib qoladi.
"""

from enum import StrEnum


class Module(StrEnum):
    TASKS = "tasks"
    REQUESTS = "requests"
    ATTENDANCE = "attendance"
    BOOKINGS = "bookings"
    ANNOUNCEMENTS = "announcements"
    DOCUMENTS = "documents"
    KNOWLEDGE = "knowledge"
    HELPDESK = "helpdesk"
    ASSESSMENTS = "assessments"
    COURSES = "courses"
    SURVEYS = "surveys"
    CANDIDATES = "candidates"
    ONBOARDING = "onboarding"
    ASSETS = "assets"
    WAREHOUSE = "warehouse"


# Modul → u ishlashi uchun kerak bo'lgan modullar (kurs yakunidagi test, nomzodlar testi)
REQUIRES: dict[Module, tuple[Module, ...]] = {
    Module.COURSES: (Module.ASSESSMENTS,),
    Module.CANDIDATES: (Module.ASSESSMENTS,),
}
