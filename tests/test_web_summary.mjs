import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {checkClaim,claimEvidence,indexPages,languageOf,outlineDigest,rank,splitText,summarize,supported,topEvidence} from '../webapp/analysis.mjs'
import {faithfulDraft,faithfulTranslation,groundedReturn} from '../webapp/models.mjs'
import {pdfBlocks} from '../webapp/pdf-layout.mjs'
import {csvBlocks,tableBlocks} from '../webapp/tables.mjs'

const page=(text,page=1,title='Example')=>({page,title,text})
const item=(str,x,y,width=50,height=10,hasEOL=true)=>({str,width,height,transform:[height,0,0,height,x,y],hasEOL})
const find=(db,q,context)=>rank(db,q,context).filter(h=>supported(h,q))

test('Decimals and version numbers survive sentence segmentation',()=>{
  assert.deepEqual(splitText('Cost 12.5. Version 1.2.3. Dr. Lin agrees.'),['Cost 12.5.','Version 1.2.3.','Dr. Lin agrees.'])
})
test('PDF glyphs, hyphenation, headings and value cards',()=>{
  const blocks=pdfBlocks([
    item('Tra',10,700,30,20,false),item('ﬃ',40,700,9,20,false),item('c',49,700,9,20),
    item('Reading an over-',10,600),item('view of this report.',10,586),
    item('145',10,530,40,17),item('Visits',10,510)
  ],800)
  assert.equal(blocks[0].kind,'title')
  assert.equal(blocks[0].text.normalize('NFKC'),'Traffic')
  assert.equal(blocks[1].text,'Reading an overview of this report.')
  assert.deepEqual(blocks[2],{kind:'fact',text:'145 Visits'})
})
test('Side-by-side PDF cells stay together',()=>{
  const blocks=pdfBlocks([item('Name',10,550),item('Count',130,550),item('Books',10,532),item('92',130,532)])
  assert.deepEqual(blocks.map(x=>x.text),['Name · Count','Books · 92'])
})
test('Menu, build metadata, repeated headers and localhost stay out of a summary',()=>{
  const pages=Array.from({length:4},(_,i)=>page([
    'Repository ↗ Live demo ↗ GitHub ↗','2026 Git 45cdfdea · port 7890','127.0.0.1:7890',
    'The header repeats in the manual.','## Topic '+i,'The village collected '+(200+i)+' samples for comparison.'
  ].join('\n'),i+1))
  const db=indexPages(pages)
  assert.equal(db.pool.length,4)
  assert.ok(summarize(db).every(r=>r.text.includes('village')))
  assert.equal(find(db,'GitHub port 7890').length,0)
})
test('Different files retain evidence even with the same display title',()=>{
  const db=indexPages([0,1,2,3,4,5].map(file=>({...page('Analysis found the main changes in building quality.'),file})))
  assert.equal(new Set(summarize(db).map(x=>x.file)).size,6)
})
test('Hierarchical selection changes length, includes late sections and retains exact quotes',()=>{
  const db=indexPages(Array.from({length:32},(_,i)=>page('## Topic '+i+'\nThe analysis found '+i+' results for region '+(i+102)+'.',i+1)))
  assert.deepEqual(['short','medium','detailed','professional'].map(mode=>summarize(db,mode).length),[4,8,22,10])
  const detailed=summarize(db,'detailed')
  assert.ok(detailed.some(r=>r.page>=29))
  assert.ok(detailed.every(r=>r.text===db.entries[r.i].text))
})
test('Short mode condenses a short note and retains the leading claim',()=>{
  const db=indexPages([page('The village opened a new park. The park is on Main Street. The survey involved 150 people.')])
  assert.equal(summarize(db).length,2)
  assert.match(summarize(db)[0].text,/village/)
})
test('Professional mode distinguishes risk and recommendation',()=>{
  const db=indexPages([page('The company opened a store in London. Results improved by 45 percent. There is a risk of delays. Auditors should review the decision. The building is in the city. Staffing is unchanged. The market is stable.')])
  const roles=summarize(db,'professional').map(r=>r.role)
  assert.ok(roles.includes('risk')&&roles.includes('next'))
})
test('Sheet headers travel with data, including gaps and quoted commas',()=>{
  const blocks=tableBlocks([['Mahsulot',,'Narx'],['Sut',,'13.50']])
  const db=indexPages([{title:'Book',page:2,blocks}])
  assert.match(find(db,'Sut narxi qancha?')[0].r.text,/Narx = 13.50/)
  assert.equal(csvBlocks('Shahar,Maydon\n"Buxoro, markaz",345')[1].text,'Shahar = Buxoro, markaz · Maydon = 345')
  assert.throws(()=>csvBlocks('"open'))
})
test('A follow-up uses the previous section and suppresses unrelated matches',()=>{
  const db=indexPages(['Audio','Reading'].map((name,i)=>({title:'Example',page:i+1,blocks:[
    {kind:'title',text:name},{kind:'fact',text:(i+3)+' Til'},{kind:'text',text:'Bu dastur ovozli matnni qayta ishlaydi.'}
  ]})))
  const question='Audio nima qiladi?'
  const hit=find(db,question)[0].r
  const rows=topEvidence(find(db,'U nechta tilni biladi?',{question,hit}))
  assert.equal(rows[0].text,'3 Til')
  assert.ok(rows.every(r=>r.page===1))
})
test('Sample questions retrieve source text or return no evidence',()=>{
  const db=indexPages(JSON.parse(readFileSync(new URL('../webapp/documents.json',import.meta.url),'utf8')))
  for(const [q,answer] of [
    ['Kitobni necha kunga olish mumkin?','kun'],
    ['Kitobni qaytarish muddati necha kun?','14 kun'],
    ['Stipendiya arizasiga nima ilova qilinadi?','motivatsion xat'],
    ['Yakshanba kuni kutubxona ochiqmi?','yopiq']
  ])assert.ok(find(db,q).some(x=>x.r.text.includes(answer)),q)
  assert.equal(find(db,'Samolyot chiptasi qancha turadi?').length,0)
})
test('Numerical mismatches, partial numbers, negation and exact evidence are distinct',()=>{
  const text='Muddati 14 kun.'
  assert.equal(checkClaim('Muddati 14 kun',text),'quote')
  assert.equal(checkClaim('4 kun',text),'number')
  assert.equal(checkClaim('Muddati 20 kun',text),'number')
  assert.equal(checkClaim('Muddati 14 kun emas',text),'polarity')
  assert.equal(checkClaim('Delivery is approved','Delivery is not approved.'),'polarity')
  assert.equal(checkClaim('Delivery is approved','The item can be delivered.'),'inspect')
})
test('Generated numerical changes are rejected and group separators are tolerated in translation',()=>{
  assert.equal(faithfulTranslation('8 671 ta taklif','8671 offers'),true)
  assert.equal(faithfulTranslation('14 days','7 kun'),false)
  assert.equal(faithfulDraft('The town planted 350 trees.','The town planted 300 trees.'),false)
  assert.equal(faithfulDraft('The town planted 350 trees.','The town planted 350 trees.'),true)
  assert.equal(faithfulDraft('The town planted 350 trees.','A new cinema opened in France.'),false)
})
test('Language choices and input limits',()=>{
  assert.equal(languageOf('O‘zbekcha matn va uning natijalari.'),'uz')
  assert.equal(languageOf('The results are positive.'),'en')
  assert.equal(languageOf('Срок подачи заявки.'),'ru')
  assert.equal(indexPages([page('Note. '.repeat(33000))]).clipped,true)
  assert.equal(indexPages([{...page('This text is present.'),truncated:true}]).clipped,true)
  assert.deepEqual(summarize(indexPages([page('')])),[])
})

test('Recurring section labels produce a grounded overview, without menu labels',()=>{
  const db=indexPages(['ADABIYOT','TARIX','TIL'].map((label,i)=>({title:'Book',page:i+1,blocks:[
    {kind:'text',text:label},{kind:'title',text:'Dars '+(i+1)},{kind:'heading',text:'Natijalar'},
    {kind:'fact',text:'GitHub ↗ · Demo ↗'},{kind:'text',text:'Darsda yangi mavzu tushuntirildi.'}
  ]})))
  assert.match(outlineDigest(db).text,/3 ta bo‘lim/)
  assert.equal(find(db,'GitHub').length,0)
  assert.equal(outlineDigest(indexPages([page('One sentence.')])),null)
})
test('Loss of all numbers and untranslated topic drift cause fallback',()=>{
  assert.equal(groundedReturn('Loyihada 3 ta til bor.', 'Loyihada til bor.'),false)
  assert.equal(groundedReturn('Kitobni 14 kun ichida qaytarish kerak.', 'Kitobni 14 kun ichida qaytarish kerak.'),true)
  assert.equal(groundedReturn('Maktab markazida talabalar yangi kitoblarni oldi.', 'O‘yinlar do‘koni ochildi.'),false)
})

test('A list of matching technical labels cannot conceal a changed subject',()=>{
  const input='PDF, CSV, XLSX, TXT va PNG dan jumlalar ajratadi.'
  assert.equal(groundedReturn(input,'O‘yinlarni PDF, CSV, XLSX, TXT va PNG dan ajratadi.'),false)
  assert.equal(faithfulTranslation(input,'Extract sentences from PDF, TXT and PNG.'),false)
})

test('Numeric evidence keeps sign and percent across all three languages',()=>{
  assert.equal(checkClaim('5 °C','Harorat −5 °C.'),'number')
  assert.equal(checkClaim('5','5%'),'number')
  assert.equal(checkClaim('5%','5'),'number')
  assert.equal(checkClaim('671','8 671 ta taklif'),'number')
  assert.equal(faithfulTranslation('−4,5 foiz','-4.5 percent'),true)
  assert.equal(faithfulTranslation('5 процентов','5%'),true)
  assert.equal(faithfulTranslation('5 foiz','5'),false)
  assert.equal(faithfulTranslation('Temperature −4','Harorat 4'),false)
  assert.equal(faithfulDraft('Sales rose 10%.','Sales rose 10.'),false)
})
test('Exact quotes keep letters and contractions intact',()=>{
  assert.equal(checkClaim('ot','O‘t.'),'inspect')
  assert.equal(checkClaim('O‘t',"O't."),'quote')
  assert.equal(checkClaim('Buyurtma keldi','Buyurtma kelmadi.'),'polarity')
  assert.equal(checkClaim('It arrived',"It didn’t arrive."),'polarity')
  assert.equal(checkClaim('Доставка одобрена','Доставка не одобрена.'),'polarity')
})

// Original multilingual regression fixture: the lead is boilerplate, not a claim.
test('Short source summaries retain action, deadline and fee instead of boilerplate in three languages',()=>{
  const cases=[
  [
    "uz",
    "Ushbu hujjat umumiy ma’lumot uchun tayyorlangan. Komissiya hisobotni ko‘rib chiqdi. Seminar 15-yanvar kuni Samarqandda o‘tkaziladi. Ro‘yxatdan o‘tish muddati 10-yanvar. Ishtirok uchun to‘lov olinmaydi. Hisobot yakunlandi."
  ],
  [
    "ru",
    "Настоящий документ подготовлен для общего ознакомления. Комиссия рассмотрела отчёт. Семинар состоится 15 января в Самарканде. Регистрация заканчивается 10 января. Участие не требует оплаты. Документ был обновлён."
  ],
  [
    "en",
    "This document is provided for general information. The committee reviewed the report. The workshop takes place in Samarkand on January 15. Registration closes on January 10. Attendance is not charged. The document was updated."
  ]
]
  for(const [,text] of cases){
    const sentences=splitText(text)
    const rows=summarize(indexPages([page(text)]))
    assert.deepEqual(rows.map(r=>r.text),sentences.slice(2,5))
    assert.ok(rows.every(r=>text.includes(r.text)))
  }
})
test('A generated draft cannot silently omit, reorder or duplicate numeric facts',()=>{
  const source='Branch A accepted 14 applications. Branch B accepted 20 applications.'
  assert.equal(faithfulDraft(source, 'Branch A accepted 20 applications. Branch B accepted 14 applications.'),false)
  assert.equal(faithfulDraft(source, 'Branch A accepted 14 applications.'),false)
  assert.equal(faithfulDraft(source, 'Branch A accepted 14 applications. Branch B accepted 20 applications.'),true)
})

// Browser app uses these modules, not the older app's selected rows directly.
test('Reader guide retains action, deadline and fee in all three languages', async()=>{
  const {guide}=await import('../webapp/reading.mjs')
  const {digestRows}=await import('../webapp/study.mjs')
  const cases=[
  [
    "uz",
    "Ushbu hujjat umumiy ma’lumot uchun tayyorlangan. Komissiya hisobotni ko‘rib chiqdi. Seminar 15-yanvar kuni Samarqandda o‘tkaziladi. Ro‘yxatdan o‘tish muddati 10-yanvar. Ishtirok uchun to‘lov olinmaydi. Hisobot yakunlandi."
  ],
  [
    "ru",
    "Настоящий документ подготовлен для общего ознакомления. Комиссия рассмотрела отчёт. Семинар состоится 15 января в Самарканде. Регистрация заканчивается 10 января. Участие не требует оплаты. Документ был обновлён."
  ],
  [
    "en",
    "This document is provided for general information. The committee reviewed the report. The workshop takes place in Samarkand on January 15. Registration closes on January 10. Attendance is not charged. The document was updated."
  ]
]
  for(const [lang,text] of cases){
    const index=indexPages([page(text)])
    const result=guide(index,digestRows(index,'short')).map(r=>r.text)
    assert.ok(splitText(text).slice(2,5).every(s=>result.includes(s)),lang)
  }
})

// Frozen authored contrast suite: two required statements per document, followed
// by same-fact redundancy controls. This is not a population benchmark.
// Baseline 7067baec: 7/12 contrast statements; 1/6 complete pairs in both modes.
test('Reader digest preserves contrasting near-duplicate facts and suppresses redundant ones',async()=>{
  const {digestRows}=await import('../webapp/study.mjs')
  const cases=[
    ["en-count",
     "The monthly operating report confirms that the central public library received 148 new books for its permanent reading collection during the January reporting period.",
     "The monthly operating report confirms that the central public library received 183 new books for its permanent reading collection during the February reporting period.",2],
    ["ru-count",
     "Ежемесячный отчёт подтверждает, что центральная городская библиотека получила 148 новых книг для постоянного читательского фонда за январский отчётный период.",
     "Ежемесячный отчёт подтверждает, что центральная городская библиотека получила 183 новых книг для постоянного читательского фонда за февральский отчётный период.",2],
    ["uz-count",
     "Oylik hisobotga ko‘ra markaziy shahar kutubxonasi doimiy kitob fondini yangilash dasturi doirasida yanvar oyida 148 ta yangi kitob qabul qildi.",
     "Oylik hisobotga ko‘ra markaziy shahar kutubxonasi doimiy kitob fondini yangilash dasturi doirasida fevral oyida 183 ta yangi kitob qabul qildi.",2],
    ["en-neg",
     "In the annual independent safety review the emergency evacuation procedure for the western municipal building was approved by the oversight committee.",
     "In the annual independent safety review the emergency evacuation procedure for the eastern municipal building was not approved by the oversight committee.",2],
    ["ru-neg",
     "В ежегодной независимой проверке безопасности процедура аварийной эвакуации западного муниципального здания была одобрена специальной надзорной комиссией.",
     "В ежегодной независимой проверке безопасности процедура аварийной эвакуации восточного муниципального здания не была одобрена специальной надзорной комиссией.",2],
    ["uz-neg",
     "Yillik mustaqil xavfsizlik tekshiruvida g‘arbiy jamoat binosining favqulodda evakuatsiya tartibi maxsus nazorat komissiyasi tomonidan rasman tasdiqlandi.",
     "Yillik mustaqil xavfsizlik tekshiruvida sharqiy jamoat binosining favqulodda evakuatsiya tartibi maxsus nazorat komissiyasi tomonidan rasman tasdiqlanmadi.",2],
    ["en-same",
     "The monthly operating report confirms that the central public library received 148 new books for its permanent reading collection during the January reporting period.",
     "The monthly operating report confirms that this central public library received 148 new books for its permanent reading collection during the January reporting period.",1],
    ["ru-same",
     "Ежемесячный отчёт подтверждает, что центральная городская библиотека получила 148 новых книг для постоянного читательского фонда за январский отчётный период.",
     "Ежемесячный отчёт подтверждает, что эта центральная городская библиотека получила 148 новых книг для постоянного читательского фонда за январский отчётный период.",1],
    ["uz-same",
     "Oylik hisobotga ko‘ra markaziy shahar kutubxonasi doimiy kitob fondini yangilash dasturi doirasida yanvar oyida 148 ta yangi kitob qabul qildi.",
     "Oylik hisobotga ko‘ra ushbu markaziy shahar kutubxonasi doimiy kitob fondini yangilash dasturi doirasida yanvar oyida 148 ta yangi kitob qabul qildi.",1],
    ["ordered-values",
     "The district performance report confirms that the northern branch enrolled 14 students and the southern branch enrolled 20 students during the trial period.",
     "The district performance report confirms that the northern branch enrolled 20 students and the southern branch enrolled 14 students during the trial period.",2],
    ["signed-values",
     "The independent meteorological report for the northern monitoring station recorded a daily average temperature of −5 °C during the January sampling interval.",
     "The independent meteorological report for the southern monitoring station recorded a daily average temperature of 5 °C during the January sampling interval.",2],
    ["percent-value",
     "The annual assessment recorded 5% for the northern branch in the final independent performance audit of the completed monitoring programme.",
     "The annual assessment recorded 5 points for the southern branch in the final independent performance audit of the completed monitoring programme.",2],
    ["formatted-value",
     "The annual monitoring report confirms that the municipal library received 8 671 books for the newly registered reading programme during the reporting year.",
     "The annual monitoring report confirms that the municipal library received 8671 books for the newly registered reading programme during the reporting year.",1],
    ["punctuation",
     "The independent monitoring report confirms that the city library collected 148 new books for the permanent reading collection during January.",
     "The independent monitoring report confirms that the city library collected 148 new books for the permanent reading collection during January!",1]
  ]
  for(const [name,first,second,expected] of cases){
    const db=indexPages([page(first+' '+second)])
    assert.equal(db.pool.length,2,name)
    for(const mode of ['medium','detailed']){
      const rows=digestRows(db,mode)
      assert.equal(rows.length,expected,name+' '+mode)
      assert.ok(rows.every(r=>r.page===1&&db.entries[r.i].text===r.text),name+' original source')
      if(expected===2)assert.deepEqual(rows.map(r=>r.text),[first,second],name+' '+mode+' both statements')
    }
  }
})

test('Actual index cap excludes only incomplete source blocks, including negation and digits',()=>{
 const limit=600000
 const whole='Kutubxona yakshanba kuni ochiq emas.'
 const prior='Ariza topshirish muddati 10 yanvar.'
 const cases=[
  [whole,30,'Kutubxona yakshanba kuni ochiq'],
  ['Kitobni qaytarish muddati 14 kun.',27,'Kitobni qaytarish muddati qancha?']
 ]
 for(const [fact,wanted,q] of cases){
  const pages=[
   {title:'Pad.pdf',file:0,page:1,blocks:[{kind:'margin',text:'x'.repeat(limit-wanted-prior.length-2)}]},
   {title:'Policy.docx',file:1,page:2,blocks:[{kind:'fact',text:prior},{kind:'fact',text:fact}]}
  ]
  const db=indexPages(pages,limit)
  assert.equal(db.clipped,true)
  assert.equal(find(db,q).length,0)
  assert.ok(!db.entries.some(r=>r.text.startsWith(fact.slice(0,wanted))))
  assert.ok(summarize(db).every(r=>r.text!==fact.slice(0,wanted)))
  const prev=find(db,'Ariza topshirish muddati qachon?')[0].r
  assert.deepEqual([prev.text,prev.file,prev.page],[prior,1,2])
  const complete=indexPages(pages,limit+100)
  assert.equal(complete.clipped,false)
  const hit=find(complete,q)[0].r
  assert.equal(hit.text,fact)
  if(fact===whole)assert.equal(checkClaim(q,hit.text),'polarity')
 }
 const exact=indexPages([{title:'Policy.docx',file:1,page:2,blocks:[{kind:'fact',text:whole}]}],whole.length)
 assert.equal(exact.clipped,false)
 assert.equal(exact.entries[0].text,whole)
 assert.equal(checkClaim('Kutubxona yakshanba kuni ochiq',exact.entries[0].text),'polarity')
 const heading=indexPages([{title:'Policy',page:1,blocks:[{kind:'fact',text:prior},{kind:'heading',text:'Important heading after the boundary'}]}],prior.length+10)
 assert.equal(heading.clipped,true)
 assert.equal(heading.entries.length,1)
 assert.equal(heading.entries[0].text,prior)
})
test('Imported text-only cap discards an incomplete final line and preserves exact fit',async()=>{
 const {read}=await import('../webapp/reader.js')
 const limit=600000,prior='Ariza topshirish muddati 10 yanvar.',fact='Kutubxona yakshanba kuni ochiq emas.'
 const raw=prior+'\n'+'x'.repeat(limit-prior.length-30-2)+'\n'+fact
 const file=text=>({name:'Policy.txt',size:text.length,text:async()=>text})
 const pages=await read(file(raw))
 assert.equal(pages[0].truncated,true)
 assert.ok(!pages[0].text.includes('Kutubxona'))
 const db=indexPages(pages,limit)
 assert.equal(db.clipped,true)
 assert.equal(find(db,'Kutubxona yakshanba kuni ochiq').length,0)
 assert.equal(find(db,'Ariza topshirish muddati qachon?')[0].r.text,prior)
 const exact=await read(file('x'.repeat(limit-prior.length-1)+'\n'+prior))
 assert.equal(exact[0].truncated,false)
 assert.ok(exact[0].text.endsWith(prior))
 await assert.rejects(read(file('x'.repeat(limit+1))),/600 000/)
})
test('CSV cap trusts only finished rows; quoted multiline and escaped quotes remain valid',()=>{
 const prefix='Item,Count\nBooks,14\n'
 assert.equal(csvBlocks(prefix+'Pens,1',true).at(-1).text,'Item = Books · Count = 14')
 assert.equal(csvBlocks(prefix+'"Pens\nnotes',true).at(-1).text,'Item = Books · Count = 14')
 assert.equal(csvBlocks(prefix+'"Pens\nnotes",7\n"Cut',true).at(-1).text,'Item = Pens\nnotes · Count = 7')
 assert.equal(csvBlocks(prefix+'"Pens ""blue""",7\nCut,1',true).at(-1).text,'Item = Pens "blue" · Count = 7')
 assert.equal(csvBlocks(prefix+'Pens,1').at(-1).text,'Item = Pens · Count = 1')
 assert.throws(()=>csvBlocks(prefix+'"Pens'),/yopilmagan/)
})

test('CSV upload reader preserves clipping warning and drops a cut raw row at actual cap',async()=>{
 const {read}=await import('../webapp/reader.js')
 const limit=600000,head='Item,Count\nBooks,14\n'
 const raw=head+'x'.repeat(limit-head.length-2)+',14\n'
 const file={name:'Counts.csv',size:raw.length,text:async()=>raw}
 const pages=await read(file)
 assert.equal(pages[0].truncated,true)
 assert.equal(pages[0].blocks.at(-1).text,'Item = Books · Count = 14')
 assert.equal(indexPages(pages,limit).clipped,true)
})

// Exact source text matching is not semantic entailment; preserve context and citations.
const claimScopeCases=[
  [
    "Registration closes on 14 February.",
    "Draft date under review: registration closes on 14 February.",
    "fragment"
  ],
  [
    "The fee is 200 USD.",
    "Only if the waiver expires, the fee is 200 USD.",
    "fragment"
  ],
  [
    "To‘lov 200 dollar.",
    "Imtiyoz muddati tugasa, to‘lov 200 dollar.",
    "fragment"
  ],
  [
    "Заявки принимаются до 14 февраля.",
    "Предварительный вариант: заявки принимаются до 14 февраля.",
    "fragment"
  ],
  [
    "Registration closes on 14 February.",
    "Registration closes on 14 February for returning applicants only.",
    "fragment"
  ],
  [
    "Registration closes on 14 February.",
    "Registration closes on 14 February?",
    "question"
  ],
  [
    "Registration closes on 14 February.",
    "Registration closes on 14 February.",
    "quote"
  ],
  [
    "Registration closes on 14 February.",
    "Registration closes on 19 February.",
    "number"
  ],
  [
    "Registration closes on 14 February.",
    "It is not true that registration closes on 14 February.",
    "polarity"
  ],
  [
    "Registration closes on 14 February.",
    "“Registration closes on 14 February?”",
    "question"
  ],
  [
    "To‘lov 200 dollar.",
    "To'lov 200 dollar!",
    "quote"
  ]
]
test('Claim scope distinguishes five fragments, source questions and whole text from differences',()=>{
  for(const [q,text,expected] of claimScopeCases){
    const db=indexPages([page(text,2,'Fictional policy')]),hits=rank(db,q)
    const [result]=claimEvidence(q,hits,hits.filter(h=>supported(h,q)))
    assert.equal(result?.kind,expected,q+' / '+text)
    assert.equal(result.r.text,text)
    assert.equal(result.r.page,2)
  }
  assert.equal(checkClaim('Registration closes on 14 February.', 'Registration closes on 14 February.',{heading:true}),'fragment')
  assert.equal(checkClaim('Registration closes on 14 February.', 'Registration closes on 14 February.',{claimFragment:true}),'fragment')
  assert.equal(checkClaim('The fee is 200 USD.', 'Only if no waiver remains, the fee is 200 USD.'),'polarity')
  assert.equal(checkClaim('4 kun','14 kun.'),'number')
})
test('Whole row wins over qualified matches; relevant differences retain their own citations',()=>{
  const q=claimScopeCases[0][0]
  const db=indexPages([{title:'Draft',page:2,blocks:[{kind:'fact',text:claimScopeCases[0][1]}]},page(claimScopeCases[6][1],3,'Full'),page(claimScopeCases[7][1],4,'Different number'),page(claimScopeCases[8][1],5,'Different polarity')])
  const hits=rank(db,q),valid=hits.filter(h=>supported(h,q))
  assert.equal(hits[0].r.title,'Draft')
  assert.ok(hits[0].score>hits.find(h=>h.r.title==='Full').score)
  const out=claimEvidence(q,hits,valid)
  assert.deepEqual(out.map(x=>[x.kind,x.r.title,x.r.page]),[['quote','Full',3],['polarity','Different polarity',5],['number','Different number',4]])
  const absent=indexPages([page('The sun is bright.')]),other=rank(absent,q)
  assert.deepEqual(claimEvidence(q,other,other.filter(h=>supported(h,q))),[])
})

test('Only forced long-sentence split parts are fragments; neighboring complete sentence stays whole',()=>{
  const q='Registration closes on 14 February.'
  const text='Unrelated material. '+'word '.repeat(145)+'ends. '+q
  const db=indexPages([page(text,2,'Long block')])
  assert.deepEqual(db.entries.map(r=>r.claimFragment),[false,true,true,false])
  assert.deepEqual(db.entries.map(r=>r.text),splitText(text))
  assert.equal(checkClaim(db.entries[1].text,db.entries[1].text,db.entries[1]),'fragment')
  assert.equal(checkClaim(q,db.entries[3].text,db.entries[3]),'quote')
})

// All examples use fictional source text and retain the exact page citation.
const dollarCases=[
  [
    "The 2027 annual registration fee for returning students is $1200.",
    "The 2027 annual registration fee for returning students is $1,200.00.",
    "inspect"
  ],
  [
    "The 2027 annual registration fee for returning students is $12.345.",
    "The 2027 annual registration fee for returning students is $12,345,678.",
    "number"
  ],
  [
    "The 2027 annual registration fee for returning students is $12345678.",
    "The 2027 annual registration fee for returning students is $12,345,678.",
    "inspect"
  ],
  [
    "The 2027 annual registration fee for returning students is $1200.",
    "The 2027 annual registration fee for returning students is −$1200.",
    "number"
  ],
  [
    "The 2027 annual registration fee for returning students is $1201.",
    "The 2027 annual registration fee for returning students is $1,200.00.",
    "number"
  ],
  [
    "The 2027 annual registration fee for returning students is $1,234.",
    "The 2027 annual registration fee for returning students is $1234.",
    "inspect"
  ],
  [
    "The 2027 annual registration fee for returning students is $1.234,56.",
    "The 2027 annual registration fee for returning students is $1234.56.",
    "number"
  ],
  [
    "The 2027 annual registration fee for returning students is $1,,234.",
    "The 2027 annual registration fee for returning students is $1234.",
    "number"
  ],
  [
    "The 2027 annual registration fee for returning students is $5.",
    "The 2027 annual registration fee for returning students is $5%.",
    "number"
  ],
  [
    "The 2027 annual registration fee for returning students is 1,234.",
    "The 2027 annual registration fee for returning students is 1234.",
    "number"
  ],
  [
    "The 2027 annual registration fee for returning students is $1200; 7%.",
    "The 2027 annual registration fee for returning students is $1,200.00; 7.",
    "number"
  ],
  [
    "The 2027 annual registration fee for returning students is $1200; 7.",
    "The 2027 annual registration fee for returning students is $1,200.00; 7.",
    "inspect"
  ],
  [
    "The 2027 annual registration fee for returning students is $5 and 1200.",
    "The 2027 annual registration fee for returning students is $1200 and 5.",
    "number"
  ],
  [
    "The 2027 annual registration fee for returning students is $0001200.000.",
    "The 2027 annual registration fee for returning students is $1,200.",
    "inspect"
  ],
  [
    "The 2027 annual registration fee for returning students is −$1200.",
    "The 2027 annual registration fee for returning students is $-1,200.00.",
    "inspect"
  ],
  [
    "The 2027 annual registration fee for returning students is $9007199254740992.",
    "The 2027 annual registration fee for returning students is $9,007,199,254,740,993.",
    "number"
  ],
  [
    "The 2027 annual registration fee for returning students is $1,200.00; 2027-01-10 12:30.",
    "The 2027 annual registration fee for returning students is $1200; 2027-01-10 12:30.",
    "inspect"
  ],
  [
    "The 2027 annual registration fee for returning students is $1,200.00; 2027-01-10 12:30.",
    "The 2027 annual registration fee for returning students is $1200; 2027-01-11 12:30.",
    "number"
  ]
]
test('Dollar-format differences compare exact signed amounts without affirming wording',()=>{
  for(const [claim,source,expected] of dollarCases){
    for(const [q,text] of [[claim,source],[source,claim]]){
      const db=indexPages([page(text,2,'Fictional policy')]),hits=rank(db,q)
      const [result]=claimEvidence(q,hits,hits.filter(h=>supported(h,q)))
      assert.equal(result?.kind,expected,q+' / '+text)
      assert.equal(result.r.text,text)
      assert.equal(result.r.page,2)
    }
  }
  assert.equal(checkClaim('The fee is $1,200.', 'The fee is $1,200.'),'quote')
  assert.equal(checkClaim('The fee is $1,200.', 'Only if the waiver expires, the fee is $1,200.'),'fragment')
  assert.equal(checkClaim('The fee is $1,200.', 'The fee is $1,200?'),'question')
  assert.equal(checkClaim('The fee is $1200.', 'The fee is not $1,200.00.'),'polarity')
  assert.equal(checkClaim('Стоимость 1234,56 рублей.', 'Стоимость 1 234,56 рублей.'),'inspect')
  assert.equal(checkClaim('Narxi 12345,67 so‘m.', 'Narxi 12 345,67 so‘m.'),'inspect')
})

const ambiguityCases=[
  [
    "The annual fee for returning students is $1,234.",
    "The annual fee for returning students is $1.234.",
    "inspect"
  ],
  [
    "The annual fee for returning students is $1.234.",
    "The annual fee for returning students is $1,234.",
    "inspect"
  ],
  [
    "The annual fee for returning students is $12.345.",
    "The annual fee for returning students is $12,345,678.",
    "number"
  ],
  [
    "The annual fee for returning students is $12,345,678.",
    "The annual fee for returning students is $12.345.",
    "number"
  ],
  [
    "The annual fee for returning students is $1,234.567.",
    "The annual fee for returning students is $1.234.",
    "number"
  ],
  [
    "The annual fee for returning students is $1.234.",
    "The annual fee for returning students is $1,234.567.",
    "inspect"
  ],
  [
    "The annual fee for returning students is − $1200.",
    "The annual fee for returning students is $1200.",
    "inspect"
  ],
  [
    "The annual fee for returning students is $1200.",
    "The annual fee for returning students is − $1200.",
    "inspect"
  ],
  [
    "Talabalar uchun yillik to‘lov $1,234.",
    "Talabalar uchun yillik to‘lov $1.234.",
    "inspect"
  ],
  [
    "Talabalar uchun yillik to‘lov $1.234.",
    "Talabalar uchun yillik to‘lov $1,234.",
    "inspect"
  ],
  [
    "Talabalar uchun yillik to‘lov $12.345.",
    "Talabalar uchun yillik to‘lov $12,345,678.",
    "number"
  ],
  [
    "Talabalar uchun yillik to‘lov $12,345,678.",
    "Talabalar uchun yillik to‘lov $12.345.",
    "number"
  ],
  [
    "Talabalar uchun yillik to‘lov $1,234.567.",
    "Talabalar uchun yillik to‘lov $1.234.",
    "number"
  ],
  [
    "Talabalar uchun yillik to‘lov $1.234.",
    "Talabalar uchun yillik to‘lov $1,234.567.",
    "inspect"
  ],
  [
    "Talabalar uchun yillik to‘lov − $1200.",
    "Talabalar uchun yillik to‘lov $1200.",
    "inspect"
  ],
  [
    "Talabalar uchun yillik to‘lov $1200.",
    "Talabalar uchun yillik to‘lov − $1200.",
    "inspect"
  ],
  [
    "Годовая плата для студентов составляет $1,234.",
    "Годовая плата для студентов составляет $1.234.",
    "inspect"
  ],
  [
    "Годовая плата для студентов составляет $1.234.",
    "Годовая плата для студентов составляет $1,234.",
    "inspect"
  ],
  [
    "Годовая плата для студентов составляет $12.345.",
    "Годовая плата для студентов составляет $12,345,678.",
    "number"
  ],
  [
    "Годовая плата для студентов составляет $12,345,678.",
    "Годовая плата для студентов составляет $12.345.",
    "number"
  ],
  [
    "Годовая плата для студентов составляет $1,234.567.",
    "Годовая плата для студентов составляет $1.234.",
    "number"
  ],
  [
    "Годовая плата для студентов составляет $1.234.",
    "Годовая плата для студентов составляет $1,234.567.",
    "inspect"
  ],
  [
    "Годовая плата для студентов составляет − $1200.",
    "Годовая плата для студентов составляет $1200.",
    "inspect"
  ],
  [
    "Годовая плата для студентов составляет $1200.",
    "Годовая плата для студентов составляет − $1200.",
    "inspect"
  ]
]
test('Plausible single comma decimal interpretations remain inconclusive across languages',()=>{
  for(const [q,text,expected] of ambiguityCases){
    const db=indexPages([page(text,2,'Fictional policy')]),hits=rank(db,q)
    const [result]=claimEvidence(q,hits,hits.filter(h=>supported(h,q)))
    assert.equal(result?.kind,expected,q+' / '+text)
    assert.equal(result.r.text,text)
    assert.equal(result.r.page,2)
  }
})
