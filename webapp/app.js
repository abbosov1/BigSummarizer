import {read} from './reader.js'
import {normalize,indexPages,summarize,modes,rank,supported,checkClaim,languageOf,topEvidence,outlineDigest} from './analysis.mjs'
import {languages,buildDigest,translateOne,semanticRank} from './models.mjs'

const $=id=>document.getElementById(id)
const node=(tag,text='',cls='')=>{
  const el=document.createElement(tag)
  el.textContent=text
  if(cls)el.className=cls
  return el
}
const set=(id,value)=>$(id).textContent=value
const cite=r=>`${r.title} · ${r.page}-${r.title.toLowerCase().endsWith('.xlsx')?'varaq':'sahifa'}`
const roles={overview:'Umumiy mazmun',result:'Natija va raqamlar',risk:'Cheklov va xavflar',next:'Keyingi qadamlar',body:'Tafsilot'}
const modesUI=[...document.querySelectorAll('[data-mode]')]
let overview,index,selected=[],visible=[],history=[],previous,controller,mode='short',limit=10
function controls(){
  const locked=!!controller
  for(const e of document.querySelectorAll('.inputPane :is(button,select,input,textarea),.panes :is(button,select,input,textarea)')){
    e.disabled=locked||(!index&&!!e.closest('.panes'))
  }
  $('downloadNote').hidden=$('target').value==='original'
  $('translate').disabled=locked||!selected.length||$('target').value==='original'
  $('generate').disabled=locked||!selected.length
  $('reset').disabled=locked||!history.length
  $('running').hidden=!locked
  $('skip').hidden=!locked
}
async function run(phase,where,operation){
  if(controller)return
  controller=new AbortController()
  const {signal}=controller
  const progress=text=>{if(!signal.aborted)set('progress',text)}
  set('phase',phase);set('progress','Tayyorlanmoqda…')
  set(where,'')
  controls()
  $('skip').onclick=()=>{controller.abort();set('progress','Joriy amal to‘xtatilmoqda…')}
  try{
    await operation({signal,progress})
  }catch(error){
    set(where,signal.aborted?'Amal bekor qilindi.':(error.message||'Xatolik yuz berdi.'))
  }finally{
    controller=null
    controls()
  }
}
function source(r,refs=[r]){
  const d=node('details','','citation')
  d.append(node('summary',cite(r)))
  const p=node('p')
  const chosen=new Set(refs.map(row=>row.i))
  const nearby=new Set(refs.flatMap(row=>[row.i-2,row.i-1,row.i,row.i+1,row.i+2]))
  let previousIndex=null
  for(const i of [...nearby].sort((a,b)=>a-b)){
    const x=index.entries[i]
    if(!x)continue
    if(x.file!==r.file||x.page!==r.page||x.noise)continue
    if(previousIndex!==null&&x.i>previousIndex+1)p.append('… ')
    previousIndex=x.i
    p.append(chosen.has(x.i)?node('mark',x.text):x.text,' ')
  }
  d.append(p)
  return d
}
function samePageFacts(r){
  return index.entries.filter(x=>x.file===r.file&&x.page===r.page&&x.section===r.section&&x.fact&&!x.noise&&/\d/.test(x.text)&&x.text.length<65).slice(0,4)
}
function passage(r,professional=false,withFacts=false){
  const group=node('div','','excerpt')
  const heading=[professional?roles[r.role]:'',r.section].filter(Boolean).join(' · ')
  if(heading)group.append(node('strong',heading,'subhead'))
  group.append(node('blockquote',r.text))
  const facts=withFacts&&r.lead&&r.section&&!r.fact?samePageFacts(r):[]
  if(facts.length){
    const stats=node('div','','facts')
    for(const x of facts)stats.append(node('span',x.text))
    group.append(stats)
  }
  group.append(source(r,[r,...facts]))
  return group
}
function render(groups,engine,notice=''){
  $('summary').replaceChildren()
  visible=groups
  set('engine',modes[mode]+' · '+engine)
  set('aiStatus',notice)
  if(overview&&$('target').value==='original'&&$('source').value!=='en'&&$('source').value!=='ru'){
    const panel=node('div','','overview')
    const chapters=node('details')
    chapters.append(node('summary','Bo‘lim va sahifalarni ko‘rish'))
    for(const {row,category} of overview.chapters){
      chapters.append(node('p',row.text+' · '+category+' · '+row.page+'-sahifa'))
    }
    panel.append(node('strong','Hujjat mazmuni'),node('p',overview.text),chapters)
    $('summary').append(panel)
  }
  for(const {text,refs} of groups){
    if(!text){
      for(const r of refs)$('summary').append(passage(r,mode==='professional',true))
    }else{
      const box=node('div','','excerpt')
      const label=[...new Set(refs.map(r=>mode==='professional'?roles[r.role]:r.section).filter(Boolean))]
      if(label.length)box.append(node('strong',label.join(' · '),'subhead'))
      box.append(node('blockquote',text))
      const pages=new Map()
      for(const r of refs){
        if(!pages.has(r.page))pages.set(r.page,[])
        pages.get(r.page).push(r)
      }
      for(const rows of pages.values())box.append(source(rows[0],rows))
      $('summary').append(box)
    }
  }
  if(!groups.length)set('summary','Xulosa uchun mazmunli parcha yetarli emas. Asl matnni tekshiring.')
}
function extract(){
  if(!index)return
  for(const b of modesUI)b.setAttribute('aria-pressed',String(b.dataset.mode===mode))
  selected=summarize(index,mode)
  render(selected.map(r=>({text:null,refs:[r]})),'Asl matndan')
}
function model(generate){
  if(!index||!selected.length)return
  run(generate?'AI xulosasi':'Tarjima','aiStatus',async job=>{
    const langs=languages(index,$('source').value)
    const target=$('target').value
    if(!generate&&[...langs.values()].every(lang=>lang===target)){
      extract()
      set('aiStatus','Hujjat tanlangan tilda. Tilni sozlamalarda o‘zgartirish mumkin.')
      return
    }
    const inputs=generate&&mode==='short'&&index.pool.length<=4?index.pool:selected
    const groups=await buildDigest(inputs,langs,target,generate,job)
    job.signal.throwIfAborted()
    const failed=groups.filter(g=>!g.text).length
    const note=failed?`${failed} qismda raqam yoki matn mos kelmadi. Asl parcha saqlandi. `:''
    if(failed===groups.length){
      extract()
      set('aiStatus',note+'Asl matn bilan solishtiring.')
      return
    }
    render(groups,generate?'AI qoralamasi':'Mashina tarjimasi',note+'Mazmunini asl iqtiboslar bilan tekshiring.')
  })
}
function showOutline(){
  const rows=new Map()
  for(const r of index.pool){
    const name=r.section||r.sub
    if(!name||r.noise||r.repeat)continue
    const id=JSON.stringify([r.file,name])
    if(!rows.has(id))rows.set(id,r)
  }
  $('outline').hidden=!rows.size
  $('outline').open=false
  $('chapters').replaceChildren()
  $('outline').querySelector('summary').textContent=`Hujjat bo‘limlari · ${rows.size}`
  for(const r of [...rows.values()].slice(0,100)){
    const d=node('details')
    d.append(node('summary',`${r.section||r.sub} · ${r.page}`),passage(r))
    const facts=samePageFacts(r)
    if(facts.length)d.append(node('small',facts.map(x=>x.text).join(' · ')))
    $('chapters').append(d)
  }
}
function pieces(reset=true){
  if(!index)return
  if(reset)limit=10
  const file=$('passageFile').value,term=normalize($('phrase').value)
  const rows=index.entries.filter(r=>(!file||String(r.file)===file)&&r.key.includes(term))
  set('pieceCount',`${Math.min(limit,rows.length)} / ${rows.length} parcha`)
  const list=$('pieces')
  if(reset)list.replaceChildren()
  for(const r of rows.slice(list.childElementCount,limit)){
    const el=node('p')
    el.append(node('small',cite(r)),node('span',r.text))
    list.append(el)
  }
  $('nextPieces').hidden=limit>=rows.length
}
function resetChat(){
  history=[];previous=null
  $('q').value=''
  set('status','');$('out').replaceChildren()
  controls()
}
function clear(){
  index=null;selected=[];visible=[]
  resetChat()
  for(const id of ['summary','engine','aiStatus','chapters','pieces','info'])set(id,'')
  $('passages').hidden=true;$('passages').open=false
  $('outline').hidden=true
  $('phrase').value=''
}
function load(kind){
  if(controller)return
  clear()
  run('Hujjat tahlili','info',async job=>{
    const pages=[],warnings=[]
    if(kind!=='file'){
      $('file').value=''
      $('file').dispatchEvent(new Event('change'))
    }
    if(kind==='demo'){
      const response=await fetch('./documents.json')
      if(!response.ok)throw Error('Namuna ochilmadi.')
      pages.push(...await response.json())
    }else if(kind==='paste'){
      const text=$('text').value.trim()
      if(!text)throw Error('Avval matn kiriting.')
      pages.push({title:'Kiritilgan matn',text,page:1})
    }else{
      const files=Array.from($('file').files)
      if(!files.length||files.length>6)throw Error('1 dan 6 tagacha fayl tanlang.')
      for(const [i,f] of files.entries()){
        job.signal.throwIfAborted()
        job.progress(f.name)
        try{
          const rows=await read(f,$('lang').value,job.progress,job.signal)
          const duplicate=files.filter(x=>x.name===f.name).length>1
          for(const row of rows)pages.push({...row,file:i,title:duplicate?`${i+1} · ${row.title}`:row.title})
        }catch(e){warnings.push(f.name+' — '+e.message)}
      }
    }
    job.signal.throwIfAborted()
    const result=indexPages(pages)
    if(!result.entries.length)throw Error(warnings.join(' ')||'Matn topilmadi.')
    index=result
    overview=languages(index,'auto').values().next().value==='uz'?outlineDigest(index):null
    const menu=$('passageFile')
    menu.replaceChildren(new Option('Barchasi',''))
    for(const [id,doc] of index.docs)menu.add(new Option(doc.title,id))
    const names=[...index.docs.values()].map(d=>d.title).join(', ')
    const n=new Set(index.entries.map(r=>JSON.stringify([r.file,r.page]))).size
    if(index.clipped)warnings.push('Hajm chegarasidan keyingi matn tahlilga kirmadi.')
    set('info',`${names} · ${n} sahifa · ${index.entries.length} parcha. ${warnings.join(' ')}`)
    $('passages').hidden=false
    $('paste').open=false
    $('examples').hidden=kind!=='demo'
    if(kind==='demo')$('q').value='Kitobni qaytarish muddati necha kun?'
    pieces();extract();showOutline()
  })
}
function record(question,verdict,refs,translation='',context=''){
  const el=node('article')
  el.append(node('strong',question,'question'))
  if(context)el.append(node('small','Oldingi mavzu · '+context))
  el.append(node('p',verdict,'verdict'))
  if(translation)el.append(node('p',translation,'translation'))
  for(const r of refs)el.append(passage(r))
  $('out').prepend(el)
  history.unshift({question,verdict,refs,translation,context})
  if(history.length>20){history.pop();$('out').lastElementChild.remove()}
  $('q').value=''
  set('status',`${history.length} / 20 · So‘nggi savol yuqorida`)
}
const verdicts={
  quote:'Bu jumla hujjatda uchraydi.',
  number:'Raqam eng yaqin parchaga mos kelmadi. Dalilni solishtiring.',
  polarity:'Inkor shaklida farq bor. Ma’noni solishtiring.',
  inspect:'Bog‘liq parcha topildi. Fikrni avtomatik tasdiqlash uchun dalil yetarli emas.'
}
function ask(verify=false){
  const question=$('q').value.trim()
  if(!question||!index||controller)return
  run(verify?'Fikr tekshirilmoqda':'Javob izlanmoqda','status',async job=>{
    let q=question,detail='',translation=''
    const langs=languages(index,$('source').value)
    const lang=[...langs.values()][0],target=$('target').value
    // Translation is opt-in. Short queries often have ambiguous language.
    if(target!=='original'&&target!==lang&&new Set(langs.values()).size===1&&languageOf(q)===target&&!verify){
      const converted=await translateOne(q,target,lang,job)
      if(!converted)throw Error('Savol tarjimasida raqamlar mos kelmadi. Asl tilda so‘rang.')
      q=converted
    }
    let hits=rank(index,q,verify?null:previous).filter(h=>supported(h,q))
    if($('semantic').checked&&hits.length){
      try{
        hits=await semanticRank(hits,q,job)
        detail=' · E5'
      }catch(e){
        job.signal.throwIfAborted()
        $('semantic').checked=false
        detail=' · E5 yuklanmadi, so‘zlar bo‘yicha qidirildi'
      }
    }
    if(verify){
      const exact=hits.find(h=>checkClaim(q,h.r.text)==='quote')
      if(exact)hits=[exact,...hits.filter(h=>h!==exact)]
    }
    const best=hits[0]
    if(!best){
      if(!verify)previous=null
      record(question,'Mos dalil topilmadi. Hujjatdagi atamalar bilan aniqroq so‘rang.',[])
      return
    }
    const text=best.r.text,from=langs.get(best.r.file)
    if(target!=='original'&&target!==from){
      try{
        const result=await translateOne(text,from,target,job)
        translation=result?'Tarjima · '+result:'Tarjima raqamlari mos kelmadi. Asl iqtibosni tekshiring.'
      }catch(e){
        job.signal.throwIfAborted()
        translation='Tarjima amalga oshmadi. Asl iqtibos saqlandi.'
      }
    }
    const verdict=verify?verdicts[checkClaim(q,text)]:'Eng mos iqtibos'
    const refs=topEvidence(hits)
    record(question,verdict+detail,refs,translation,best.linked?previous.question:'')
    if(!verify)previous={question:q,hit:best.r}
  })
}
function report(){
  const lines=['BigSummarizer',$('info').textContent,$('engine').textContent,$('aiStatus').textContent]
  const overviewText=$('summary').querySelector('.overview p')
  if(overviewText)lines.push(overviewText.textContent,...overview.chapters.map(x=>x.row.text+' · '+cite(x.row)))
  const evidence=rows=>rows.map(r=>[r.section,cite(r),r.text].filter(Boolean).join(' · '))
  for(const x of visible){
    const facts=x.text?[]:x.refs.filter(r=>r.lead&&r.section&&!r.fact).flatMap(samePageFacts)
    lines.push('',x.text,...evidence([...x.refs,...facts]))
  }
  for(const item of [...history].reverse()){
    lines.push('',item.question,item.verdict,item.translation,...evidence(item.refs))
  }
  const a=node('a')
  a.href=URL.createObjectURL(new Blob([lines.join('\n')],{type:'text/plain;charset=utf-8'}))
  a.download='BigSummarizer.txt'
  a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),5000)
}

$('file').onchange=()=>{if($('file').files.length)load('file')}
$('demo').onclick=()=>load('demo')
$('use').onclick=()=>load('paste')
$('form').onsubmit=e=>{e.preventDefault();ask()}
$('verify').onclick=()=>ask(true)
$('reset').onclick=resetChat
$('source').onchange=extract
$('target').onchange=()=>{extract();controls()}
$('generate').onclick=()=>model(true)
$('translate').onclick=()=>model(false)
$('save').onclick=report
$('phrase').oninput=$('passageFile').onchange=()=>pieces()
$('nextPieces').onclick=()=>{limit+=10;pieces(false)}
for(const b of modesUI)b.onclick=()=>{mode=b.dataset.mode;extract()}
for(const b of document.querySelectorAll('#examples button'))b.onclick=()=>{$('q').value=b.textContent;ask()}
controls()
load('demo')
