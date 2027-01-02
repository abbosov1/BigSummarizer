# Loyiha yangiliklari

## 2027-01-02 · Baholash natijasini qayta yozmasdan takrorlash

Model adapteri saqlangan bo‘lsa ham, baholashda uchta fayldan biri yozilib, keyingisi disk to‘lgani sababli yozilmasa, eski `--output` qayta urinishni bloklar edi. Joriy CLI’da ixtiyoriy `--evaluation-output artifacts/mt5-eval-01` mavjud: adapter va tajriba metama’lumoti avvalgi `--output` da qoladi, baholash alohida yangi katalogga yoziladi. Fayllar ustiga yozilmaydi, uchalasi muvaffaqiyatli yopilgach `EVALUATION_COMPLETE` belgisi yaratiladi. Belgisiz katalogni to‘liq natija deb qabul qilmang; uni saqlab, o‘sha adapter bilan yangi `--evaluation-output` tanlang. Eski parametr va natija nomlari o‘zgarmadi; bu atomar nashr yoki elektr uzilishiga chidamlilik kafolati emas. CPU vaqtinchalik fayllarida disk/yozish xatosi, to‘liq qayta urinish, mavjud qo‘l bilan tekshirilgan ma’lumot saqlanishi, katalog to‘qnashuvi va sun’iy evaluator sinovlari o‘tdi. GPU treningi, model aniqligi yoki demo o‘zgarishi yo‘q; tarixiy notebooklar o‘zgarmadi, mahalliy HTML nashri kutilmoqda.

## 2026-12-31 · Fikrni tekshirishda manbadagi ibora doirasi

`Registration closes on 14 February.` fikri `Draft date under review: registration closes on 14 February.` satrida faqat ibora sifatida uchraydi; `Registration closes on 14 February?` esa savol, tasdiq emas. Alohida satr matni mos kelishi ham fikrning haqiqatini bildirmaydi. To‘liq satr ustuvor, mos ibora/savol ham asl matni va havolasi bilan ko‘rsatiladi. Bog‘liq raqam va inkor farqi alohida dalil bilan saqlanadi. Sarlavha va 650 belgida majburan bo‘lingan jumla qismlari to‘liq fikr sifatida baholanmaydi; shu blokdagi boshqa to‘liq jumla o‘z holatini saqlaydi. Bu qoidaviy matn tekshiruvi, semantik yoki tashqi fakt tekshiruvi emas. Qo‘shni satr yoki sarlavhadagi cheklovlar ma’nosini avtomatik tasdiqlamaydi. Node sinovlari UZ/RU/EN misollari, iqtibos belgilari, sahifa va qarama-qarshi dalillarni tekshiradi; mavjud Chromium sinovida haqiqiy `Fikrni tekshirish` tugmasi va fayl yuklash yo‘li uchun yangi fixture’lar qo‘shildi. Model vaznlari, xulosa, tarjima va oddiy savol-javob o‘zgarmadi. Lokal kompyuterdagi HTML yangilanishi bajarilmagan.

## 2026-12-28 · Brauzer DOCX jadval satrlarida dalilni saqlash

Oddiy DOCX jadvalining kataklari avval alohida parcha bo‘lib qolgan. Masalan, `Deadline` va `10 January` yoki `Capacity` va `30 seats` bir satrli dalil sifatida saqlanadi. Faqat Word'da bevosita belgilangan, takrorlanmagan va bo‘sh bo‘lmagan ustun sarlavhalari bo‘lsa, `Event = Workshop · Register by = 10 January · Starts = 15 January` kabi asl qiymatlar bilan yorliqlangan to‘liq satr qaytariladi; ro‘yxatdan o‘tish va boshlanish savollari shu bir xil to‘liq satrni ko‘rsatadi (alohida sana yaratmaydi). Belgilanmagan yoki noaniq sarlavhadan ustun ma’nosi taxmin qilinmaydi; birlashtirilgan, ichki yoki kataklari notekis murakkab jadvallar eski paragraf ajratish usulida qoladi. Javobsiz ikki joylashuv savoli dalilsiz qoladi. `python tests/browser_docx_evidence.py` real Chromium yordamida generatsiya qilingan hujjatlar, brauzer savol-javobi va CSV/XLSX/paragraf nazoratlarini tekshiradi. Model, reyting, OCR, PDF yoki XLSX/CSV ajratish kodi o‘zgarmagan. Bu alohida sintetik regressiya, umumiy xulosa aniqligi yoki neyron model sifati o‘lchovi emas.

## 2026-12-28 · Mahalliy DOCX jadvallaridagi faktlarni saqlash

Mahalliy API DOCX yuklaganda jadval satrlari paragraf bilan bir tartibda o‘qiladi. Hujjatdagi `Deadline`, `10 January`, `Capacity`, `30 seats`, `Deposit`, `−5%` qiymatlari eski parserda jadvaldan umuman chiqmagan; yangi parser barcha uchta qiymatni saqlaydi. Kataklar `|` bilan ko‘rinish uchun ajratiladi, bo‘sh katak bo‘sh qoladi; birlashtirilgan katakning matni qayta ko‘paytirilmaydi. Oddiy paragraflar, sarlavhalar va virtual sahifalar avvalgidek. `python -m unittest discover -s tests -p test_docx_tables.py` sinovi generatsiya qilingan hujjatlarda ishlaydi. Bu faqat yuqori darajadagi jadvallarning literal matn ajratilishi; ichki/nested jadvallar va qo‘shma kataklar maketini yoki jadval munosabatini semantik tushunishni kafolatlamaydi. Model, veb-demo va baholash natijalari o‘zgarmadi.

## 2026-12-26 · Dalilda ishora, foiz va inkorni tekshirish

Fikrni tekshirishda manba `Harorat −5 °C` bo‘lsa, `5 °C` uchun raqam farqi chiqadi. Foiz va oddiy son farqlanadi. Tarjimada `5 foiz`, `5 процентов` va `5%` mos keladi. Iqtibosda `ot` va `o‘t` farqlanadi.

Tekshirish uchun `node --test tests/test_web_summary.mjs && node benchmarks/web_eval.mjs` buyrug‘ini bajaring. Bu qoidalar barcha o‘lchov birliklari, inkor doirasi yoki gapning mantiqiy to‘g‘riligini aniqlamaydi. Asl parchani tekshiring.

## 2026-12-23 · Hujjat tuzilishi, xulosa va dalil

BigSummarizer’ning mustaqil web ilovasida PDF satrlari va ustunlari koordinata bo‘yicha yig‘iladi. Menyu, port, Git yozuvlari va takroriy satrlar filtrlanadi. Takrorlanuvchi boblar uchun umumiy mavzu tavsifi va sahifalar ro‘yxati chiqadi. Qisqa, o‘rtacha, batafsil va professional rejimlar mavjud. Savol-javob oxirgi 20 savolni saqlaydi. Fikrni tekshirish, dalillar atrofini ko‘rish, aniq ibora qidirish va TXT hisobot qo‘shildi.

Namuna uchun `./start-web.sh` orqali saytni oching. “Kitobni qaytarish muddati necha kun?” deb so‘rang. Hujjatdan 14 kun topiladi. “Kitobni qaytarish muddati 20 kun” fikrini tekshirsangiz, sonlar orasidagi farq ko‘rsatiladi. `node --test tests/test_web_summary.mjs` bilan 17 sinovni, `node benchmarks/web_eval.mjs` bilan olti matnli sinovni takrorlash mumkin.

Sinovda ikki PDF, oltita faylli to‘plam, bo‘sh ustunli jadval va inglizcha OCR tekshirildi. O‘zbekcha XQuAD to‘plamidagi 1 190 savoldan 801 tasida birinchi natija to‘g‘ri sahifadan, 420 tasida shu parchada kutilgan javob matni ham bor edi. Sinov tartibi WEB.md faylida.

Yangi model o‘qitilmadi. Ixtiyoriy DistilBART inglizcha matnni umumlashtiradi. NLLB o‘zbek, rus va ingliz tillari o‘rtasida tarjima qiladi. Ikkalasi uchun birinchi yuklash taxminan 1,28 GB. NLLB notijorat namoyish uchun ishlatiladi. E5 alohida tanlanadi. Generativ natija va tarjima xato qilishi mumkin. Raqam va ma’no mosligi tekshiruvi shubhali bo‘lsa, asl parcha saqlanadi. Har PDF uchun dastlabki 40 sahifa va to‘plamga jami 180 000 belgi chegarasi bor.

## 2026-12-22 · Amaliy sinov

Hujjat yuklang. “Hujjat ichidan aniq iborani topish” bo‘limida fayl va iborani tanlang. Har bir mos parcha uchun hujjat nomi va sahifasi ko‘rinadi.

Brauzerda 320, 390 va 1 300 px kengliklarda sinov o‘tdi. Model qayta o‘qitilmadi.
