// The evidence index is independent of model downloads and the DOM.
const ignore=new Set(('bir bilan qachon necha nechta qanday qiladi ega nima uchun biladi ishlaydi yana mumkin yoki nima qaysi qancha bormi haqida ham uchun edi va uni bu shu esa hamda bor buni qay degan ayt u the an a what why how does can and from are is of it to in did do where when which tell about at for this that on by has have i we he she his her they their who was и не на как это по из в во ли о или для от когда что сколько можно есть он она где какой какие этот этим').split(/\s+/))
export const normalize=s=>s.normalize('NFKC').toLowerCase().replace(/[‘’ʻʼ'`]/gu,'').replace(/\s+/g,' ').trim()
// Normalize a copy for matching only. Keep the source script and text for quotes.
const cyrillic=new Map([...'абвгдеёжзийклмнопрстуфхцчшщъыьэюяўқғҳ'].map((c,i)=>
  [c,'a b v g d e yo j z i y k l m n o p r s t u f x ts ch sh sh - i - e yu ya o q g h'.split(' ')[i]]))
export function searchForm(s){
  return normalize(s).replace(/(^|[\sаеёиоуэюя])е/g,'$1ye').replace(/[а-яёўқғҳ]/gu,c=>cyrillic.get(c)==='-'?'':cyrillic.get(c))
}
const lex=s=>normalize(s).match(/\p{L}[\p{L}\p{N}]*|\d+(?:[.,]\d+)*/gu)||[]
// Keep short stems when common Uzbek case endings exceed the usual prefix window.
function stem(word){
  if(/^\d/.test(word))return word
  if(word.length>=5&&word.length<=10){
    const base=word.replace(/(?:lar)?(?:ning|dan|ni|ga|da|ini|iga|ida|lari|lar|i)$/,'')
    if(base.length>=3)return base.slice(0,5)
  }
  return word.slice(0,5)
}
export const tokens=s=>[...new Set(lex(s).filter(t=>!ignore.has(t)&&t.length>1).map(stem))]
const command=/(?:\b(?:bosing|tanlang|yuklang|oching|kiriting|solishtiring|tekshiring|ko‘ring|ishga tushiring|click|choose|select|upload|open|enter|нажмите|выберите)\b)/iu
const meta=/(?:↗|https?:\/\/|(?:^|\s)(?:www\.|localhost:|127\.0\.0\.1|\.\/|\/(?:media|home|usr)\/)|\bgit\s+[0-9a-f]{6,}|\bport\s+\d{3,5}\b|\b[A-Z_]{3,}=\S+|^(?:[\s\d./–-]+|(?:page|sahifa|стр\.)\s*\d+)$)/iu
const important=/natija|xulosa|aniqla|o‘sdi|oshdi|kamaydi|aniqlik|asosiy|muddat|risk|results?|conclu|increase|reduc|found|findings?|итог|вывод|результат|снизил|увелич/iu
const caution=/cheklov|chegara|ehtiyot|xavf|kamchilik|xato|o‘tkazib|kafolat|xatar|yetarli emas|tasdiqlanmagan|risk|limit|uncertain|caution|failure|риск|огранич|ошиб/iu
// Discard document-administration boilerplate only from summary candidates, not evidence.
const boilerplate=/^(?:this document (?:is|was) (?:provided|prepared) for general (?:information|reference)|(?:the |this )document (?:was updated|has been updated)|ushbu hujjat umumiy ma[‘’ʻʼ']?lumot uchun tayyorlangan|hujjat yangilandi|hisobot yakunlandi|настоящий документ подготовлен для общего ознакомления|документ был обновлён)[.!]?$/iu
const decision=/\b(?:registration (?:closes|ends)|deadline|due date|not charged|free of charge|no fee|must not|not approved|muddati|to[‘’ʻʼ']?lov olinmaydi|to[‘’ʻʼ']?lov talab qilinmaydi|bepul|taqiqlanadi|tasdiqlanmagan)\b|регистраци.{0,20} (?:заканчивается|закрывается)|крайний срок|не требует оплаты|бесплатн|не одобрен/iu
// Specific constraints and outcomes deserve priority over administrative introductions.
// Match on normalized text to tolerate Uzbek apostrophes and typography.
function concreteSalience(text){
  const s=normalize(text)
  const constraint=/(?:^|[^\p{L}])(?:must|shall|required|cannot|not|never|prohibited|forbidden|without|nedostupno|kerak|lozim|shart|emas|yoq|taqiqlanadi|не|нет|нельзя|запрещен\p{L}*|обязан\p{L}*|необходим\p{L}*|без)(?!\p{L})|(?:maydi|magan|madi)(?!\p{L})/iu.test(s)
  const quantity=/(?:\d+(?:[.,]\d+)?\s*(?:%|°\s*[cf]|(?:days?|weeks?|months?|hours?|minutes?|years?|dollars?|usd|eur|kun\p{L}*|hafta\p{L}*|oy\p{L}*|soat\p{L}*|daqiqa\p{L}*|foiz|som|nafar|дн\p{L}*|день|недел\p{L}*|месяц\p{L}*|час\p{L}*|минут\p{L}*|руб\p{L}*|человек|рабоч\p{L}*\s+дн\p{L}*|участник\p{L}*))(?!\p{L}))/iu.test(s)
  return 1.25*Number(constraint)+.9*Number(quantity)
}
const numbered=/^\s*(?:\d{1,3}[.)]|[-•▪*])\s+/
export function splitText(text,fragmentIndices=null){
  // A dot inside a number, hostname or version is not a sentence boundary.
  const chunks=text.match(/.+?(?:[.!?…]+[”"’»)]*(?=\s|$)|$)/gu)||[]
  const parts=[]
  for(let line of chunks){
    line=line.trim()
    if(!line)continue
    let fractured=false
    if(parts.length&&/(?:\b(?:dr|mr|mrs|e\.g|i\.e|prof|etc|e\.g|vs)|^\d{1,3})\.$/iu.test(parts.at(-1))){
      fractured=fragmentIndices?.delete(parts.length-1)||false
      line=parts.pop()+' '+line
    }
    while(line.length>650){
      const i=line.lastIndexOf(' ',650)
      const cut=i>300?i:650
      fractured=true
      fragmentIndices?.add(parts.length)
      parts.push(line.slice(0,cut));line=line.slice(cut).trimStart()
    }
    if(line){
      if(fractured)fragmentIndices?.add(parts.length)
      parts.push(line)
    }
  }
  return parts
}
export function languageOf(text){
  const s=normalize(text).slice(0,5000)
  if((s.match(/[а-яё]/giu)||[]).length>(s.match(/[a-z]/gi)||[]).length)return 'ru'
  const words=lex(s)
  const uz=words.filter(w=>/^(?:va|yoki|oz|uchun|bu|bir|shu|bilan|har|mumkin|emas|ozbekcha|ham|ta|esa|kun|sahifa)$|(?:adi|lar|gan|ning|ligi|moqda|ishni|ildi|gacha|dagi|dan|ladi)$/.test(w)).length
  const en=words.filter(w=>/^(?:the|is|it|of|to|a|for|this|was|were|by|at|in|are|have|an|and|from|can|with|on|or|how|what)$/.test(w)).length
  return uz>en?'uz':'en'
}
function rawBlocks(page){
  if(page.blocks?.length)return page.blocks
  return page.text.split(/\n+/).map(t=>{
    const text=t.trim()
    const heading=/^#{1,6}\s/.test(text)||(/^[\p{Lu}\d \-]{5,70}$/u.test(text)&&/\p{L}/u.test(text))
    if(/^#{1,2}\s/.test(text))return {kind:'title',text:text.replace(/^#+\s/,'')}
    return {kind:heading?'heading':'text',text:text.replace(/^#{1,6}\s/,'')}
  })
}
export function indexPages(pages,capacity=180000){
  const entries=[],docs=new Map(),repetitions=new Map()
  let left=capacity,clipped=false
  for(const page of pages){
    if(left<=0){clipped=true;break}
    const file=page.file??page.title
    if(!docs.has(file))docs.set(file,{title:page.title,major:'',sub:'',titles:new Set(),slot:0,used:0})
    const doc=docs.get(file)
    clipped||=!!page.truncated
    let lead=true
    for(const block of rawBlocks(page)){
      if(left<=0){clipped=true;break}
      const text=block.text.trim().replace(/\u00ad/g,'')
      if(!text)continue
      // Never expose a partial block as a quote, fact, heading or search result.
      if(text.length>left){left=0;clipped=true;break}
      left-=text.length+1
      // A linked row heading in an exported report often precedes several table cells.
      const tableLabel=text.match(/^([\p{L}][\p{L}\d ’‘\-]{2,54})\s*↗(?:\s+[a-f0-9]{7,12}\s*↗)?$/iu)
      if(tableLabel){doc.sub=tableLabel[1].trim();continue}
      const title=block.kind==='title'&&!/^\d+(?:[., ]\d+)*\s*(?:mln|s|%|gb|mb)?$/i.test(text)
      const heading=block.kind==='heading'||title
      if(title&&!meta.test(text)){
        doc.major=text;doc.sub='';doc.titles.add(text);doc.used=0;doc.slot++
      }else if(heading&&!meta.test(text)){doc.sub=text}
      const fragmentIndices=new Set()
      for(const [partIndex,part] of (block.kind==='fact'&&text.length<=650?[text]:splitText(text,fragmentIndices)).entries()){
        const words=tokens(part),key=normalize(part)
        if(!key)continue
        const noise=block.kind==='margin'||meta.test(part)||(block.kind!=='fact'&&((part.includes('·')&&lex(part).length<10&&!/[.!]$/.test(part))||(part.includes('·')&&(/\b(?:v\d+\.\d+|git|port)\b|\d{1,3}\s*\/\s*\d{1,3}|\d\d\.\d\d\.\d{4}/i.test(part)||/^\d+\s*·/.test(part)))||/^[^\p{L}]*$/u.test(part)))
        const fact=block.kind==='fact'
        const narrative=!fact&&!heading&&!noise&&!/[?]$/.test(part)&&words.length>=2&&part.length>=12&&part.length<=510&&
          (lex(part).length>=10||/[.!]$/.test(part)||numbered.test(part))&&!/^[\p{Lu}\d \-·]+$/u.test(part)
        if(narrative&&doc.used>=3500){doc.slot++;doc.used=0}
        const row={i:entries.length,major:title,title:page.title,page:page.page,file,text:part,words,key,noise,heading,narrative,fact,
          claimFragment:fragmentIndices.has(partIndex),section:doc.major,sub:doc.sub,topic:new Set(tokens(doc.major+' '+doc.sub)),group:JSON.stringify([file,doc.slot]),lead}
        entries.push(row)
        if(narrative){lead=false;doc.used+=part.length}
        const scope=JSON.stringify([file,key])
        if(!repetitions.has(scope))repetitions.set(scope,new Set())
        repetitions.get(scope).add(page.page)
      }
    }
  }
  const unique=new Set(),pool=[]
  for(const r of entries){
    const id=JSON.stringify([r.file,r.key])
    r.repeat=repetitions.get(id).size>=3
    if(r.narrative&&!r.repeat&&!unique.has(id)){pool.push(r);unique.add(id)}
  }
  // Short notes and tables can lack sentence punctuation. Do not invent prose.
  for(const file of docs.keys()){
    if(pool.some(r=>r.file===file))continue
    const candidates=entries.filter(r=>r.file===file&&!r.noise&&!r.heading&&!r.repeat&&r.text.length<=350&&r.words.length)
    pool.push(...candidates)
  }
  return {entries,docs,pool,clipped}
}

function overlap(words,set){
  let n=0
  for(const w of words)if(set.has(w))n++
  return n
}
function relevance(row,df,total){
  const n=row.words.length
  const central=row.words.reduce((v,w)=>v+Math.min(1,Math.log(df.get(w)||1)/Math.log(2+total)),0)/Math.max(1,n)
  const label=row.sub+' '+row.text
  return central+Number(row.lead)*.7-Number(command.test(row.text))*2.7+Number(important.test(label))*.62+Number(decision.test(row.text))*1.15+concreteSalience(row.text)+
    Number(/\d/.test(row.text))*.3+Number(/[.!]$/.test(row.text))*.45-
    Math.max(0,n-24)*.09-Number(numbered.test(row.text))*.18-Number(row.text.length<28)*.4
}
function groups(rows){
  const map=new Map()
  for(const r of rows){
    if(!map.has(r.group))map.set(r.group,[])
    map.get(r.group).push(r)
  }
  return [...map.values()]
}
export const modes={short:'Qisqa',medium:'O‘rtacha',detailed:'Batafsil',professional:'Professional'}
export function summarize(index,mode='short'){
  const {docs}=index
  const meaningfulFiles=new Set(index.pool.filter(r=>!boilerplate.test(r.text)).map(r=>r.file))
  const pool=index.pool.filter(r=>!meaningfulFiles.has(r.file)||!boilerplate.test(r.text))
  if(!pool.length)return []
  const df=new Map()
  for(const r of pool)for(const w of r.words)df.set(w,(df.get(w)||0)+1)
  // Map stage. Keep a bounded mix of leads, findings and caveats for each section.
  const candidates=[]
  for(const chunk of groups(pool)){
    const local=chunk.map(r=>({r,score:relevance(r,df,pool.length)})).sort((a,b)=>b.score-a.score||a.r.i-b.r.i)
    const shortlist=local.slice(0,8)
    for(const test of [x=>caution.test(x.r.text),x=>important.test(x.r.text),x=>x.r.lead]){
      const x=local.find(test)
      if(x&&!shortlist.includes(x))shortlist.push(x)
    }
    candidates.push(...shortlist)
  }
  // Reduce stage. Keep representation across files, then sections, without near duplicates.
  const picked=[],seen=new Set(),files=new Set(),topics=new Set()
  const cap={short:4,medium:8,detailed:22,professional:10}[mode]||4
  const ratio={short:.46,medium:.72,detailed:1,professional:.8}[mode]||.46
  const bound=Math.max(docs.size,Math.min(cap,Math.ceil(index.pool.length*ratio)))
  // Lexical near-duplicates can still report different amounts, dates, signs or
  // opposite outcomes. Keep the redundancy penalty, but do not discard those
  // candidates solely for overlapping words. This is not a full entailment test.
  const signatures=new Map(candidates.map(({r})=>[r.i,JSON.stringify([numbers(r.text),hasNegation(claimText(r.text))])]))
  function pick(test,role){
    let best=null,max=-Infinity
    for(const {r,score} of candidates){
      if(seen.has(r.i)||!test(r))continue
      let sim=0,similarFacts=false
      for(const p of picked){
        const n=overlap(r.words,p.set)
        const similarity=n/(p.set.size+r.words.length-n)
        sim=Math.max(sim,similarity)
        if(similarity>.78&&signatures.get(r.i)===signatures.get(p.i))similarFacts=true
      }
      if(similarFacts&&files.has(r.file))continue
      const key=r.section||r.group
      const adjusted=score-sim*1.8+(topics.has(key)?0:2.5)
      if(adjusted>max){max=adjusted;best=r}
    }
    if(!best)return false
    seen.add(best.i);files.add(best.file);topics.add(best.section||best.group)
    picked.push({...best,set:new Set(best.words),role})
    return true
  }
  for(const file of docs.keys()){
    const start=pool.find(x=>x.file===file&&x.lead)
    if(!start||!start.section||!pick(r=>r.i===start.i&&!command.test(r.text),'overview'))pick(r=>r.file===file,'overview')
  }
  if(mode!=='professional'&&docs.size===1){
    const heads=pool.filter(x=>x.lead&&x.section&&x.section!==picked[0]?.section)
    const byTitle=[...new Set(heads.map(x=>x.section))]
    if(byTitle.length>2){
      const count=Math.min(bound-picked.length,byTitle.length)
      for(let i=0;i<count;i++){
        const name=byTitle[count===1?0:Math.round(i*(byTitle.length-1)/(count-1))]
        pick(r=>r.section===name,'body')
      }
    }
  }
  if(mode==='professional'){
    for(const role of ['result','risk','next']){
      const test={result:r=>!caution.test(r.text)&&(important.test(r.text)||/\d/.test(r.text)),risk:r=>caution.test(r.text),next:r=>/keyingi|kerak|reja|lozim|tavsiya|should|recommend|next|must|необходимо|следует/iu.test(r.text)}[role]
      for(let i=0;i<2&&picked.length<bound;i++)if(!pick(test,role))break
    }
  }
  while(picked.length<bound&&pick(()=>true,'body')){}
  return mode==='professional'?picked:picked.sort((a,b)=>a.i-b.i)
}

// Retain full words for rare names. The old five-letter key alone conflated e.g.
// "Toshkent" and "Toshkentda" correctly, but also "kitob" and "kitobxon".
const questionWords=new Set('kim kimni kimga kimning kimlar nimani nimaga nimalar nimadan nimada nima nega nechanchi nechta qayer qayerga qayerda qayerdan qanday qanaqa qanchaga qanchalik qay biri edi bering tushuntiring ayting korsating menga shuni haqida deyilgan yozilgan sanab gapirib qiling kerak bolgan boldi boladi qilgan qildi qiladi qachongacha please would could should were will many much tell explain describe about its как почему кто какая какой чего где куда объясни расскажи этом'.split(' '))
function content(s){
  return [...new Set(lex(s).filter(w=>!ignore.has(w)&&!questionWords.has(w))
    .map(w=>/[а-яёўқғҳ]/u.test(w)?searchForm(w):w)
    .filter(w=>!ignore.has(w)&&!questionWords.has(w)&&(w.length>1||/^\d$/.test(w))))]
}
const suffix=/(?:lar)?(?:ning|idan|ini|iga|ida|dan|ga|ni|da|lar|mi|dagi|gacha|lari|ning|si|i)$/u
function root(w){
  const x=w.replace(suffix,'')
  return x.length>=3?x:w
}
const related=[
  ['fayl','hujjat','file','document'],
  ['sarflandi','ishlatildi','foydalanildi','spent'],
  ['miqdor','soni','jami','count','amount'],
  ['muddat','muddati','sana','sanas','vaqt','vaqti','deadline','qachon'],
  ['tolov','narx','narxi','qiymat','cost','price'],
  ['oshdi','osdi','kopaydi','ortdi','increase','grew'],
  ['kamaydi','pasaydi','qisqardi','decreased','fell'],
  ['xavf','xatar','risk','cheklov','cheklovlar','kamchilik','limitations'],
  ['maqsad','vazifa','goal','objective','purpose'],
  ['kitob','kitobi','kitobni'],['yopiq','ochiq','open','closed'],['sababi','sabab','reason','because'],
  ['talaba','student'],['grant','stipendiya','scholarship'],['ariza','application'],
  ['ijara','rent'],['sotuv','sale'],['daromad','revenue'],['xarajat','xarajatlar','expenses']
].map(list=>new Set(list.map(root)))
function closeness(a,b){
  if(a===b)return 1
  if(/^\d/.test(a)||/^\d/.test(b))return 0
  if(root(a)===root(b))return .95
  if(a.length>=4&&b.length>=4){
    let n=0
    while(n<Math.min(a.length,b.length)&&a[n]===b[n])n++
    if(n>=4&&n===Math.min(a.length,b.length))return .88
    if(n>=5)return .52+.35*n/Math.max(a.length,b.length)
    if(n===4&&Math.max(a.length,b.length)<=7)return .63
  }
  return 0
}
function searchIndex(index){
  if(index.search)return index.search
  const byTerm=new Map(),byPrefix=new Map(),fields=[],rows=[]
  for(const r of index.entries){
    if(r.noise||r.heading||r.repeat||r.text.length<3)continue
    const words=content(r.text)
    const labels=content([r.section,r.sub].join(' '))
    fields[r.i]={words,labels}
    rows.push(r)
    for(const term of new Set([...words,...labels])){
      byTerm.set(term,1+(byTerm.get(term)||0))
      const prefix=term.slice(0,3)
      if(!byPrefix.has(prefix))byPrefix.set(prefix,new Set())
      byPrefix.get(prefix).add(term)
    }
  }
  return index.search={byTerm,byPrefix,fields,rows}
}
function wordScores(term,db){
  const scores=new Map()
  const synonyms=related.find(list=>list.has(root(term)))
  for(const word of db.byPrefix.get(term.slice(0,3))||[]){
    const value=closeness(term,word)
    if(value)scores.set(word,value)
  }
  if(synonyms)for(const key of synonyms){
    for(const word of db.byPrefix.get(key.slice(0,3))||[]){
      if(root(word)===key&&!scores.has(word))scores.set(word,.66)
    }
  }
  let freq=0
  for(const [word,score] of scores)freq+=db.byTerm.get(word)*score
  const idf=Math.log(1+(db.rows.length+1)/(1+freq))
  // Unknown words may be a paraphrase. Still count them against answerability.
  const weight=freq?Math.min(5,idf+.45):2.65
  return {scores,weight}
}
const maxScore=(words,map)=>words.reduce((s,w)=>Math.max(s,map.get(w)||0),0)
const timeQuestion=/qachon|qaysi (?:yil|oy|sana)|nechanchi|when|когда/i
const numericQuestion=/nech|qancha|how many|how much|сколько/i
const timeValue=/\b(?:1\d{3}|20\d\d|\d+[ -]?(?:yil|oy|kun|soat)|yanvar|fevral|mart|aprel|may|iyun|iyul|avgust|sentabr|oktabr|noyabr|dekabr)|\d+:\d+|\d+[- ]\p{L}+(?:gacha|ber)/iu
export function isFollow(q){
  return /^(?:u(?:ning|nda|ni)?|bu|shu|ular|bunda|buni|unda|yana|it|its|that|they|what about)\b|^(?:а|его|он|их)\s|[- ]?chi\s*\??$/iu.test(q.trim())
}
export function rank(index,q,previous=null){
  const db=searchIndex(index)
  const normalized=searchForm(q)
  const follow=!!previous&&isFollow(q)
  const query=content(q.replace(/-chi\s*\??$/i,''))
  if(!query.length&&follow)query.push(...content(previous.question).slice(0,5))
  if(!query.length)return []
  const context=follow?tokens(previous.question+' '+previous.hit.section):[]
  const terms=query.slice(0,32).map(t=>wordScores(t,db))
  const total=terms.reduce((n,t)=>n+t.weight,0)
  const ranked=[],phrase=normalize(q).replace(/[?!.]+$/g,'')
  const numeric=numericQuestion.test(q)||numericQuestion.test(normalized),time=timeQuestion.test(q)||timeQuestion.test(normalized)
  const unitName=normalized.match(/\b(?:necha|qancha)\s+(kun|yil|oy|soat|daqiqa|hafta|foiz|som|dollar)/)?.[1]
  const unit=unitName?new RegExp('(?:\\d|bir|ikki|uch|tort|besh|olti|yetti|sakkiz|toqqiz|on)\\s*[-–]?\\s*'+(unitName==='foiz'?'(?:foiz|%)':unitName==='dollar'?'(?:dollar|usd)':unitName)):null
  const counted=normalized.match(/\bnechta\s+(\p{L}+)/u)?.[1]
  const direct=[]
  for(const r of db.rows){
    const {words,labels}=db.fields[r.i]
    const body=terms.map(t=>maxScore(words,t.scores))
    const match=terms.map((t,i)=>Math.max(body[i],.76*maxScore(labels,t.scores)))
    direct[r.i]={match,body}
  }
  for(const r of db.rows){
    const {match,body}=direct[r.i]
    const shared=match.filter(x=>x>=.46).length
    if(!shared)continue
    let coverage=0,support=0,exact=0,bodyCount=0
    const neighbors=[]
    for(const delta of [-2,-1,1,2]){
      const row=(index.all||index.entries)[r.i+delta]
      if(row&&direct[row.i]&&row.file===r.file&&row.page===r.page&&row.section===r.section)
        neighbors.push({m:direct[row.i].body,weight:Math.abs(delta)===1?1:.65})
    }
    for(const [i,t] of terms.entries()){
      const w=t.weight/total
      coverage+=w*match[i]
      exact+=w*Number(body[i]>=.93)
      bodyCount+=Number(body[i]>.5)
      const near=neighbors.reduce((v,n)=>Math.max(v,n.m[i]*n.weight),0)
      support+=w*Math.max(0,near-match[i])
    }
    const linked=follow&&previous.hit.file===r.file&&(previous.hit.page===r.page||(r.section&&previous.hit.section===r.section))
    let score=coverage+.42*support+.12*exact+.045*Math.min(bodyCount,4)
    if(r.fact&&bodyCount)score+=.20*coverage
    if(r.narrative&&r.lead&&r.section&&shared>bodyCount)score+=.22
    if(phrase&&r.key.includes(phrase))score+=.26
    if(linked)score+=.33
    if(context.length)score+=.13*overlap(context,new Set(r.words))/context.length
    if(r.narrative)score+=.04
    if(unit)score+=unit.test(searchForm(r.text))?.35:-.15
    if(/nechta|how many|сколько/i.test(q)&&/\d\s*(?:ta(?:gacha|dan|ga|si)?\b|документ|files?\b|items?\b)/iu.test(r.text))score+=.22
    if(counted&&/\d/.test(r.key)&&db.fields[r.i].words.some(w=>closeness(counted,w)>.8))score+=.28
    if(numeric&&/\d|\b(?:bir|ikki|uch|tort|besh|olti|yetti|sakkiz|toqqiz|on)\b/.test(r.key))score+=.13
    if(time&&timeValue.test(r.key))score+=.15
    if(/[?][”’»]?$/.test(r.text))score-=.2
    ranked.push({r,score,coverage,shared,linked,support,terms:terms.length,bodyCount,wrongUnit:!!unit&&!unit.test(searchForm(r.text))})
  }
  return ranked.sort((a,b)=>b.score-a.score||a.r.i-b.r.i)
}
// A topic name alone does not support attributing an author, owner or place.
export function namedSubject(q){
  const term=searchForm(q).match(/(?:^|\s)(\p{L}{3,}i)\s+(?:kim|qayerda|qaerda|qayerdan)\b/u)?.[1]
  return term&&!/(?:ni|chi)$/.test(term)&&!questionWords.has(term)&&!ignore.has(term)?term:''
}
export function supportsSubject(row,term){
  const base=root(term)
  return !term||lex(searchForm([row.section,row.sub,row.text].join(' '))).some(w=>
    root(w)===base||w===base||w.startsWith(base)&&/^(?:si|i|lar|ning|dan|da|ga)$/.test(w.slice(base.length)))
}
export function supported(hit,q){
  if(!hit||hit.wrongUnit||/javobi yo[‘’']q|no answer|нет ответа/iu.test(hit.r.text))return false
  if(!supportsSubject(hit.r,namedSubject(q)))return false
  const {coverage:c,shared:n,support:s,terms:t}=hit
  if(n>=2&&c>=.31||n>=3&&c>=.23||n===1&&c>=.54)return true
  if(hit.linked&&n&&c>=.28)return true
  return t>1&&n>=1&&c>=.20&&c+s>=.57
}
export function topEvidence(ranked){
  const rows=[]
  for(const hit of ranked){
    if(ranked[0].linked&&!hit.linked)continue
    if(ranked[0].coverage>=.85&&hit.coverage<.55)continue
    if(rows.length===3||hit.score<ranked[0].score*.72)break
    if(!rows.some(x=>x.key===hit.r.key))rows.push(hit.r)
  }
  return rows
}
// Keep signs and percentages. A hyphen inside a date or range is a separator.
export function numbers(s){
  const text=s.normalize('NFKC').replace(/−/gu,'-')
    .replace(/(?<=\d) (?=\d{3}(?:\D|$))/gu,'')
  const values=text.match(/(?:(?<![\p{L}\p{N}])[-+])?\d+(?:[.,]\d+)?(?:\s*(?:%|percent(?!\p{L})|foiz(?!\p{L})|процент(?:а|ов)?(?!\p{L})))?/giu)||[]
  return values.map(x=>x.replace(/^\+/,'').replace(',','.').replace(/\s*[%\p{L}]+$/u,'%'))
}
// Compare explicitly dollar-marked, well-formed English-style amounts separately
// from other numbers. Keep exact digit strings, not floating point values.
// Unsupported/malformed formats fall back to the existing numeric heuristic;
// this is a wording/difference check, not a currency conversion or truth check.
function dollarNumbers(s){
  const t=s.normalize('NFKC').replace(/−/gu,'-')
  const amounts=[]
  let invalid=false
  const rest=t.replace(/(?<![\p{L}\p{N}$+\-])([+-]?)\$([+-]?)(\d+(?:[.,]+\d+)*)/gu,(all,before,after,value,offset)=>{
    if(before&&after||!(/^\d+(?:\.\d+)?$/.test(value)||/^\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?$/.test(value))){
      invalid=true
      return all
    }
    // Do not consume only a prefix of a space-grouped amount, malformed
    // dollar notation, percent, or an identifier. The sentence period is OK.
    const tail=t.slice(offset+all.length)
    if(/[-+]\s+$/.test(t.slice(0,offset))||/^(?:[\p{L}\p{N}$]|[.,]+\d| +\d{3}(?:\D|$)|\s*(?:%|percent\b|foiz\b|процент))/iu.test(tail)){
      invalid=true
      return all
    }
    function canonical(v){
      const [whole,fraction='']=v.split('.')
      const digits=whole.replace(/^0+(?=\d)/,'')
      const decimals=fraction.replace(/0+$/,'')
      const sign=(before||after)==='-'&&(digits!=='0'||decimals)?'-':''
      return 'dollar:'+sign+digits+(decimals?'.'+decimals:'')
    }
    const possible=[canonical(value.replace(/,/g,''))]
    // A single comma followed by three digits can be a decimal comma.
    // A plausible alternate reading suppresses the warning, not a truth
    // verdict. Multiple commas or an explicit dot-decimal remain grouped.
    if(/^\d{1,3},\d{3}$/.test(value))possible.push(canonical(value.replace(',','.')))
    amounts.push(possible)
    return ' '
  })
  return !invalid&&amounts.length&&!rest.includes('$')?[...numbers(rest).map(n=>[n]),...amounts]:null
}
function claimText(s){
  return s.normalize('NFKC').toLowerCase().replace(/[‘’ʻʼ`]/gu,"'").replace(/\s+/g,' ').trim()
}
const hasNegation=s=>/(?:^|[^\p{L}])(?:emas|yo'?q|not|never|no|cannot|не|нет|никогда)(?!\p{L})|(?:maydi|magan|mayman|madi|n't)(?!\p{L})/iu.test(s)
// A lexical match is evidence of wording, never an entailment or truth check.
// Remove terminal punctuation and paired quotation marks for matching only.
function claimBody(s){
  let value=claimText(s).replace(/[.!?…]+$/u,'').trim()
  const pairs=new Map([['"','"'],["'","'"],['“','”'],['«','»'],['„','“'],['‘',"'"]])
  if(value.length>1&&pairs.get(value[0])===value.at(-1))
    value=value.slice(1,-1).trim().replace(/[.!?…]+$/u,'').trim()
  return value
}
const isSourceQuestion=s=>/\?[.!?…]*[”"’»'\)\]]*[.!?…]*$/u.test(claimText(s))
export function checkClaim(statement,evidence,row=null){
  const a=claimBody(statement),b=claimBody(evidence)
  const question=isSourceQuestion(evidence)
  if(a&&b===a)return question?'question':row?.heading||row?.claimFragment?'fragment':'quote'
  const aDollar=dollarNumbers(statement),bDollar=dollarNumbers(evidence)
  const set=new Set(aDollar&&bDollar?bDollar.flat():numbers(evidence))
  const groups=aDollar&&bDollar?aDollar:numbers(statement).map(n=>[n])
  if(groups.some(possible=>!possible.some(n=>set.has(n))))return 'number'
  if(hasNegation(a)!==hasNegation(b))return 'polarity'
  let start=a?b.indexOf(a):-1
  while(start>=0){
    const end=start+a.length
    if((!start||!/[\p{L}\d']/u.test(b[start-1]))&&(!b[end]||!/[\p{L}\d']/u.test(b[end])))return question?'question':'fragment'
    start=b.indexOf(a,start+1)
  }
  return 'inspect'
}

// Literal matches are eligible even if lexical support was too low, as before.
// A whole row takes precedence over a fragment or question. Retain separately
// cited, lexically supported number/negation differences without calling them
// factual contradictions; related rows may have different scope.
export function claimEvidence(statement,hits,valid){
  const matches=hits.map(h=>({r:h.r,kind:checkClaim(statement,h.r.text,h.r)}))
  const supported=valid.map(h=>({r:h.r,kind:checkClaim(statement,h.r.text,h.r)}))
  const best=matches.find(h=>h.kind==='quote')||
    matches.find(h=>h.kind==='fragment'||h.kind==='question')||supported[0]
  if(!best)return []
  const differences=supported.filter(h=>h.r.i!==best.r.i&&(h.kind==='number'||h.kind==='polarity'))
  const extra=[]
  for(const hit of differences){
    if(hit.kind===best.kind||extra.some(x=>x.kind===hit.kind))continue
    extra.push(hit)
  }
  return [best,...extra]
}

// Describe a repeated chapter structure from the layout, without guessing what the document says.
export function outlineDigest(index){
  if(index.docs.size!==1)return null
  const chapters=[]
  for(const row of index.entries){
    if(row.major&&!row.noise){
      const label=(index.all||index.entries)[row.i-1]
      const category=label&&!label.noise&&!label.heading&&label.page===row.page&&
        /^[\p{Lu}\s‘’ʻʼ'–-]{3,55}$/u.test(label.text)?label.text.toLowerCase():''
      chapters.push({row,category,subheads:new Set()})
    }else if(row.heading&&!row.noise&&chapters.length&&chapters.at(-1).row.page===row.page&&row.text.length<85){
      chapters.at(-1).subheads.add(row.text)
    }
  }
  const labeled=chapters.filter(x=>x.category)
  if(labeled.length<3||labeled.length<chapters.length*.7)return null
  const common=[...labeled[0].subheads].filter(s=>!/[?!.]$/.test(s)&&labeled.every(x=>x.subheads.has(s)))
  const list=items=>items.length>1?items.slice(0,-1).join(', ')+' hamda '+items.at(-1):items[0]
  const categories=[...new Set(labeled.map(x=>x.category))]
  const topics=categories.length>6?categories.slice(0,5).join(', ')+' kabi yo‘nalishlar':list(categories)
  const text=`Hujjatda ${topics} yoritilgan.`+(common.length?
    ` ${labeled.length} ta bo‘limning har birida ${list(common.slice(0,4).map(x=>x[0].toLowerCase()+x.slice(1)))} haqida ma’lumot berilgan.`:'')
  return {text,chapters:labeled}
}
