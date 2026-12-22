# Korxon

Tashkilotlar uchun open source ichki portal (intranet). Xodimlar, vazifalar, hujjatlar, mulk va ichki o'qitishni bitta tizimda boshqarish uchun.

## Loyiha haqida

Ko'p tashkilotlarda xodimlar ro'yxati Excel'da, vazifalar Telegram'da, arizalar qog'ozda, yo'riqnomalar esa turli papkalarda yuradi. Korxon bularning hammasini bitta joyga yig'adi. Tizimni har bir tashkilot o'z serverida bepul ishlatishi mumkin. Unga faqat kerakli modullarni yoqish kifoya.

## Imkoniyatlar

**Asosiy**
- **Xodimlar bazasi:** xodimlar, bo'limlar va lavozimlar
- **Dashboard:** har bir rol o'ziga kerakli statistikani ko'radi
- **Vazifalar:** Kanban doska, muddatlar, izohlar
- **E'lonlar:** bo'lim yoki rolga mo'ljallangan xabarlar
- **Hujjatlar:** buyruq, shartnoma va ma'lumotnomalar, tanishuv bilan
- **Helpdesk:** IT va xo'jalik bo'limlariga murojaat
- **Aktivlar va inventar:** kompyuter, jihoz va mebel hisobi, QR kod bilan
- **Arizalar:** ta'til, xarajat va boshqa so'rovlarni yuborish va tasdiqlash

**Qo'shimcha**
- **Onlayn testlar:** xodimlar bilimini tekshirish
- **Mahsulotlar va QR:** ombor, kirim va chiqim
- **Bron qilish:** xona, jihoz va mashinalar
- **So'rovnomalar va ovoz berish:** anonim yoki ochiq

**O'qitish**
- **Ichki kurslar:** darslar, progress, sertifikat
- **Bilimlar bazasi:** yo'riqnoma va qoidalar, qidiruv bilan
- **Onboarding:** yangi xodim uchun bosqichma-bosqich reja

**Butun tizim bo'ylab**
- Bildirishnomalar, audit log, tashkilot sozlamalari
- Har bir modulni yoqish yoki o'chirish mumkin

## Rollar

Super admin, admin, direktor, menejer, moderator, xodim — tizim rollari. Admin o'zi yangi rollar yaratadi, ruxsatlarni matritsa orqali sozlaydi, xodimlarni guruhlarga qo'shadi va har bir xodimga alohida ruxsat yoki taqiq beradi (RBAC: rol + guruhlar + shaxsiy ruxsat − taqiq).

## Texnologiyalar

| Qism | Texnologiya |
|---|---|
| Frontend | React, TypeScript, Vite, Tailwind CSS |
| Backend | FastAPI (Python), uv |
| Ma'lumotlar bazasi | PostgreSQL |
| Bildirishnomalar | Portal, Telegram bot (aiogram), email (SMTP) |
| Tillar | O'zbek, rus |
| Ishga tushirish | Docker Compose, nginx |

Arxitektura: **modulli monolit.** Backend bitta ilova, lekin har bir modul o'z alohida qismida yoziladi.

## Reja

1. **Poydevor** ✅ tayyor
   - Loyiha skeleti, Makefile (lokal — Docker'siz), Docker Compose (production)
   - Kirish tizimi (JWT + refresh cookie), 6 ta rol, RBAC
   - Xodimlar bazasi, tuzilma (filial, bo'lim, lavozim), tashkilot sozlamalari
   - Excel import/eksport (shablon, avval tekshirish)
   - Bildirishnomalar: portal ichida va Telegram bot orqali
   - Ikki til: o'zbek va rus
   - PWA (telefonga o'rnatish), demo rejim
2. **Asosiy modullar** ✅ tayyor
   - Vazifalar ✅ Kanban doska (sudrab ko'chirish), loyihalar, muddat va muhimlik, checklist, takroriy vazifalar, kuzatuvchilar, izohlar, bildirishnomalar
   - E'lonlar ✅ auditoriya (bo'lim, rol, guruh, xodim), muhim/qadalgan, muddat, kim o'qimagani
   - RBAC ✅ tahrirlanadigan rollar, guruhlar, shaxsiy ruxsat/taqiq, ruxsatlar matritsasi
   - Dashboard ✅ shaxsiy vidjetlar (vazifalarim, e'lonlar, kutayotgan testlar) + tashkilot ko'rsatkichlari, menyuda raqamlar, Ctrl+K qidiruv
   - Arizalar ✅ ta'til, kasallik, safar, xarajat, avans; tasdiqlash zanjiri, o'rinbosar, Telegram'dan tasdiqlash, bekor qilish, ta'til qoldig'i (shaxsiy norma, ko'chirilgan kunlar) va kalendari
   - Aktivlar va inventar ✅ kimda/qachondan/holati, tarix, QR yorliqlar, ishdan bo'shaganlardagi jihozlar
   - Tizim bo'ylab ✅ audit jurnali, biriktirilgan fayllar, email bildirishnomalar, zaxira nusxa (kunlik avtomatik), kunlik eslatmalar
   - Xavfsizlik ✅ ikki bosqichli kirish, parolni tiklash, faol qurilmalar, ishdan bo'shaganda hisobning yopilishi
3. **Qo'shimcha modullar** ✅ tayyor
   - Testlar ✅ xodimlar va nomzodlar uchun: tanlov va ochiq savollar, vaqt chegarasi, avtomatik va qo'lda baholash
   - Nomzodlar ✅ vakansiyalar, suhbatlar, ishga olish; vaqtinchalik login-parol, alohida kirish (`/exam`), natijani faqat HR ko'radi
   - So'rovnomalar ✅ anonim yoki ismli, 4 xil savol, natijalar grafigi
   - Bron qilish ✅ xona, mashina va jihozlar, kunlik jadval, to'qnashuvni tekshirish
   - Davomat va ish kalendari ✅ sayt va Telegram'dan belgilash, tabel va Excel eksport, bayramlar, ta'tilni bayramsiz hisoblash
   - Mahsulotlar (ombor) ✅ kirim, chiqim, ko'chirish, tuzatish, kam qolganda ogohlantirish, Excel, QR yorliqlar
   - Hujjatlar ✅ shablonlar (matn yoki Word), Word/PDF, avtomatik raqam, «Tanishdim» va tanishuv varaqasi
   - Helpdesk ✅ bo'limlar bo'yicha navbat, ijrochi, muddat, ichki izoh, baho
   - Modullarni yoqish/o'chirish ✅ menyu, API, bot va eslatmalarda
4. **O'qitish** ✅ tayyor
   - Kurslar ✅ darslar, progress, yakuniy test, sertifikat (QR orqali tekshirish)
   - Bilimlar bazasi ✅ Markdown, qidiruv, versiyalar
   - Onboarding va offboarding ✅ reja, mas'ullar, aktivlarni qaytarish, hisobni yopish
5. **Kelajakda:** AI yordamchi (bilimlar bazasi bo'yicha savol-javob), mobil versiya

## Litsenziya

[AGPL-3.0](LICENSE)
