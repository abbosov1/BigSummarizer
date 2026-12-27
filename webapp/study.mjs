import {normalize,searchForm,rank,supported,summarize,isFollow} from './analysis.mjs'
import {classify,directReading,figure} from './reading.mjs'
export {classify,roles} from './reading.mjs'

const groupKey=r=>JSON.stringify([r.file,r.page,r.section,r.sub])
const useful=r=>r&&!r.noise&&!r.heading&&!r.repeat&&r.text.length>=3
const numbered=/\d+(?:[.,]\d+)?\s*(?:%|foiz|ta\b|ming|mln|million|milliard|kun|oy\b|yil|soat|km|kg|gb|mb|USD|so[‘’ʻ']m|days?|years?|hours?|дней|лет)/iu
export function scope(index,file='',page=null){
  if(file===''&&!page)return index
  const keep=r=>(file===''||String(r.file)===file)&&(!page||r.page===page)
  const entries=index.entries.filter(keep)
  const docs=new Map([...index.docs].filter(([id])=>entries.some(r=>r.file===id)))
  return {entries,docs,pool:index.pool.filter(keep),clipped:index.clipped,all:index.all||index.entries}
}
export function pageIntent(query){
  const match=query.match(/(?:^|\s)(?:(\d{1,4})\s*[-–]?\s*(?:sahifa|bet|varaq|саҳифа|бет|варақ)\p{L}*|(?:page|стр(?:аница)?\.?)\s*(\d{1,4}))(?=\s|[?!.,]|$)/iu)
  return match?{page:Number(match[1]||match[2]),q:query.replace(match[0],' ').trim()}:{page:null,q:query}
}
const overview=/^(?:(?:ushbu|bu|shu|buni|shuni|menga|iltimos|butun|mazkur|qisqa(?:cha)?|sodda|oddiy|tilda|qilib|pdf|matn|fayl|hujjat|kitob|maqola|mavzu|sahifa)(?:ni|da|ning|niyam)?\s*)*(?:nima(?:lar)? haqida|nimalar (?:bor|deyilgan|yozilgan)|nima (?:deyilgan|yozilgan)|tushuntir(?:ing|ib ber(?:ing)?)?|izohlab ber(?:ing)?|mazmuni(?:ni)?|xulosa(?:si|sini)?|asosiy (?:goya|fikr|mazmun|mavzu|xulosa)\p{L}*|summari[sz]e|what is (?:this|the document) about|о чем документ)(?:\s+(?:nima|qil(?:ing)?|ber(?:ing)?|ayt(?:ing)?|qanday|tushuntirib ber(?:ing)?))*[?.!]*$/iu
export function readingIntent(q){
  const s=searchForm(q).replace(/\bmanga\b/g,'menga').replace(/\bnma/g,'nima')
    .replace(/\b(pdf|matn|kitob|fayl|hujjat)di\b/g,'$1ni')
    .replace(/\s+haqida\s+(?:gap ketgan|gap bor|gapirilgan|yozilgan ekan)\b/g,' haqida')
  if(!s||overview.test(s)||overview.test(normalize(q)))return 'overview'
  if(/^(?:eng |asosiy |muhim |qanday |qaysi |hujjatdagi )*(?:raqamlar(?:ni)?|sonlar(?:ni)?|key figures|numbers)\b/i.test(s))return 'figures'
  return ''
}
// A number next to the requested noun is stronger than a general paraphrase.
// Highlight the original span and keep qualifiers (e.g. "ko‘pi bilan") in view.
export function quantityAnswer(valid,q){
  const ask=searchForm(q)
  if(!valid.length||/\b(?:nega|sabab|farq|solishtir|va|yoki|nimaga|nima uchun)\b/.test(ask))return null
  const noun=ask.match(/\b(?:nechta|necha|qancha)\s+(\p{L}+)/u)?.[1]
  if(!noun)return null
  const base=s=>s.length>4?s.replace(/(?:lar)?(?:ning|dan|ni|ga|da|gacha|lar|ini|iga|ida)$/,''):s
  const matches=r=>[...r.text.matchAll(/\d+(?:[ \u00a0\u202f]\d{3})*(?:[.,]\d+)?\s*[-–]?\s*(?:(?:ta|та)(?:gacha|dan|гача|дан)?\s+)?(%|[\p{L}‘’ʻʼ']+)/gu)]
    .filter(x=>base(searchForm(x[1]))===base(noun)||x[1]==='%'&&base(noun)==='foiz')
  const top=valid[0],found=matches(top.r)
  if(found.length!==1||top.score<.86||top.shared<Math.min(2,top.terms))return null
  if(valid.slice(1,5).some(h=>h.score>=top.score-.10&&matches(h.r).length))return null
  return {text:top.r.text,mark:found[0][0],refs:[top.r]}
}
export function keyFacts(index){
  const seen=new Set()
  const rows=index.entries.filter(r=>useful(r)&&r.text.length<300&&
    (numbered.test(r.text)||r.fact&&/\d/.test(r.text)||/\d{1,2}[- ]\p{L}{3,}gacha/iu.test(r.text)))
  return rows.sort((a,b)=>Number(b.fact)-Number(a.fact)||a.i-b.i).filter(r=>{
    if(seen.has(r.key))return false
    seen.add(r.key)
    return true
  })
}
export function suggestions(index){
  const names=[...new Set(index.entries.filter(r=>r.heading&&!r.noise&&!r.repeat&&r.text.length>=4&&r.text.length<=45&&
    !/[?↗.!]|^\d+$/.test(r.text)).map(r=>r.text))]
  const prompts=[]
  if(names.length)prompts.push(names[0]+' haqida nima deyilgan?')
  if(keyFacts(index).length)prompts.push('Muhim raqamlarni ko‘rsating')
  if(names.length>1)prompts.push(names.at(-1)+' haqida nima deyilgan?')
  for(const [key,label] of Object.entries({muddat:'Qanday muddatlar bor?',cheklov:'Qanday cheklovlar bor?',natija:'Asosiy natijalar qanday?',talab:'Qanday talablar bor?'})){
    if(index.pool.some(r=>normalize(r.text).includes(key)))prompts.push(label)
  }
  prompts.push('Hujjatni sodda tilda tushuntirib ber')
  return prompts.slice(0,3)
}
export function digestRows(index,mode){
  const selected=summarize(index,mode)
  if(!selected.length)return keyFacts(index).slice(0,6)
  return selected
}
// A deadline can be lost when the model compresses the rest of the document.
// Carry across one explicit condition verbatim, marked separately from generated prose.
export function withCondition(lines,index){
  if(!lines.length)return lines
  const seen=new Set(lines.flatMap(line=>line.refs.map(r=>r.i)))
  const dates=/\b\d{1,2}[- ]\p{L}{3,}gacha\b|\b(?:muddat\p{L}*|deadline|due date)\b.*\d|\bby \d{1,2} [a-z]{3,}/iu
  const required=/\b(?:shart|majburiy|talab etiladi|lozim|must|required)\b/iu
  const rows=index.pool.filter(r=>r.text.length<=220&&r.narrative)
  const row=rows.find(r=>dates.test(r.text))||rows.find(r=>required.test(r.text))
  if(!row||seen.has(row.i))return lines
  const value=row.text.match(/\d+/)?.[0]
  if(value&&lines.some(l=>l.text.match(/\d+/g)?.includes(value)))return lines
  return [...lines,{text:row.text,refs:[row],heading:dates.test(row.text)?'Muddat · Asl matn':'Talab · Asl matn'}]
}
// Give the model the purpose, findings and conditions before secondary details.
// Retain at least one passage from each available file whenever space permits.
export function overviewRows(rows){
  const first=new Map(),pages=new Map()
  for(const r of rows){
    if(!first.has(r.file))first.set(r.file,r)
    const key=JSON.stringify([r.file,r.page,r.section])
    if(!pages.has(key))pages.set(key,r)
  }
  const highlights=['natija','muddat','cheklov','talab','tavsiya']
    .map(role=>rows.find(r=>classify(r)===role)).filter(Boolean)
  return [...new Set([...first.values(),...highlights,...pages.values(),...rows])]
}
// Keep sentence, heading and file identity together. Source IDs never come from filenames.
export function packEvidence(index,rows,around=true){
  const used=new Set(),groups=[]
  let room=around?2300:3700
  const all=index.all||index.entries
  // Keep the ending in view even when a detailed summary has more than 12 excerpts.
  const sample=!around&&rows.length>12?
    Array.from({length:12},(_,i)=>rows[Math.round(i*(rows.length-1)/11)]):rows
  for(const r of (around?sample:overviewRows(sample))){
    if(used.has(r.i))continue
    const refs=[r]
    const label=[r.section,r.sub].filter(Boolean).join(' · ').slice(0,120)
    let size=label.length+r.text.length
    if(around)for(const i of [r.i+1,r.i-1]){
      const x=all[i]
      if(!useful(x)||groupKey(x)!==groupKey(r)||used.has(i)||size+x.text.length>540)continue
      size+=x.text.length+1
      refs.push(x)
    }
    refs.sort((a,b)=>a.i-b.i)
    const text=[label,refs.map(x=>x.text).join(' ')].filter(Boolean).join(' — ')
    if(text.length>room)continue
    room-=text.length
    refs.forEach(x=>used.add(x.i))
    groups.push({text,refs,anchor:r})
    if(groups.length===(around?6:12))break
  }
  return groups
}

export async function local(data,signal,partial){
  const res=await fetch('/local/read',{method:'POST',headers:{'Content-Type':'application/json','X-BigSummarizer':'1',Accept:partial?'application/x-ndjson':'application/json'},
    body:JSON.stringify(data),signal,credentials:'omit',redirect:'error'})
  if(!res.ok)throw Error('Lokal model javob bermadi.')
  if(!res.headers.get('content-type')?.includes('ndjson'))return res.json()
  const reader=res.body.pipeThrough(new TextDecoderStream()).getReader()
  let pending=''
  while(true){
    const {value,done}=await reader.read()
    if(done)throw Error('AI bilan aloqa uzildi.')
    const parts=(pending+value).split('\n')
    pending=parts.pop()
    for(const line of parts){
      const update=JSON.parse(line)
      if(update.done)return update
      if(!signal.aborted)partial(update.lines)
    }
  }
}
export async function explain(index,rows,options,signal,partial){
  const groups=packEvidence(index,rows,!options.overview)
  if(!groups.length)return {lines:[]}
  const attach=lines=>lines.map(line=>({
    text:line.text,refs:line.refs.flatMap(i=>groups[i].refs),anchor:groups[line.refs[0]].anchor
  }))
  const reply=await local({...options,task:'explain',texts:groups.map(g=>g.text)},signal,
    partial?lines=>partial(attach(lines)):null)
  return {absent:reply.absent,lines:attach(reply.lines)}
}

// Cache embeddings only on the active index in this tab. Include other-language
// and paraphrased passages even when no word matched the query.
function chunks(index){
  if(index.chunks)return index.chunks
  const out=[]
  for(const row of index.entries){
    if(!useful(row))continue
    const last=out.at(-1)
    if(last&&groupKey(last.rows[0])===groupKey(row)&&last.text.length+row.text.length<425){
      last.rows.push(row)
      last.text+=' '+row.text
    }else out.push({rows:[row],text:[row.section.slice(0,100),row.text].filter(Boolean).join(' — ')})
  }
  return index.chunks=out
}
export async function denseSearch(index,q,ranked,job){
  let docs=chunks(index)
  const byId=new Map(ranked.map(h=>[h.r.i,h]))
  if(docs.length>200){
    const first=docs.map(d=>({d,score:Math.max(...d.rows.map(r=>byId.get(r.i)?.score||0))}))
      .sort((a,b)=>b.score-a.score).slice(0,120).map(x=>x.d)
    docs=[...new Set([...first,...Array.from({length:80},(_,i)=>docs[Math.floor(i*docs.length/80)])])]
  }
  const missing=docs.filter(d=>!d.vector)
  for(let i=0;i<missing.length;i+=32){
    const batch=missing.slice(i,i+32)
    job.progress('Ma’nosi yaqin parchalar · '+(i+1)+' / '+missing.length)
    const {vectors}=await local({task:'passage',texts:batch.map(d=>d.text)},job.signal)
    batch.forEach((d,j)=>d.vector=vectors[j])
  }
  const {vectors:[v]}=await local({task:'query',texts:[q]},job.signal)
  const scored=docs.map(d=>({d,sim:d.vector.reduce((s,x,i)=>s+x*v[i],0)/1e8}))
    .sort((a,b)=>b.sim-a.sim)
  const candidates=[]
  for(const {d,sim} of scored.slice(0,10)){
    const hits=d.rows.map(r=>byId.get(r.i)).filter(Boolean)
    const hit=hits.sort((a,b)=>b.score-a.score)[0]
    if(!hit&&sim<.77)continue
    candidates.push({r:hit?.r||d.rows[0],sim,score:(hit?.score||0)+Math.max(0,sim-.7)*2})
  }
  return candidates.sort((a,b)=>b.score-a.score)
}
export function retrieve(index,q,previous){
  const hits=rank(index,q,previous)
  const valid=hits.filter(h=>supported(h,q))
  return {hits,valid,follow:Boolean(previous&&isFollow(q))}
}

// Search each file independently so a match in one document cannot crowd out the others.
export function comparison(view,q){
  if(view.docs.size<2||!/(?:solishtir|taqqosla|compare|сравни)/iu.test(q))return null
  const topic=searchForm(q).replace(/(?:solishtir|taqqosla|compare|sravni)\w*|(?:barcha |ikkala |har bir |ikki )?(?:hujjat|fayl|pdf|document|file)(?:lar|s)?(?:dagi|ning|ni|da)?\b|[?!.,]/g,' ').trim()
  const lines=[]
  for(const [id,doc] of view.docs){
    const one=scope(view,String(id))
    const direct=topic&&directReading(one,topic)
    const found=topic?direct?.rows?.[0]||(!direct?.missing&&retrieve(one,topic).valid[0]?.r):digestRows(one,'short')[0]
    lines.push(found?{heading:doc.title,text:found.text,refs:[found],mark:figure(found.text)}:
      {heading:doc.title,text:'Bu faylda mos dalil topilmadi.',refs:[]})
  }
  return lines
}
