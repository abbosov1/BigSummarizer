// The evidence index is independent of model downloads and the DOM.
const ignore=new Set(('bir bilan qachon necha nechta qanday qiladi ega nima uchun biladi ishlaydi yana mumkin yoki nima qaysi qancha bormi haqida ham uchun edi va uni bu shu esa hamda bor buni qay degan ayt u the an a what why how does can and from are is of it to in did do where when which tell about at for this that on by has have i we he she his her they their who was и не на как это по из в во ли о или для от когда что сколько можно есть он она где какой какие этот этим').split(/\s+/))
export const normalize=s=>s.normalize('NFKC').toLowerCase().replace(/[‘’ʻʼ'`]/gu,'').replace(/\s+/g,' ').trim()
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
const numbered=/^\s*(?:\d{1,3}[.)]|[-•▪*])\s+/
export function splitText(text){
  // A dot inside a number, hostname or version is not a sentence boundary.
  const chunks=text.match(/.+?(?:[.!?…]+[”"’»)]*(?=\s|$)|$)/gu)||[]
  const parts=[]
  for(let line of chunks){
    line=line.trim()
    if(!line)continue
    if(parts.length&&/(?:\b(?:dr|mr|mrs|e\.g|i\.e|prof|etc|e\.g|vs)|^\d{1,3})\.$/iu.test(parts.at(-1)))line=parts.pop()+' '+line
    while(line.length>650){
      const i=line.lastIndexOf(' ',650)
      const cut=i>300?i:650
      parts.push(line.slice(0,cut));line=line.slice(cut).trimStart()
    }
    if(line)parts.push(line)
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
export function indexPages(pages){
  const entries=[],docs=new Map(),repetitions=new Map()
  let left=180000,clipped=false
  for(const page of pages){
    if(left<=0){clipped=true;break}
    const file=page.file??page.title
    if(!docs.has(file))docs.set(file,{title:page.title,major:'',sub:'',titles:new Set(),slot:0,used:0})
    const doc=docs.get(file)
    clipped||=!!page.truncated
    let lead=true
    for(const block of rawBlocks(page)){
      if(left<=0){clipped=true;break}
      let text=block.text.trim()
      if(!text)continue
      if(text.length>left){text=text.slice(0,left);clipped=true}
      left-=text.length+1
      const title=block.kind==='title'&&!/^\d+(?:[., ]\d+)*\s*(?:mln|s|%|gb|mb)?$/i.test(text)
      const heading=block.kind==='heading'||title
      if(title&&!meta.test(text)){
        doc.major=text;doc.sub='';doc.titles.add(text);doc.used=0;doc.slot++
      }else if(heading&&!meta.test(text)){doc.sub=text}
      for(const part of (block.kind==='fact'&&text.length<=650?[text]:splitText(text))){
        const words=tokens(part),key=normalize(part)
        if(!key)continue
        const noise=block.kind==='margin'||meta.test(part)||(block.kind!=='fact'&&((part.includes('·')&&lex(part).length<10&&!/[.!]$/.test(part))||(part.includes('·')&&(/\b(?:v\d+\.\d+|git|port)\b|\d{1,3}\s*\/\s*\d{1,3}|\d\d\.\d\d\.\d{4}/i.test(part)||/^\d+\s*·/.test(part)))||/^[^\p{L}]*$/u.test(part)))
        const fact=block.kind==='fact'
        const narrative=!fact&&!heading&&!noise&&!/[?]$/.test(part)&&words.length>=2&&part.length>=12&&part.length<=510&&
          (lex(part).length>=10||/[.!]$/.test(part)||numbered.test(part))&&!/^[\p{Lu}\d \-·]+$/u.test(part)
        if(narrative&&doc.used>=3500){doc.slot++;doc.used=0}
        const row={i:entries.length,major:title,title:page.title,page:page.page,file,text:part,words,key,noise,heading,narrative,fact,
          section:doc.major,sub:doc.sub,topic:new Set(tokens(doc.major+' '+doc.sub)),group:JSON.stringify([file,doc.slot]),lead}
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
  return central+Number(row.lead)*2.3-Number(command.test(row.text))*2.7+Number(important.test(label))*.62+Number(decision.test(row.text))*1.15+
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
  function pick(test,role){
    let best=null,max=-Infinity
    for(const {r,score} of candidates){
      if(seen.has(r.i)||!test(r))continue
      let sim=0
      for(const p of picked){
        const n=overlap(r.words,p.set)
        sim=Math.max(sim,n/(p.set.size+r.words.length-n))
      }
      if(sim>.78&&files.has(r.file))continue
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
    if(!start||!pick(r=>r.i===start.i&&!command.test(r.text),'overview'))pick(r=>r.file===file,'overview')
  }
  if(mode!=='professional'&&docs.size===1){
    const heads=pool.filter(x=>x.lead&&x.section&&x.section!==picked[0]?.section)
    const byTitle=[...new Set(heads.map(x=>x.section))]
    if(byTitle.length>2){
      const count=Math.min(bound-picked.length,byTitle.length)
      for(let i=0;i<count;i++){
        const name=byTitle[Math.floor(i*byTitle.length/count)]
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

export function rank(index,q,previous=null){
  const query=tokens(q),terms=new Set(query)
  const follow=!!previous&&(/^(?:u(?:ning|nda|ni)?|bu|shu|ular|unda|yana|it|its|that|they|when|what about)\b|^(?:а|его|он|их)\s/iu.test(q.trim())||/chi\s*\??$/iu.test(q.trim()))
  const context=follow?tokens(previous.question+' '+previous.hit.section):[]
  if(!terms.size)return []
  const freq=new Map()
  for(const r of index.entries)for(const w of r.words)if(terms.has(w))freq.set(w,(freq.get(w)||0)+1)
  const weight=w=>Math.log(2+(index.entries.length+1)/(1+(freq.get(w)||0)))
  const weights=query.map(weight)
  const total=weights.reduce((s,w)=>s+w,0)||1
  const ranked=[]
  const phrase=normalize(q).replace(/[?!.]+$/g,'')
  const numeric=/nech|qancha|how many|how much|сколько|qachon|yil|when|когда/i.test(q)
  for(const r of index.entries){
    if(r.noise||r.heading||r.repeat||r.text.length<4)continue
    const body=new Set(r.words),topic=r.topic
    const hits=query.filter(w=>body.has(w))
    const linked=follow&&previous.hit.file===r.file&&(previous.hit.page===r.page||(r.section&&previous.hit.section===r.section))
    const topicHits=query.filter(w=>topic.has(w)&&!body.has(w)).length
    const shared=hits.length+topicHits
    if(!shared)continue
    const match=query.reduce((s,w,i)=>s+weights[i]*(body.has(w)?1:topic.has(w)?.74:0),0)/total
    // Neighbor evidence may disambiguate a passage but cannot serve as an answer by itself.
    const neighbors=new Set()
    for(const i of [r.i-2,r.i-1,r.i+1,r.i+2]){
      const x=index.entries[i]
      if(!x||r.file!==x.file||r.page!==x.page||r.section!==x.section||x.noise||x.repeat)continue
      for(const w of x.words)if(terms.has(w))neighbors.add(w)
    }
    const support=query.reduce((s,w,i)=>s+(neighbors.has(w)&&!body.has(w)&&!topic.has(w)?weights[i]:0),0)/total
    let score=match+.43*support
    if(r.fact&&hits.length)score+=.50*match
    if(r.narrative&&r.lead&&r.section&&topicHits)score+=.32
    if(phrase&&r.key.includes(phrase))score+=.25
    if(linked)score+=.31
    if(context.length)score+=.13*overlap(context,body)/context.length
    if(r.narrative)score+=.055
    if(numeric&&/\d/.test(r.text))score+=.16
    ranked.push({r,score,coverage:match,shared,linked,support})
  }
  return ranked.sort((a,b)=>b.score-a.score||a.r.i-b.r.i)
}
export function supported(hit,q){
  if(!hit||/javobi yo[‘’']q|no answer|нет ответа/iu.test(hit.r.text))return false
  const n=tokens(q).length
  if(!n)return false
  return hit.coverage>=.38&&hit.shared>=Math.min(n,2)||hit.shared===1&&hit.coverage>=.56||
    hit.linked&&hit.shared>0&&hit.coverage>=.31||
    hit.shared>=1&&hit.coverage>=.22&&hit.coverage+hit.support>=.59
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
function claimText(s){
  return s.normalize('NFKC').toLowerCase().replace(/[‘’ʻʼ`]/gu,"'").replace(/\s+/g,' ').trim()
}
export function checkClaim(statement,evidence){
  const a=claimText(statement).replace(/[.!?]+$/,'')
  const b=claimText(evidence)
  if(a&&b.replace(/[.!?]+$/,'')===a)return 'quote'
  const set=new Set(numbers(evidence))
  if(numbers(statement).some(n=>!set.has(n)))return 'number'
  const neg=s=>/(?:^|[^\p{L}])(?:emas|yo'?q|not|never|no|cannot|не|нет|никогда)(?!\p{L})|(?:maydi|magan|mayman|madi|n't)(?!\p{L})/iu.test(s)
  if(neg(a)!==neg(b))return 'polarity'
  let start=a?b.indexOf(a):-1
  while(start>=0){
    const end=start+a.length
    if((!start||!/[\p{L}\d']/u.test(b[start-1]))&&(!b[end]||!/[\p{L}\d']/u.test(b[end])))return 'quote'
    start=b.indexOf(a,start+1)
  }
  return 'inspect'
}

// Describe a repeated chapter structure from the layout, without guessing what the document says.
export function outlineDigest(index){
  if(index.docs.size!==1)return null
  const chapters=[]
  for(const row of index.entries){
    if(row.major&&!row.noise){
      const label=index.entries[row.i-1]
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
