import {read} from './reader.js'
import {directReading,guide,contextAnswer,figure} from './reading.mjs'
import {indexPages,modes,claimEvidence,languageOf,topEvidence,outlineDigest,searchForm,namedSubject,supportsSubject} from './analysis.mjs'
import {languages,buildDigest,translateOne,semanticRank,semanticCandidates,releaseRank} from './models.mjs'
import {comparison,digestRows,quantityAnswer,withCondition,keyFacts,suggestions,scope,pageIntent,readingIntent,retrieve,explain,denseSearch,classify,roles} from './study.mjs'
import {preview,currentPage} from './viewer.mjs'
import {maxChars} from './limits.mjs'

const $=id=>document.getElementById(id)
const set=(id,text)=>$(id).textContent=text
const node=(tag,text='',cls='')=>{
  const el=document.createElement(tag)
  el.textContent=text
  if(cls)el.className=cls
  return el
}
function icon(name){
  const svg=document.createElementNS('http://www.w3.org/2000/svg','svg')
  const use=document.createElementNS(svg.namespaceURI,'use')
  svg.setAttribute('class','icon')
  svg.setAttribute('aria-hidden','true')
  use.setAttribute('href','#i-'+name)
  svg.append(use)
  return svg
}
function button(label,cls,fn){
  const b=node('button',label,cls)
  b.type='button'
  b.onclick=fn
  return b
}
let toastTimer
function toast(message){
  clearTimeout(toastTimer)
  set('toast',message)
  toastTimer=setTimeout(()=>set('toast',''),2600)
}
const cite=r=>r.title+' · '+r.page+(/\.xlsx$/i.test(r.title)?'-varaq':'-sahifa')
const modesUI=[...document.querySelectorAll('[data-mode]')]
let db,index,files=[],sample=false,demo=false,mode='short',selected=[],visible=[],history=[],previous=null,plain=[]
let operation,draft,chat,caps={},limit=10
const localEnabled=()=>caps.llm&&$('localAI').checked
const lang=()=>$('answerLang').value
const status=async()=>{
  if(!['localhost','127.0.0.1'].includes(location.hostname))return
  try{
    const r=await fetch('/local/status',{signal:AbortSignal.timeout(2500)})
    if(!r.ok)return
    caps=await r.json()
    $('localAI').checked=!!caps.llm
    $('aiOptions').hidden=!caps.llm
    $('semantic').checked=!!caps.semantic
    if(caps.semantic)set('semNote','E5 shu kompyuterda ishlaydi. Savolga yaqin parchalar ma’nosi bo‘yicha solishtiriladi.')
    if(caps.llm||caps.semantic)set('privacy','Lokal rejim · PDF brauzerda o‘qiladi. AI parchalarni shu kompyuterda tahlil qiladi.')
  }catch{/* A static host has no Python runtime. */}
}
function controls(){
  const locked=!!operation
  for(const b of document.querySelectorAll('main button:not(.cite),main select,#file,#settings,#q'))b.disabled=locked
  $('running').hidden=!locked
  $('stopChat').hidden=!chat
  $('stopChat').disabled=false
  $('go').disabled=$('verify').disabled=locked||!!chat
  $('reset').disabled=locked||(!history.length&&!chat)
  $('translate').disabled=locked||!selected.length||$('target').value==='original'
  $('generate').disabled=locked||!selected.length
  $('insights').hidden=!localEnabled()||!selected.length
  $('viewPage').disabled=locked||!!chat
  if(!draft)set('explain',plain.length?'Qayta izohlash':'Izohlash')
}
function stopDraft(){
  draft?.abort()
  draft=null
  set('reason','')
  $('reason').classList.remove('busy')
  controls()
}
function stopChat(){
  chat?.abort()
  chat=null
  $('status').classList.remove('busy')
  set('status','')
  controls()
}
function resetChat(){
  stopChat()
  history=[]
  previous=null
  $('out').replaceChildren()
  $('q').value=''
  $('starter').hidden=$('examples').hidden=false
  controls()
}
async function run(phase,where,action){
  if(operation)return
  stopDraft()
  stopChat()
  operation=new AbortController()
  const {signal}=operation
  set('phase',phase)
  set('progress','Tayyorlanmoqda…')
  set(where,'')
  controls()
  try{
    await action({signal,progress:t=>{if(!signal.aborted)set('progress',t)}})
    return true
  }catch(error){
    set(where,signal.aborted?'Amal bekor qilindi.':error.message||'Amalni bajarib bo‘lmadi.')
    return false
  }finally{
    operation=null
    controls()
  }
}
function citations(parent,refs){
  const map=new Map()
  for(const row of refs){
    const key=JSON.stringify([row.file,row.page])
    if(!map.has(key))map.set(key,[])
    map.get(key).push(row)
  }
  for(const group of map.values()){
    const r=group[0],label=cite(r)
    const b=button(db.docs.size===1?label.split(' · ').at(-1):label,'cite',()=>preview(db,group,files[r.file]))
    b.title=label+' · Asl matnni ochish'
    b.prepend(icon('file'))
    parent.append(b)
  }
}
function passage(r,professional=false,structured=false){
  const el=node('div','','excerpt')
  const role=professional?roles[classify(r)]||({result:'Natija',risk:'Cheklov',next:'Keyingi qadam',overview:'Umumiy mazmun'})[r.role]:''
  const title=structured?roles[classify(r)]||r.section||r.sub||'Asosiy fikr':[role,r.section||r.sub].filter(Boolean).join(' · ')
  if(structured)el.classList.add('brief')
  if(title)el.append(node('strong',title,'subhead'))
  const quote=node('blockquote',r.text)
  const mark=structured&&figure(r.text)
  if(mark){
    const start=r.text.indexOf(mark)
    quote.replaceChildren(r.text.slice(0,start),node('mark',mark),r.text.slice(start+mark.length))
  }
  el.append(quote)
  citations(el,[r])
  return el
}
function paragraph(parent,item){
  if(item.heading)parent.append(node('div',item.heading,'tiny condition'))
  const p=node('p',item.text+' ')
  if(item.mark){
    const start=item.text.indexOf(item.mark)
    p.replaceChildren(item.text.slice(0,start),node('mark',item.mark),item.text.slice(start+item.mark.length)+' ')
  }
  citations(p,item.refs)
  parent.append(p)
}
function render(groups,engine,note=''){
  visible=groups
  set('engine',modes[mode]+' · '+engine)
  set('aiStatus',note)
  const el=$('summary')
  el.replaceChildren()
  const outline=outlineDigest(index)
  if(outline&&$('target').value==='original'){
    el.append(node('p',outline.text,'excerpt'))
  }
  const structured=mode==='short'&&engine==='Asl matndan'&&!demo&&index.docs.size===1
  if(structured)set('engine','Qisqa sharh · Asl jumlalar')
  for(const group of groups){
    if(group.text)paragraph(el,group)
    else for(const r of group.refs)el.append(passage(r,mode==='professional',structured))
  }
  if(!groups.length)set('summary','Xulosa uchun mazmunli matn yetarli emas. Izlash orqali asl matnni tekshiring.')
  el.scrollTop=0
}
function extract(){
  stopDraft()
  plain=[]
  set('plain','')
  for(const b of modesUI)b.setAttribute('aria-pressed',String(b.dataset.mode===mode))
  selected=digestRows(index,mode)
  if(mode==='short'&&!demo)selected=guide(index,selected)
  render(selected.map(r=>({refs:[r]})),'Asl matndan')
  controls()
}
async function autoExplain(){
  if(!localEnabled()||!selected.length||operation||chat)return
  stopDraft()
  const job=draft=new AbortController()
  set('explain','To‘xtatish')
  const start=Date.now()
  const update=()=>job===draft&&set('reason','Qwen3 izoh yozmoqda · '+Math.floor((Date.now()-start)/1000)+' s. Savol berishingiz mumkin.')
  update()
  const timer=setInterval(update,1000)
  $('reason').classList.add('busy')
  try{
    const rows=mode==='short'&&selected.length<3?digestRows(index,'medium'):selected
    const result=await explain(index,rows,{mode,language:lang(),overview:true},job.signal,lines=>{
      if(draft!==job)return
      plain=lines
      $('plain').replaceChildren()
      for(const line of lines)paragraph($('plain'),line)
    })
    job.signal.throwIfAborted()
    plain=withCondition(result.lines,index)
    $('plain').replaceChildren()
    for(const line of plain)paragraph($('plain'),line)
    set('reason',plain.length?'Qwen3 · Izohni manba bilan solishtiring.':'Izoh uchun yetarli dalil topilmadi. Quyida asl parchalar berilgan.')
  }catch{
    if(!job.signal.aborted)set('reason','Izoh tayyorlanmadi. Asl parchalar va qidiruvdan foydalaning.')
  }finally{
    clearInterval(timer)
    if(job===draft){
      draft=null
      $('reason').classList.remove('busy')
      controls()
    }
  }
}
function supplements(){
  const facts=keyFacts(index)
  $('numbers').replaceChildren(...facts.slice(0,36).map(r=>passage(r)))
  $('facts').hidden=!facts.length
  $('facts').open=false
  $('facts').querySelector('summary').textContent='Muhim raqamlar · '+Math.min(36,facts.length)+' parcha'
  const chapters=new Map()
  for(const r of index.entries){
    if(!r.heading||r.noise||r.repeat)continue
    const key=JSON.stringify([r.file,r.text])
    if(!chapters.has(key))chapters.set(key,r)
  }
  $('outline').hidden=!chapters.size
  $('outline').open=false
  $('chapters').replaceChildren()
  for(const r of [...chapters.values()].slice(0,150)){
    const el=node('p',r.text+' ')
    citations(el,[r])
    $('chapters').append(el)
  }
  const questions=demo&&$('scope').value===''?
    ['Kitobni qaytarish muddati necha kun?','Stipendiya arizasiga nima ilova qilinadi?','Kutubxona yakshanba kuni ochiqmi?']:sample?
    ['Elektr xarajati necha foizga kamaydi?', 'Qishda nega umumiy tarmoqdan foydalanildi?', 'Arizaga qanday hujjat kerak?']:suggestions(index)
  if(!demo&&index.docs.size>1)questions.splice(0,1,'Hujjatlarni solishtir')
  $('examples').replaceChildren(...questions.map(text=>{
    const el=button(text,'',()=>{$('q').value=text;ask()})
    el.append(icon('arrow'))
    return el
  }))
}
function changeScope(){
  resetChat()
  index=scope(db,$('scope').value)
  const docs=[...index.docs.values()]
  set('filename',docs.length===1?docs[0].title:(demo?'Namuna · Talabalar uchun qo‘llanma':docs.length+' ta hujjat'))
  const pages=new Set(index.entries.map(r=>JSON.stringify([r.file,r.page]))).size
  const words=index.entries.reduce((n,r)=>n+r.text.split(/\s+/).length,0)
  set('stats',pages+' sahifa · '+words.toLocaleString('ru-RU')+' so‘z · '+Math.max(1,Math.ceil(words/200))+' daqiqalik mutolaa')
  $('phrase').value=''
  const file=files[index.entries[0]?.file]
  $('openPDF').hidden=index.docs.size!==1||!file||!file.name.toLowerCase().endsWith('.pdf')
  extract()
  supplements()
}
function pieces(reset=true){
  if(reset)limit=10
  const term=searchForm($('phrase').value)
  const rows=term?index.entries.filter(r=>searchForm(r.text).includes(term)):index.entries
  set('pieceCount',Math.min(limit,rows.length)+' / '+rows.length+' parcha')
  if(reset)$('pieces').replaceChildren()
  for(const r of rows.slice($('pieces').childElementCount,limit)){
    const p=node('p',r.text+' ')
    citations(p,[r])
    $('pieces').append(p)
  }
  $('nextPieces').hidden=limit>=rows.length
}
async function load(kind,incoming=[]){
  if(operation)return
  const done=await run('Hujjat tahlili','info',async job=>{
    const pages=[],warnings=[]
    if(kind==='sample'){
      const response=await fetch('./namuna.pdf',{signal:job.signal})
      if(!response.ok)throw Error('Namuna PDF ochilmadi.')
      incoming=[new File([await response.blob()],'Quyosh energiyasi · Namuna.pdf',{type:'application/pdf'})]
    }
    if(kind==='demo'){
      const response=await fetch('./documents.json',{signal:job.signal})
      if(!response.ok)throw Error('Namuna ochilmadi.')
      pages.push(...await response.json())
    }else if(kind==='paste'){
      const text=$('text').value.trim()
      if(!text)throw Error('Avval matn kiriting.')
      pages.push({title:'Kiritilgan matn',text,page:1})
    }else{
      if(incoming.length<1||incoming.length>6)throw Error('1 dan 6 tagacha fayl tanlang.')
      for(const [i,f] of incoming.entries()){
        job.signal.throwIfAborted()
        job.progress(f.name)
        try{
          const rows=await read(f,$('lang').value,job.progress,job.signal)
          const duplicate=incoming.filter(x=>x.name===f.name).length>1
          for(const row of rows)pages.push({...row,file:i,title:duplicate?(i+1)+' · '+row.title:row.title})
          if(rows[0].totalPages>rows.length)warnings.push(f.name+' · '+rows[0].totalPages+' sahifadan '+rows.length+' tasida matn olindi.')
        }catch(e){warnings.push(f.name+' — '+e.message)}
      }
    }
    job.signal.throwIfAborted()
    const result=indexPages(pages,maxChars)
    if(!result.entries.length)throw Error([...warnings,...(result.clipped?['600 000 belgi chegarasida to‘liq matn bo‘lagi topilmadi.']:[])].join(' ')||'Matn topilmadi.')
    releaseRank()
    db=result
    files=incoming
    demo=kind==='demo'
    sample=kind==='sample'
    const menu=$('scope')
    menu.replaceChildren(new Option('Barcha hujjatlar',''))
    for(const [id,doc] of db.docs)menu.add(new Option(doc.title,id))
    menu.hidden=db.docs.size<2
    if(db.clipped)warnings.push('160 sahifa yoki jami 600 000 belgi chegarasidan keyingi matn kirmadi.')
    if(pages.some(r=>r.scanned))warnings.push('Skan OCR orqali o‘qildi. Ism va sonlarni tekshiring.')
    set('info',warnings.join(' '))
    $('welcome').hidden=!demo
    $('panes').hidden=$('docbar').hidden=false
    $('text').value=''
    changeScope()
    window.scrollTo(0,0)
  })
  if(done&&!demo)autoExplain()
}
function model(generate){
  run(generate?'AI xulosasi':'Tarjima','aiStatus',async job=>{
    const langs=languages(index,$('source').value)
    const target=$('target').value
    if(!generate&&[...langs.values()].every(l=>l===target)){
      extract()
      set('aiStatus','Hujjat tanlangan tilda.')
      return
    }
    const groups=await buildDigest(selected,langs,target,generate,job)
    job.signal.throwIfAborted()
    const failed=groups.filter(g=>!g.text).length
    render(groups,generate?'DistilBART':'Tarjima',failed?failed+' qismda asl matn saqlandi.':'Iqtiboslar bilan solishtiring.')
  })
}

const verdicts={
  quote:'Bu matn manbada alohida satr sifatida uchraydi; bu fikrning haqiqatini tasdiqlamaydi.',
  fragment:'Bu fikr manbadagi parcha ichida yoki sarlavhada uchraydi; to‘liq fikr tasdiqlanmaydi.',
  question:'Manba buni savol shaklida keltiradi; bu tasdiq emas.',
  number:'Raqam eng yaqin parchaga mos kelmadi. Dalilni solishtiring.',
  polarity:'Inkor shaklida farq bor. Ma’noni solishtiring.',
  inspect:'Bog‘liq parcha topildi. Fikrni tasdiqlash uchun dalil yetarli emas.'
}
const absent='Hujjatdan bu savolga yetarli dalil topilmadi. Savolni aniqroq yozing yoki sahifani ko‘rsating.'
function scrollChat(){
  $('chatScroll').scrollTop=$('chatScroll').scrollHeight
}
function record(question){
  const article=node('article')
  const box=node('div','','answer')
  article.append(node('div',question,'question'),box)
  $('out').append(article)
  const item={question,box,refs:[],lines:[],note:''}
  history.push(item)
  if(history.length>20){history.shift();$('out').firstElementChild.remove()}
  $('starter').hidden=$('examples').hidden=true
  $('q').value=''
  scrollChat()
  return item
}
function answer(item,label,refs=[],lines=[],note=''){
  Object.assign(item,{label,refs,lines,note})
  const box=item.box
  box.replaceChildren(node('div',label,'tiny'))
  if(note)box.append(node('p',note))
  for(const line of lines)paragraph(box,line)
  if(refs.length){
    const evidence=node('details')
    evidence.append(node('summary','Asl parchalar · '+refs.length))
    refs.forEach(r=>evidence.append(passage(r)))
    box.append(evidence)
  }
  scrollChat()
}
function extractAnswer(item,refs,view,q,note=''){
  if(!refs.length)return answer(item,'Manba topilmadi',[],[],absent)
  const rows=contextAnswer(view,refs,q)
  const lines=rows.map(r=>({text:r.text,refs:[r],mark:figure(r.text)}))
  answer(item,lines.length>1?'Sabab va natija':'Hujjatdan',refs.filter(r=>!rows.includes(r)),lines,note)
}
function distinct(rows){
  return [...new Map(rows.map(r=>[r.i,r])).values()]
}
async function ask(verify=false,focusFile=''){
  const question=$('q').value.trim()
  if(!question||!db||operation||chat)return
  const fileTitle=focusFile!==''?index.docs.get(Number(focusFile))?.title:''
  const item=record(fileTitle&&index.docs.size>1?fileTitle+' · '+question:question)
  const controller=chat=new AbortController()
  const {signal}=controller
  const progress=t=>{if(!signal.aborted)set('status',t)}
  const job={signal,progress}
  const prior=verify?null:previous
  if(!verify)previous=null
  controls()
  $('status').classList.add('busy')
  progress('Dalil izlanmoqda…')
  try{
    const {page,q:query}=verify?{page:null,q:question}:pageIntent(question)
    const view=page===null?index:scope(index,focusFile,page)
    if(!view.entries.length||page===0){
      answer(item,'Sahifa topilmadi',[],[],'Bu sahifa o‘qilgan matn orasida yo‘q.')
      return
    }
    const compared=!verify&&comparison(view,query)
    if(compared){
      answer(item,'Hujjatlar bo‘yicha taqqoslash',[],compared)
      return
    }
    const intent=verify?'':readingIntent(query)
    if(intent){
      const rows=intent==='overview'?guide(view,digestRows(view,'short')):keyFacts(view).slice(0,8)
      if(!rows.length){answer(item,'Dalil topilmadi',[],[],absent);return}
      const lines=intent==='overview'&&!draft&&page===null&&plain.length?plain:rows.map(r=>({text:r.text,refs:[r]}))
      answer(item,intent==='overview'?'Asosiy mazmun':'Muhim raqamlar',[],lines)
      previous={question,hit:rows[0]}
      if(localEnabled()&&intent==='overview'&&lines!==plain){
        if(draft)stopDraft()
        progress('Qwen3 mazmunini tushuntirmoqda…')
        const reply=await explain(view,digestRows(view,'medium'),{language:lang(),overview:true},signal)
        signal.throwIfAborted()
        if(reply.lines.length)answer(item,'Qwen3 · Izoh',rows,withCondition(reply.lines,view))
      }
      return
    }
    let q=query,translation=''
    const langs=languages(view,$('source').value)
    const from=[...langs.values()][0],target=$('target').value
    if(!localEnabled()&&!verify&&target!=='original'&&target!==from&&new Set(langs.values()).size===1&&languageOf(q)===target){
      q=await translateOne(q,target,from,job)
      if(!q)throw Error('Savol tarjimasida raqamlar mos kelmadi. Asl tilda so‘rang.')
    }
    const sourceLanguage=target==='original'||target===from
    const direct=!verify&&sourceLanguage&&(!localEnabled()||lang()===from)?directReading(view,q,prior):null
    if(direct?.missing){
      answer(item,'Yetarli dalil yo‘q',[],[],absent)
      return
    }
    if(direct){
      const lines=direct.rows.map(r=>({text:r.text,refs:[r],mark:figure(r.text)}))
      previous={question:q,hit:direct.rows[0]}
      answer(item,direct.title+' · Hujjatdan',[],lines)
      return
    }
    const {hits,valid,follow}=retrieve(view,q,prior)
    if(verify){
      const evidence=claimEvidence(q,hits,valid)
      if(!evidence.length){answer(item,'Tekshiruv',[],[],absent);return}
      answer(item,'Fikrni tekshirish',[],evidence.map(({r,kind},i)=>({text:r.text,refs:[r],heading:i?verdicts[kind]:''})),verdicts[evidence[0].kind])
      return
    }
    const subject=namedSubject(q)
    const matchesSubject=r=>!subject||langs.get(r.file)!=='uz'||supportsSubject(r,subject)
    if(subject&&!valid.length&&[...langs.values()].every(x=>x==='uz')){
      answer(item,'Yetarli dalil yo‘q',[],[],absent)
      return
    }
    let best=valid,refs=topEvidence(valid)
    const instant=quantityAnswer(valid,q)
    if(instant&&(localEnabled()?lang()==='uz':target==='original'||target==='uz')){
      previous={question:q,hit:refs[0]}
      answer(item,'Hujjatdan · Aniq parcha',[],[instant])
      return
    }
    if(refs.length)extractAnswer(item,refs,view,q)
    else answer(item,'Izlash',[],[],'Hujjatni tekshiryapman…')
    let semantic=[]
    if($('semantic').checked){
      try{
        if(caps.semantic){
          semantic=await denseSearch(view,follow?prior.question+' '+q:q,hits,job)
        }else if(valid.length){
          best=await semanticRank(valid,q,job)
          refs=topEvidence(best)
        }else{
          semantic=await semanticRank(semanticCandidates(view,hits),q,job)
        }
      }catch{
        signal.throwIfAborted()
        toast('E5 ochilmadi. Matn bo‘yicha qidirildi.')
      }
    }
    signal.throwIfAborted()
    const otherLanguage=/\b(?:who|what|where|why|how|when|which)\b/i.test(q)&&from!=='en'
    const minSim=!localEnabled()&&otherLanguage?.76:.82
    semantic=semantic.filter(h=>matchesSubject(h.r)&&(valid.length||h.sim>=minSim))
    if(!refs.length&&!semantic.length){answer(item,'Dalil topilmadi',[],[],absent);return}
    const candidates=distinct([...refs.slice(0,2),...semantic.slice(0,4).map(h=>h.r),...best.slice(0,6).map(h=>h.r),...hits.slice(0,3).map(h=>h.r)]).filter(matchesSubject)
    if(refs.length)previous={question:q,hit:refs[0]}
    if(localEnabled()&&candidates.length){
      if(draft)stopDraft()
      progress('Qwen3 javobni manbalar bilan tekshirmoqda…')
      const reply=await explain(view,candidates,{question:q,previous:follow?prior.question:'',language:lang()},signal)
      signal.throwIfAborted()
      if(reply.absent){
        previous=null
        answer(item,'Yetarli dalil yo‘q',refs,[],absent)
        return
      }
      if(reply.lines.length){
        previous={question:q,hit:reply.lines[0].anchor}
        answer(item,'Qwen3 · Javob',distinct(reply.lines.flatMap(x=>x.refs)),reply.lines)
        return
      }
    }
    if(!refs.length){
      const close=semantic.slice(0,3).map(h=>({text:h.r.text,refs:[h.r]}))
      answer(item,'Ma’nosi yaqin parchalar',[],close,'Aniq javob tasdiqlanmadi. Quyidagi iqtiboslarni tekshiring.')
      return
    }
    const source=langs.get(refs[0].file)
    if(target!=='original'&&target!==source){
      translation=await translateOne(refs[0].text,source,target,job)
      signal.throwIfAborted()
    }
    if(translation)answer(item,'Tarjima',refs,[{text:translation,refs:[refs[0]]}])
    else extractAnswer(item,refs,view,q)
  }catch(error){
    if(!signal.aborted){
      if(!item.label||item.label==='Izlash')answer(item,'Natija',[],[],error.message||absent)
      else toast('AI izohi tayyorlanmadi. Asl matn saqlandi.')
    }
  }finally{
    if((!item.label||item.label==='Izlash')&&item.box.isConnected)answer(item,'Suhbat',[],[],'Izlash to‘xtatildi.')
    if(chat===controller)stopChat()
  }
}
function report(){
  const lines=['BigSummarizer', $('filename').textContent,$('stats').textContent,$('engine').textContent]
  function add(item){
    if(item.heading)lines.push(item.heading)
    if(item.text)lines.push(item.text)
    for(const r of item.refs)lines.push(cite(r)+' — '+r.text)
  }
  for(const item of [...plain,...visible])add(item)
  for(const item of history){
    lines.push('',item.question,item.label||'',item.note)
    item.lines.forEach(add)
    if(item.refs.length)add(item)
  }
  const a=node('a')
  a.href=URL.createObjectURL(new Blob([lines.join('\n')],{type:'text/plain;charset=utf-8'}))
  a.download='BigSummarizer.txt'
  a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),5000)
}
$('file').onchange=()=>{
  const incoming=[...$('file').files]
  $('file').value=''
  if(incoming.length)load('file',incoming)
}
for(const event of ['dragover','dragleave','drop'])document.addEventListener(event,e=>{
  if(!e.dataTransfer.types.includes('Files'))return
  e.preventDefault()
  $('zone').classList.toggle('drag',event==='dragover')
  if(event==='drop')load('file',[...e.dataTransfer.files])
})
$('change').onclick=()=>{
  if(!$('welcome').hidden)return $('file').click()
  $('welcome').hidden=false
  window.scrollTo(0,0)
}
$('toChat').onclick=()=>{
  $('qa').scrollIntoView({block:'start'})
  $('q').focus({preventScroll:true})
}
$('demo').onclick=()=>load('sample')
$('paste').onclick=()=>$('textDialog').showModal()
$('use').onclick=()=>{$('textDialog').close();load('paste')}
$('showGuide').onclick=()=>$('quickGuide').showModal()
$('settings').onclick=()=>$('options').showModal()
$('skip').onclick=()=>operation?.abort()
$('scope').onchange=()=>{changeScope();autoExplain()}
$('form').onsubmit=e=>{e.preventDefault();ask()}
$('verify').onclick=()=>ask(true)
$('stopChat').onclick=stopChat
$('reset').onclick=resetChat
$('q').onkeydown=e=>{
  if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();ask()}
}
$('semantic').onchange=()=>{if(!$('semantic').checked){stopChat();releaseRank()}}
$('localAI').onchange=$('answerLang').onchange=()=>{
  stopDraft();stopChat();plain=[];set('plain','')
  if(localEnabled()&&!demo)autoExplain()
  controls()
}
$('explain').onclick=()=>draft?stopDraft():autoExplain()
$('source').onchange=()=>{if(index)extract()}
$('target').onchange=()=>{extract();controls()}
$('generate').onclick=()=>model(true)
$('translate').onclick=()=>model(false)
$('save').onclick=report
$('copy').onclick=async()=>{
  try{
    await navigator.clipboard.writeText([$('plain').innerText,$('summary').innerText].filter(Boolean).join('\n'))
    toast('Xulosa nusxalandi.')
  }catch{toast('Matnni tanlab, Ctrl+C tugmalarini bosing.')}
}
$('openPDF').onclick=()=>{
  const first=index.entries[0]
  preview(db,[first],files[first.file],false)
}
$('viewPage').onclick=()=>{
  const {page,file}=currentPage()
  $('viewer').close()
  if($('passages').open)$('passages').close()
  $('q').value=page+'-sahifada nima deyilgan?'
  ask(false,String(file))
  $('qa').scrollIntoView({block:'nearest'})
}
$('find').onclick=()=>{pieces();$('passages').showModal()}
$('phrase').oninput=()=>pieces()
$('nextPieces').onclick=()=>{limit+=10;pieces(false)}
for(const b of modesUI)b.onclick=()=>{mode=b.dataset.mode;extract();if(!demo)autoExplain()}
document.onkeydown=e=>{
  if(e.ctrlKey||e.metaKey||e.altKey||e.target.closest('textarea,select,input')||document.querySelector('dialog[open]'))return
  if(e.key==='?')$('quickGuide').showModal()
  if(e.key==='/'&&index){e.preventDefault();$('q').focus()}
}
controls()
await status()
await load(new URLSearchParams(location.search).get('demo')==='1'?'sample':'demo')
