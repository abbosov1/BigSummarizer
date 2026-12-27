import test from 'node:test'
import assert from 'node:assert/strict'
import {indexPages,summarize} from '../webapp/analysis.mjs'
import {digestRows} from '../webapp/study.mjs'
import {guide} from '../webapp/reading.mjs'

// Constructed cases, not a real-world benchmark. The second set was frozen before the scoring change.
const fixtures=[
  {
    "lang": "uz",
    "text": "Korxona yangi ombor ochdi. Hisobotda omborning rangi oq ko‘rsatilgan. Harorat −5 °C dan past bo‘lmasligi kerak. Yetkazib berish 7 kun ichida amalga oshiriladi. Ruxsatnomasi yo‘q mijozlar qabul qilinmaydi. Bino 2012-yilda qurilgan.",
    "facts": [
      "−5 °C",
      "7 kun",
      "qabul qilinmaydi"
    ],
    "split": "development"
  },
  {
    "lang": "ru",
    "text": "Компания открыла новый склад. В отчёте указан белый цвет здания. Температура не должна быть ниже −5 °C. Поставки выполняются в течение 7 дней. Клиенты без разрешения не принимаются. Здание построено в 2012 году.",
    "facts": [
      "−5 °C",
      "7 дней",
      "не принимаются"
    ],
    "split": "development"
  },
  {
    "lang": "en",
    "text": "A new warehouse opened. The report mentions the white walls. Temperature must not fall below −5 °C. Deliveries take 7 days. Customers without a permit are not accepted. The building dates to 2012.",
    "facts": [
      "−5 °C",
      "7 days",
      "not accepted"
    ],
    "split": "development"
  },
  {
    "lang": "en",
    "text": "The museum published its annual visitor guide. The east entrance is closed until 14 February. Members may use the west entrance. Photography is prohibited in the archive. The guide includes a map.",
    "facts": [
      "14 February",
      "Photography is prohibited"
    ],
    "split": "frozen"
  },
  {
    "lang": "ru",
    "text": "Компания представила обновлённый порядок обслуживания. Гарантийный ремонт выполняется в течение 12 рабочих дней. Обмен товара без чека не допускается. Клиент может обратиться в сервисный центр. Брошюра содержит адреса филиалов.",
    "facts": [
      "12 рабочих дней",
      "не допускается"
    ],
    "split": "frozen"
  },
  {
    "lang": "uz",
    "text": "Markaz yangi foydalanish tartibini e’lon qildi. Arizalar 25-martgacha qabul qilinadi. Ruxsatnomasiz laboratoriyaga kirish mumkin emas. Ishtirokchilar yordam bo‘limiga murojaat qilishlari mumkin. Hujjatda aloqa ma’lumotlari berilgan.",
    "facts": [
      "25-martgacha",
      "mumkin emas"
    ],
    "split": "frozen"
  },
  {
    "lang": "en",
    "text": "A report describes the trial. The sample included 240 participants. Treatment did not improve the primary endpoint. Side effects were tracked for eight weeks. A follow-up study is planned.",
    "facts": [
      "240 participants",
      "did not improve"
    ],
    "split": "frozen"
  },
  {
    "lang": "ru",
    "text": "Опубликованы результаты исследования. В исследовании участвовали 180 человек. Различие между группами не было статистически значимым. Анкеты были заполнены после завершения испытания. В приложении приведены дополнительные таблицы.",
    "facts": [
      "180 человек",
      "не было статистически значимым"
    ],
    "split": "frozen"
  },
  {
    "lang": "uz",
    "text": "Tadqiqot yakunlari e’lon qilindi. Sinovda 120 nafar ishtirokchi qatnashdi. Usul samaradorlikni oshirmadi. Jamoa so‘rovnomalarni tahlil qildi. Qo‘shimcha jadvallar ilovada keltirilgan.",
    "facts": [
      "120 nafar",
      "oshirmadi"
    ],
    "split": "frozen"
  }
]
for(const {lang,text,facts,split} of fixtures){
  test(`Critical source facts: ${split} ${lang} ${facts[0]}`,()=>{
    const db=indexPages([{title:'Document',page:1,text}])
    for(const rows of [summarize(db,'short'),guide(db,digestRows(db,'short'))]){
      assert.ok(rows.length<=4)
      for(const row of rows)assert.ok(text.includes(row.text),'Not an exact source excerpt: '+row.text)
      const summary=rows.map(x=>x.text).join(' ')
      for(const fact of facts)assert.ok(summary.includes(fact),'Missing critical fact: '+fact)
    }
  })
}
