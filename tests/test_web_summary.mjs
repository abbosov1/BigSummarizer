import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {checkClaim,indexPages,languageOf,outlineDigest,rank,splitText,summarize,supported,topEvidence} from '../webapp/analysis.mjs'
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
