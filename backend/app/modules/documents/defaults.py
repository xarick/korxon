"""Namuna shablonlar: tashkilot ularni qo'shib, o'ziga moslab tahrirlaydi.

Huquqiy maslahat emas — matnni tashkilot yuristi yoki kadrlar bo'limi ko'rib chiqishi kerak.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.documents.models import DocumentKind, DocumentTemplate

HIRE_ORDER = """# {{tashkilot}}

# BUYRUQ № {{raqam}}

{{sana}} || {{shahar}}

## Ishga qabul qilish to'g'risida

O'zbekiston Respublikasining Mehnat kodeksi va {{shartnoma_sanasi}} dagi {{shartnoma_raqami}}-sonli mehnat shartnomasiga asosan

**BUYURAMAN:**

1. {{xodim}} {{ishga_kirgan}} sanasidan boshlab {{bolim}} bo'limiga {{lavozim}} lavozimiga ishga qabul qilinsin.

2. Unga shtat jadvaliga muvofiq {{maosh}} miqdorida oylik ish haqi belgilansin.

3. Buyruq ijrosini nazorat qilish kadrlar bo'limi zimmasiga yuklatilsin.

Asos: xodimning arizasi, mehnat shartnomasi.


Rahbar || {{rahbar}}
"""

DISMISS_ORDER = """# {{tashkilot}}

# BUYRUQ № {{raqam}}

{{sana}} || {{shahar}}

## Mehnat shartnomasini bekor qilish to'g'risida

**BUYURAMAN:**

1. {{bolim}} bo'limi {{lavozim}} lavozimidagi xodimi {{xodim}} bilan tuzilgan mehnat shartnomasi {{boshagan}} sanasidan bekor qilinsin.

2. Bekor qilish asosi: {{asos}}.

3. Buxgalteriya xodim bilan yakuniy hisob-kitobni amalga oshirsin.


Rahbar || {{rahbar}}
"""

CONTRACT = """# MEHNAT SHARTNOMASI № {{raqam}}

{{sana}} || {{shahar}}

{{tashkilot}} (STIR {{stir}}) nomidan rahbar {{rahbar}} (keyingi o'rinlarda — Ish beruvchi) bir tomondan va fuqaro {{xodim}} (pasport {{pasport}}, JSHSHIR {{jshshir}}, keyingi o'rinlarda — Xodim) ikkinchi tomondan ushbu shartnomani tuzdilar.

## 1. Shartnoma predmeti

1.1. Xodim {{bolim}} bo'limiga {{lavozim}} lavozimiga ishga qabul qilinadi.

1.2. Ish boshlanadigan sana: {{ishga_kirgan}}.

1.3. Dastlabki sinov muddati: {{sinov_muddati}}.

## 2. Ish haqi va ish vaqti

2.1. Oylik ish haqi: {{maosh}}.

2.2. Ish vaqti va dam olish vaqti ichki mehnat tartibi qoidalari bilan belgilanadi.

## 3. Tomonlarning majburiyatlari

- Xodim mehnat vazifalarini halol va o'z vaqtida bajaradi, ichki tartibga rioya qiladi.
- Ish beruvchi mehnat sharoitini ta'minlaydi va ish haqini o'z vaqtida to'laydi.

## 4. Yakuniy qoidalar

4.1. Shartnoma ikki nusxada tuzildi, ikkalasi ham bir xil yuridik kuchga ega.

4.2. Nizolar O'zbekiston Respublikasi qonunchiligiga muvofiq hal qilinadi.


**Ish beruvchi** || **Xodim**
{{tashkilot}} || {{xodim}}
{{tashkilot_manzili}} || {{manzil}}
____________________ || ____________________
"""

REFERENCE = """# {{tashkilot}}

{{sana}} || № {{raqam}}

# MA'LUMOTNOMA

{{xodim}} haqiqatan ham {{ishga_kirgan}} sanasidan hozirgi vaqtgacha {{tashkilot}} {{bolim}} bo'limida {{lavozim}} lavozimida ishlaydi.

Ma'lumotnoma {{qayerga}} taqdim etish uchun berildi.


Rahbar || {{rahbar}}
"""

VACATION_ORDER = """# {{tashkilot}}

# BUYRUQ № {{raqam}}

{{sana}} || {{shahar}}

## Mehnat ta'tili berish to'g'risida

**BUYURAMAN:**

{{bolim}} bo'limi {{lavozim}} lavozimidagi xodimi {{xodim}}ga {{boshlanishi}} dan {{tugashi}} gacha {{kunlar}} ish kuni yillik mehnat ta'tili berilsin.

Asos: xodimning arizasi.


Rahbar || {{rahbar}}
"""

DEFAULTS = (
    ("Ishga qabul qilish buyrug'i", DocumentKind.ORDER, "K-", True, HIRE_ORDER),
    ("Ishdan bo'shatish buyrug'i", DocumentKind.ORDER, "K-", True, DISMISS_ORDER),
    ("Mehnat ta'tili buyrug'i", DocumentKind.ORDER, "T-", True, VACATION_ORDER),
    ("Mehnat shartnomasi", DocumentKind.CONTRACT, "MSH-", True, CONTRACT),
    ("Ish joyidan ma'lumotnoma", DocumentKind.REFERENCE, "M-", False, REFERENCE),
)


async def add_defaults(session: AsyncSession) -> int:
    """Shu nomli shablon bo'lmasa — qo'shadi. Nechtasi qo'shilgani qaytadi."""
    existing = set(await session.scalars(select(DocumentTemplate.name)))
    missing = [d for d in DEFAULTS if d[0] not in existing]
    session.add_all(
        DocumentTemplate(name=name, kind=kind, number_prefix=prefix, requires_ack=ack, body=body)
        for name, kind, prefix, ack, body in missing
    )
    await session.flush()
    return len(missing)
