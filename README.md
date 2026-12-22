# Korxon

Tashkilotlar uchun open source ichki portal (intranet): xodimlar bazasi, tashkilot tuzilmasi, bildirishnomalar va boshqa modullar bitta tizimda. Har bir tashkilot uni o'z serverida bepul ishlatishi mumkin.

> Loyiha faol ishlab chiqilmoqda. Yo'l xaritasi: [PLAN.md](PLAN.md).

## Hozir nimalar bor

- **Kirish tizimi:** JWT (access + httpOnly refresh cookie), ikki bosqichli kirish (TOTP), parolni email yoki Telegram orqali tiklash, faol qurilmalar ro'yxati
- **RBAC:** tahrirlanadigan rollar, guruhlar, har bir xodimga shaxsiy ruxsat/taqiq, ruxsatlar matritsasi
- **Xodimlar bazasi:** to'liq shaxsiy karta (pasport, shartnoma, ta'lim, bank va h.k.), qidiruv va filtrlar
- **Excel import/eksport:** shablon, avval tekshirish (dry run), mavjud xodimlarni yangilash
- **Tuzilma:** filiallar, ichma-ich bo'limlar, lavozimlar
- **Vazifalar:** Kanban doska, loyihalar, muddat, muhimlik, checklist, takroriy vazifalar, kuzatuvchilar, izohlar
- **E'lonlar:** kimga mo'ljallanganini tanlash (bo'lim, rol, guruh, xodim), kim o'qimaganini ko'rish
- **Testlar:** xodimlar va ishga nomzodlar uchun; vaqt chegarasi, avtomatik va qo'lda baholash
- **Nomzodlar:** vakansiyalar, vaqtinchalik login-parol bilan alohida test sahifasi (`/exam`), suhbatlar va xulosalar, ishga olishda xodim kartasini yaratish
- **So'rovnomalar:** anonim yoki ismli, natijalar grafiklarda
- **Arizalar:** ta'til, kasallik, xizmat safari, xarajat va avans; tasdiqlash zanjiri (rahbar → HR yoki moliya), Telegram'dan tasdiqlash, o'rinbosar, tasdiqlangan arizani bekor qilish, ta'til qoldig'i (shaxsiy norma, o'tgan yildan qolgani) va bo'lim ta'til kalendari
- **Aktivlar:** kompyuter, jihoz, mebel va transport hisobi: kimda, qachondan, qanday holatda; QR yorliqlar (chop etish/PDF), ishdan bo'shaganlardagi qaytarilmagan jihozlar
- **Bron qilish:** majlis xonalari, mashinalar va jihozlar uchun kunlik jadval, vaqt to'qnashuvini tekshirish
- **Davomat:** saytdan yoki Telegram'dan (/in, /out) kelish-ketishni belgilash, ofis tarmog'i bo'yicha cheklov, bugungi holat, oylik tabel (Excel), HR tuzatishlari
- **Ish kalendari:** 5/2 yoki 6/1 ish haftasi, bayramlar va ko'chirilgan kunlar; ta'til kunlariga bayramlar kirmaydi
- **Hujjatlar:** buyruq, shartnoma, ma'lumotnoma shablonlari (portal matni yoki o'z Word blankangiz), Word va PDF, avtomatik raqam, «Tanishdim» va tanishuv varaqasi
- **Onboarding va offboarding:** bosqichma-bosqich reja, mas'ul va muddatlar, aktivlarni qaytarish, hisobni yopish, kurs tayinlash
- **Bilimlar bazasi:** Markdown maqolalar, qidiruv, versiyalar tarixi va tiklash, kimga ko'rinishini tanlash
- **Helpdesk:** IT, xo'jalik va boshqa bo'limlarga murojaat, navbat, ijrochi, muddat, ichki izoh, baho
- **Kurslar:** darslar (matn, video, fayl), progress, yakuniy test, QR kodli sertifikat
- **Ombor:** mahsulotlar, kirim, chiqim, ko'chirish, tuzatish, kam qolganda ogohlantirish, Excel, QR yorliqlar
- **Modullarni yoqish/o'chirish:** keraksiz modul menyudan va API'dan yo'qoladi, ma'lumoti saqlanadi
- **Biriktirilgan fayllar:** vazifa, e'lon, ariza, hujjat, maqola, murojaat va darslarga
- **Audit jurnali:** kim, qachon, qaysi IP'dan nimani o'zgartirgani (shaxsiy ma'lumot qiymatlari yashirilgan)
- **Zaxira nusxa:** `make backup` / `make restore`, Docker'da kunlik avtomatik
- **Dashboard:** shaxsiy vidjetlar va tashkilot ko'rsatkichlari, Ctrl+K tezkor qidiruv
- **Bildirishnomalar:** portal ichida, Telegram bot va email (SMTP) orqali
- **Avtomatik eslatmalar:** vazifa muddati, kutayotgan arizalar, shartnoma, sinov muddati va pasport tugashi, testlar, suhbatlar, tug'ilgan kunlar
- **Ikki til:** o'zbek va rus
- **PWA:** telefonga ilova sifatida o'rnatish mumkin
- **Demo rejim:** login sahifasida tayyor demo akkauntlar

## Lokal ishga tushirish (Docker'siz)

Kerak: [uv](https://docs.astral.sh/uv/), Node.js 22+, PostgreSQL 15+ (kompyuterda o'rnatilgan).

```bash
git clone <repo-url> korxon && cd korxon
make setup   # .env, paketlar, baza yaratish, migratsiya, super admin
make demo    # ixtiyoriy: demo tashkilot, xodimlar, e'lonlar, testlar (bazani tozalaydi!)
make dev     # backend :8000 + frontend :5173
```

- Portal: <http://localhost:5173> — kirish: `.env` dagi `ADMIN_EMAIL` / `ADMIN_PASSWORD` (standart `admin@korxon.local` / `admin12345`)
- Nomzodlar uchun test sahifasi: <http://localhost:5173/exam/login>
- API hujjatlari: <http://localhost:8000/api/docs>

`make setup` ichidagi `make db-create` PostgreSQL'ning `postgres` superuser paroli bilan `.env` dagi foydalanuvchi va bazani yaratadi. Agar `postgres` parolsiz (peer auth) bo'lsa, buni qo'lda qiling:

```bash
sudo -u postgres psql -c "CREATE ROLE korxon LOGIN CREATEDB PASSWORD 'korxon'"
sudo -u postgres createdb -O korxon korxon
make migrate seed
```

`CREATEDB` testlar uchun kerak: `make test` alohida `korxon_test` bazasini o'zi yaratadi.

### Demo akkauntlar

Parol hammasida bir xil: `demo12345`

| Rol | Login |
|---|---|
| Super admin | `superadmin@korxon.example.com` |
| Admin | `admin@korxon.example.com` |
| Direktor | `director@korxon.example.com` |
| Menejer | `manager@korxon.example.com` |
| Moderator | `moderator@korxon.example.com` |
| Xodim | `xodim@korxon.example.com` |

### Asosiy buyruqlar

| Buyruq | Nima qiladi |
|---|---|
| `make help` | Barcha buyruqlar ro'yxati |
| `make setup` | Birinchi sozlash (Docker'siz) |
| `make dev` | Backend va frontend'ni birga ishga tushirish |
| `make db-create` | Lokal PostgreSQL'da foydalanuvchi va baza yaratish |
| `make seed` | Tizim rollari va birinchi super admin |
| `make migrate` | Migratsiyalarni qo'llash |
| `make migration m="..."` | Yangi migratsiya yaratish |
| `make demo` | Bazani tozalab, demo ma'lumotni boshidan yaratish (production'da ishlamaydi) |
| `make superadmin` | Super admin yaratish |
| `make bot` | Telegram botni ishga tushirish |
| `make backup` | Baza va biriktirilgan fayllar zaxirasi → `backups/korxon-<vaqt>.tar` (`pg_dump` kerak) |
| `make restore f=backups/<fayl>.tar` | Zaxiradan tiklash (avval hozirgi holat ham saqlanadi) |
| `make check` | Lint, typecheck va testlar |
| `make up` / `make down` / `make logs` | Production: Docker'da ishlatish |
| `make docker-backup` / `make docker-restore f=...` | Production: zaxira nusxa olish va tiklash |

## Production (Docker)

Serverda Docker va Docker Compose kerak.

```bash
cp .env.example .env   # va quyidagilarni o'zgartiring
make up                # migratsiya va seed avtomatik, http://<server>:8080
```

`.env` da: `ENVIRONMENT=production`, `DEMO_MODE=false`, yangi `SECRET_KEY`, haqiqiy `PUBLIC_URL` va `CORS_ORIGINS`, kuchli `POSTGRES_PASSWORD` va `ADMIN_PASSWORD`, HTTPS bo'lsa `COOKIE_SECURE=true`. Baza konteyneri tashqariga ochilmaydi.

### Zaxira nusxa

`backup` konteyneri har kuni `BACKUP_TIME` da (standart 03:00, `TZ` bo'yicha) bazani va biriktirilgan fayllarni `backups/korxon-<vaqt>.tar` ga saqlaydi va `BACKUP_KEEP_DAYS` kundan (standart 14) eski nusxalarni o'chiradi. Qo'lda nusxa olish: `make docker-backup`.

Tiklash: `make docker-restore f=backups/korxon-....tar`. Backend to'xtatiladi, avval hozirgi holat `...-before-restore.tar` ga saqlanadi. Keyin baza bitta tranzaksiyada almashtiriladi: biror qadam xato bersa, hech narsa o'zgarmaydi. Arxiv formati lokal `make backup` bilan bir xil.

`backups/` papkasini muntazam boshqa joyga ham ko'chiring (boshqa server, bulut): server diski ishdan chiqsa, unda turgan nusxalar ham yo'qoladi.

## Sozlamalar

Hammasi `.env` faylida ([.env.example](.env.example) da izohlari bilan). Eng muhimlari:

| O'zgaruvchi | Izoh |
|---|---|
| `SECRET_KEY` | Production'da albatta o'zgartiring: `openssl rand -hex 32` |
| `ENVIRONMENT` | `production` bo'lsa, standart `SECRET_KEY` va `ADMIN_PASSWORD` bilan ishga tushmaydi |
| `DATABASE_URL` | Lokal PostgreSQL manzili (Docker'da avtomatik almashtiriladi) |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | `make seed` yaratadigan birinchi super admin |
| `DEMO_MODE` | `true` — login sahifasida demo akkauntlar ko'rinadi |
| `PUBLIC_URL` | Portal manzili (Telegram havolalari, sertifikat va aktiv QR kodlari uchun). Docker'da: `http://localhost:8080` |
| `COOKIE_SECURE` | HTTPS orqali ishlaganda `true` |
| `APP_PORT` | Docker'da portal porti (standart `8080`) |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_BOT_USERNAME` | Ixtiyoriy. Bo'sh bo'lsa bot ishga tushmaydi |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_SECURITY`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | Ixtiyoriy. Bildirishnomalarni emailga ham yuborish. Foydalanuvchi profilda o'chirib qo'yishi mumkin |
| `STORAGE_DIR`, `UPLOAD_MAX_FILE_MB` | Biriktirilgan fayllar papkasi va bitta fayl hajmi (standart 15 MB) |
| `BACKUP_TIME`, `BACKUP_KEEP_DAYS`, `TZ` | Docker'dagi kunlik zaxira vaqti va necha kun saqlanishi |

### Telegram bot

1. [@BotFather](https://t.me/BotFather) orqali bot yarating, token va username'ni `.env` ga yozing.
2. `make bot` (lokal) yoki `make up` (Docker'da bot avtomatik ishlaydi).
3. Foydalanuvchi portalda **Profil → Telegram → Ulash** ni bosadi va botga o'tadi.
4. Botda: arizalarni tasdiqlash/rad etish tugmalari, `/in` va `/out` — ishga kelish va ketishni belgilash.

## Tuzilishi

```
backend/            FastAPI, SQLAlchemy (async), Alembic
  app/core/         sozlamalar, xavfsizlik, ruxsatlar, i18n
  app/modules/      har bir modul alohida: models, schemas, service, router
  app/bot/          Telegram bot
  migrations/       Alembic migratsiyalari
  tests/            pytest
frontend/           React, TypeScript, Vite, Tailwind CSS
  src/pages/        sahifalar
  src/api/          API so'rovlari (TanStack Query)
  src/i18n/         uz/ru tarjimalar
docker-compose.yml  production: db + backend + bot + frontend (nginx)
```

Arxitektura: **modulli monolit**. Yangi modul `backend/app/modules/<nom>/` papkasida yoziladi va `app/main.py` dagi `MODULE_ROUTERS` ro'yxatiga qo'shiladi (yoqib-o'chiriladigan bo'lishi uchun `app/core/modules.py` ga ham).

## Litsenziya

[AGPL-3.0](LICENSE). Tizimni o'zgartirib, tarmoq orqali boshqalarga xizmat sifatida taqdim etsangiz, o'zgartirilgan manba kodini ham ochiq qilishingiz kerak.
