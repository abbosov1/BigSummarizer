# BigSummarizer · web

[Online demo](https://abbosov-bigsummarizer.static.hf.space/) · [ML Studio](https://abbosov-ml-portfolio.static.hf.space/lab.html#documents) · [GitHub](https://github.com/abbosov1/BigSummarizer)

## Ishga tushirish

Repo ildizida Python 3.11+ va curl bilan ishga tushiring.

```bash
./start-web.sh --prepare
./start-web.sh
```

Brauzerda [lokal ilovani](http://127.0.0.1:8914/) oching. Boshqa port uchun `PORT=9000 ./start-web.sh`, Windows’da `python serve_web.py` ishlaydi. Ctrl+C serverni to‘xtatadi. `--prepare` [ro‘yxatdagi](web-assets.json) fayllarni olib, SHA-256 qiymatlarini tekshiradi. Generativ model va tarjima og‘irliklarini brauzer alohida oladi. Ular birinchi ishga tushirishda internet talab qiladi.

## Hujjat bilan ishlash

1. PDF, DOCX, XLSX, TXT, MD, CSV yoki rasm tanlang. Oltitagacha faylni birga ochish mumkin. Skan tili faylni tanlashdan oldin belgilanadi. Har fayl 15 MiB, har PDF dastlabki 40 sahifa, butun to‘plam 180 000 belgigacha. Matn kiritish oynasi 80 000 belgigacha qabul qiladi.
2. **Qisqa** asosiy parchalarni beradi. **O‘rtacha** ko‘proq bo‘limni ko‘rsatadi. **Batafsil** 22 tagacha parcha tanlaydi. **Professional** natija, xavf va tavsiyalarni alohida belgilaydi. To‘plamdagi har bir mazmunli faylga joy ajratiladi.
3. **Asl matndan izlash** orqali aniq iborani toping. Hujjat nomini bosing va iqtibosni atrofi bilan o‘qing. PDF’da sahifa, XLSX’da varaq raqami ko‘rsatiladi. DOCX va oddiy matn bitta mantiqiy sahifa sifatida o‘qiladi. Jadval satrlari va ustun nomlari tekislab yoziladi.
4. Namunada “Kitobni qaytarish muddati necha kun?” deb so‘rang. “Kitobni qaytarish muddati 20 kun” jumlasini **Fikrni tekshirish** orqali solishtiring. Manbada 14 kun yozilgan. Alohida satrdagi matn mosligi, uzunroq parchadagi ibora yoki savol shaklidagi manba alohida ko‘rsatiladi. Sarlavha va majburan bo‘lingan uzun jumla parchasi alohida tasdiq sifatida talqin qilinmaydi. Bog‘liq parchadagi raqam yoki inkor farqi ham iqtibosi bilan ko‘rsatiladi. Matn mosligi fikrning haqiqatini yoki ma’nosini tasdiqlamaydi; tizim faktni tashqi manbalardan tekshirmaydi.
5. Oxirgi 20 ta savol, javob, tanlangan xulosa va dalillarni **Hisobot · TXT** orqali saqlang. Yangi hujjat tanlanganda tarix tozalanadi.

## Modellar va cheklovlar

PDF maketi harflar koordinatasi, satrlar masofasi va shrift balandligi bo‘yicha tiklanadi. Menyu, takroriy satr, Git va lokal manzil shovqini xulosadan chiqariladi. Bo‘limlar bo‘yicha nomzodlar ajratiladi va fayllar, mavzular hamda takrorlar hisobga olinib umumiy xulosa tuziladi. O‘xshash tuzilgan o‘zbekcha boblar uchun qisqa mavzu tavsifi ham chiqadi. Noodatiy maket, ko‘p ustunli jadval va OCR xato qilishi mumkin.

Oddiy savol-javob so‘z va yaqin kontekst asosida iqtibos topadi. Ixtiyoriy E5 modeli (~150 MB) dastlabki 24 nomzodni qayta tartiblaydi. Oldingi savol mavzusi ayrim qisqa davomiy savollarga yordam beradi. Javob topilmaganda savolni hujjatdagi atamalar bilan takrorlang.

**AI bilan xulosa yozish** inglizcha DistilBART (~365 MB) orqali tanlangan dalillarni bo‘limlar kesimida qayta yozadi. O‘zbekcha va ruscha matn uchun NLLB (~915 MB) oraliq tarjimani bajaradi. Natija tilini o‘zgartirib, **Tarjima qilish** orqali faqat tarjimani ham olish mumkin. Ko‘p tilli bir nechta hujjatda savolni asl tilida berish tavsiya qilinadi. O‘zbekcha tarjima lotin yozuviga moslangan. Tillarni avtomatik aniqlash adashsa, sozlamada hujjat tilini belgilang.

Modellar brauzerda ishlaydi. Birinchi yuklash va hisoblash bir necha daqiqa olishi mumkin. Yuklash bekor qilinsa, xato chiqsa yoki raqam va matn mosligi tekshiruvi o‘tmasa, asosiy iqtiboslar saqlanadi. Tekshiruv barcha ma’no va tarjima xatolarini aniqlamaydi. [Model manbalari va litsenziyalari](webapp/README.md) ichida NLLB uchun notijorat cheklovi ham keltirilgan.

## Takrorlanadigan sinovlar

Node.js 18+ bilan repo ildizidan bajaring.

```bash
node --test tests/test_web_summary.mjs
node benchmarks/web_eval.mjs
```

Olti kichik UZ, EN va RU matnda aniqlangan til 6/6 holatda to‘g‘ri chiqdi. Qisqa rejim tanlagan barcha iqtiboslar 6/6 matnda asl nusxadan topildi. O‘rtacha uzunlik 37,8% qisqardi. Bular mazmun sifati yoki tarjima aniqligining umumiy bahosi emas.

[O‘zbekcha XQuAD](https://huggingface.co/datasets/IzzatilloAI/xquad_uz) sinovi uchun mahalliy Parquet fayl va PyArrow kerak. Quyidagi buyruqda fayl nomi `xquad.parquet` deb olindi.

```bash
python3 -c 'import json, pyarrow.parquet as pq; print(json.dumps(pq.read_table("xquad.parquet").to_pylist(), ensure_ascii=False))' > /tmp/bigsummarizer-xquad.json
node benchmarks/web_eval.mjs /tmp/bigsummarizer-xquad.json
```

240 noyob matn ilk uchragan tartibida 40 sahifadan oltita hujjatga bo‘lindi. Har savol o‘z hujjatida tekshirildi. 1 190 savoldan 866 tasida kamida bitta iqtibos qaytdi. 801 tasida birinchi iqtibos to‘g‘ri sahifadan edi. Birinchi iqtibosda kutilgan javob matni ham topilgan holatlar 420 ta, uchtagacha iqtibos ichida 455 ta. Bu sinov brauzerdagi oddiy qidiruvga tegishli. Matn mosligi registr, bo‘shliq va tutuq belgilarini tenglashtirib tekshiriladi. E5, OCR, tarjima va generativ model bu o‘lchovga kirmaydi.
