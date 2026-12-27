// A lightweight reading guide for the static site. All displayed evidence is verbatim.
// Apply the same term forms to Uzbek in both scripts without changing the citations.
import {tokens,searchForm} from './analysis.mjs'

const patterns={
  maqsad:/maqsad|vazifa|mo[l‘]jal|uchun (?:tashkil|yaratil|joriy|ishlab chiq)|objective|purpose|aims? to|цель/iu,
  natija:/natija|oshdi|kamaydi|pasaydi|qisqardi|osdi|samarador|result|finding|improv|reduc|результат/iu,
  cheklov:/cheklov|xatar|xavf|muammo|kamchilik|xato|yetishma|kamroq|risk|limit|challenge|риск|огранич/iu,
  talab:/\btalab(?:lar)?\b|kerak|lozim|\bshart\b|majbur|ilova (?:qil|et)|taqdim et|must|required|необходимо/iu,
  muddat:/muddat|\bsana\b|\d+[- ]\p{L}*gacha|deadline|due date|срок/iu,
  tavsiya:/tavsiya|keyingi|\breja\b|recommend|next step|рекоменд/iu
}
export const roles={maqsad:'Maqsad',natija:'Natija',cheklov:'E’tibor bering',talab:'Talab',muddat:'Muddat',tavsiya:'Tavsiya'}
export function classify(row){
  const key=searchForm(row.text)
  return Object.keys(patterns).find(k=>patterns[k].test(key)||patterns[k].test(row.text))
}
const rowKey=r=>JSON.stringify([r.file,r.page,r.section,r.sub])
const cause=/^(?:shu sabab(?:li|dan)?|shuning uchun|natijada|shu bois|shundan song|buning natijasida|therefore|as a result|consequently|for this reason|поэтому|в результате)(?:[ ,]|$)/iu
const why=q=>/\b(?:nega|nima (?:uchun|sababdan)|sababi|why)\b|почему/iu.test(searchForm(q))||/почему/iu.test(q)
export function connectedRows(view,row,q){
  const entries=view.all||view.entries
  const previous=entries[row.i-1],after=entries[row.i+1]
  const ok=r=>r&&r.narrative&&!r.repeat&&rowKey(r)===rowKey(row)
  const result=r=>cause.test(searchForm(r.text))||cause.test(r.text)
  if(!why(q))return [row]
  if(ok(previous)&&result(row))return [previous,row]
  if(ok(after)&&(result(after)||/^(?:chunki|sababi|because|потому что) /iu.test(after.text)))return [row,after]
  return [row]
}

// The document's own statements fill the guide. Distinct roles take priority
// in a short single-document view, while a multi-document view keeps every file.
export function guide(view,rows){
  if(view.docs.size!==1||!rows.length)return rows
  const ordered=[...rows,...view.pool]
  const seen=new Set(),chosen=[]
  const add=r=>{
    if(r&&!seen.has(r.key)&&chosen.length<Math.max(4,rows.length)){
      seen.add(r.key)
      chosen.push(r)
    }
  }
  add(rows[0])
  for(const type of ['natija','muddat','talab','cheklov','tavsiya']){
    if(!chosen.some(r=>classify(r)===type))add(ordered.find(r=>classify(r)===type))
  }
  rows.forEach(add)
  return chosen
}
const scopeHint=/^(?:ushbu |bu |shu |mazkur |dastur(?:ning)? |loyiha(?:ning)? |hujjat(?:ning|da|dagi)? |pdf(?:da|dagi)? |fayl(?:da|dagi)? |uning |asosiy |eng |muhim |qanday |qanaqa |qaysi |nima )*/
const roleQuery=/^(maqsad|vazifa|natija|xulosa|talab|shart|muammo|xatar|xavf|cheklov|kamchilik|muddat|tavsiya)(?:i|si|lar|lari|larni|larini)?(?: (?:nima|bor|qanday|qanaqa|nimalar|ayt|ayting|korsating|sanab|bering|qaysilar|qachon|qancha))*$/
const equivalent={vazifa:'maqsad',xulosa:'natija',shart:'talab',muammo:'cheklov',xatar:'cheklov',xavf:'cheklov',kamchilik:'cheklov',cheklov:'cheklov'}
const filesNeeded=/ilova (?:qil|et)|taqdim et|hujjat.{0,80}(?:kerak|talab|shart|lozim)|required documents|attach(?:ed)?\b/iu
const closingDate=/\d+[- ]\p{L}*gacha|oxirgi (?:kun|sana)|qabul (?:muddat|qilinadi)|yakunlanadi|deadline|due date/iu
const price=/bepul|pullik|tolov|narxi|qiymati|\d\s*som|\b(?:free|cost|fee)\b/iu
const topicWords=new Set(['ariza','hujja','kerak','uchun','bilan','qil','qancha','qanda','qachon','menga','ayt','nega','sabab','nima','topsh','qabul','bolad','talab','pul','pulli','narx','bepul','tolov','turad','berin','ilova','zarur','qilin'])

export function directReading(view,question,prior){
  const s=searchForm(question).replace(/[?.!,]+$/,'').trim()
  const role=roleQuery.exec(s.replace(scopeHint,''))?.[1]
  const clean=view.pool.filter(r=>r.narrative&&!r.noise&&!r.repeat)
  if(role){
    const type=equivalent[role]||role
    const rows=clean.filter(r=>classify(r)===type)
    if(rows.length)return {title:roles[type],rows:rows.slice(0,3)}
  }
  if(prior&&/^(?:nega|nima uchun|sababi nima|why)$/.test(s)&&view.entries.some(r=>r.i===prior.hit.i)){
    const rows=connectedRows(view,prior.hit,s)
    if(rows.length>1)return {title:'Sabab va natija',rows}
  }
  // Require a matching subject in addition to a place or a problem.
  const location=/qaysi (?:shahar|viloyat|hudud|tuman)|qayerda/.test(s)
  const concern=/muammo|xavf|kamchilik|cheklov/.test(s)
  if(location||concern){
    const query=tokens(s).filter(t=>!['shaha','viloy','qayer','hudud','tuman','muamm','xavf','kamch','chekl','amal','oshir'].includes(t))
    const locationWord=/(?:^|\s)\p{Lu}[\p{Ll}‘’ʻ']{2,}(?:da|dagi|дан|даги|да)\b/u
    const rows=clean.filter(r=>location?locationWord.test(r.text):classify(r)==='cheklov')
      .filter(r=>{
        const terms=tokens(searchForm(r.section+' '+r.text))
        return query.length&&query.every(t=>terms.includes(t))
      })
    if(rows.length)return {title:location?'Joy haqida':'E’tibor bering',rows:rows.slice(0,2)}
  }
  const requires=/qanday hujjat|qaysi hujjat|hujjat\w* (?:kerak|zarur)|nima\w* (?:kerak|ilova|zarur)|talab qilin/.test(s)
  const deadline=/qachongacha|oxirgi (?:kun|sana)|qachon (?:yopil|tugay|yakunlan)|deadline/.test(s)
  const cost=/pullik|bepul|tolov|qancha turadi/.test(s)
  if(!requires&&!deadline&&!cost)return null
  const pattern=cost?price:deadline?closingDate:filesNeeded
  const query=tokens(s).filter(t=>!topicWords.has(t)&&!/^qacho|yopil|^oxirg|^tugay|^sana/.test(t))
  const scoped=/\bariza/.test(s)
  const slots=clean.filter(r=>pattern.test(searchForm(r.text))).map(r=>{
    const text=searchForm([r.section,r.sub,r.text].join(' '))
    const terms=new Set(tokens(text))
    const count=query.filter(t=>terms.has(t)).length
    const specific=!cost||!scoped||/\bariza/.test(searchForm(r.text))
    return {r,count,ok:specific&&(!scoped||/\bariza/.test(text))&&(!query.length||count>0)}
  }).filter(x=>x.ok).sort((a,b)=>b.count-a.count)
  if(!slots.length)return cost?{missing:true}:null
  const best=slots.filter(x=>x.count===slots[0].count)
  return {title:cost?'To‘lov haqida':deadline?'Muddat':'Kerakli hujjatlar',rows:best.slice(0,3).map(x=>x.r)}
}

// Pairs have to come from the same file and page. No generated causal relation.
export function contextAnswer(view,refs,q){
  if(!refs.length)return []
  return connectedRows(view,refs[0],q)
}
export function figure(text){
  return text.match(/\b\d{1,2}[- ]\p{L}{3,}gacha|\b\d+(?:[ \u00a0\u202f]\d{3})*(?:[.,]\d+)?\s*(?:%|foiz\p{L}*|ta\b|mln|million|milliard|so[‘’ʻ']m|kun\p{L}*|soat\p{L}*|oy\b|days?\b|hours?\b|years?\b|percent\b|дней|лет)/iu)?.[0]||''
}
