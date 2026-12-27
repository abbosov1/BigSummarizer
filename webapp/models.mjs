import {numbers,checkClaim,languageOf,tokens} from './analysis.mjs'

// Ranking is sequential. Reuse its ONNX session between questions, with an idle limit.
// Cancellation and errors always terminate the active worker, including its download.
let idleRank,timerRank
export function releaseRank(){
  clearTimeout(timerRank)
  idleRank?.terminate()
  idleRank=null
}
function runWorker(message,job){
  job.signal.throwIfAborted()
  return new Promise((resolve,reject)=>{
    const rank=message.task==='rank'
    const worker=rank&&idleRank||new Worker('./inference.js',{type:'module'})
    if(rank){
      clearTimeout(timerRank)
      idleRank=null
    }
    const abort=()=>finish(reject,job.signal.reason)
    const timer=setTimeout(()=>finish(reject,Error('Model uchun vaqt tugadi.')),600000)
    function finish(fn,value){
      job.signal.removeEventListener('abort',abort)
      worker.onmessage=worker.onerror=null
      if(rank&&fn===resolve){
        releaseRank()
        idleRank=worker
        timerRank=setTimeout(releaseRank,90000)
      }else worker.terminate()
      clearTimeout(timer)
      fn(value)
    }
    job.signal.addEventListener('abort',abort,{once:true})
    worker.onerror=()=>finish(reject,Error('Model ishga tushmadi.'))
    worker.onmessage=({data})=>{
      if(data.results)finish(resolve,data.results)
      else if(data.error)finish(reject,Error('Modelni yuklash yoki ishga tushirishda xato.'))
      else if(data.status)job.progress(data.status)
    }
    job.progress(message.task==='rank'?'E5 yuklanmoqda…':message.task==='write'?'DistilBART yuklanmoqda…':'NLLB yuklanmoqda…')
    worker.postMessage(message)
  })
}
const numeric=s=>numbers(s.replace(/(?<=\d)[ \u00a0\u202f](?=\d{3}(?:\D|$))/g,'')).sort().join('|')
const identifiers=s=>s.match(/\b[A-Z][A-Z0-9]{1,10}\b/g)||[]
function preservedIds(input,output){
  const names=identifiers(input)
  if(names.length<2)return true
  const retained=new Set(identifiers(output))
  return names.every(x=>retained.has(x))
}
export function faithfulTranslation(input,output){
  return !!output?.trim()&&preservedIds(input,output)&&numeric(input)===numeric(output)&&output.length<Math.max(100,input.length*4)
}
export function faithfulDraft(input,output){
  if(!output||!preservedIds(input,output)||['number','polarity'].includes(checkClaim(output,input)))return false
  // A generated digest must preserve every selected written value, including order.
// Different order can silently reassign values to subjects. When uncertain, keep citations.
  if(numbers(input).join('|')!==numbers(output).join('|'))return false
  const source=new Set(tokens(input))
  const words=tokens(output)
  return words.length>=2&&words.filter(t=>source.has(t)).length>=.56*words.length&&
    !/(\b\w+\b)(?:\s+\1){3,}/i.test(output)
}
// Check the return to the original language as well as the English intermediate text.
// This conservative heuristic does not establish that a paraphrase is logically entailed.
export function groundedReturn(input,output){
  if(!output||!faithfulDraft(input,output))return false
  // File types, measurements and numbers can match even when the subject changed.
  const content=s=>tokens(s.replace(/\b[A-Z][A-Z0-9]{1,10}\b|\d+(?:[.,]\d+)?/g,' ')).filter(w=>w!=="dan")
  const original=new Set(content(input))
  const words=content(output)
  const shared=words.filter(w=>original.has(w)).length
  if(!words.length||shared/words.length<.60||shared/Math.max(1,original.size)<.30)return false
  const seen=new Set()
  const sequence=output.toLowerCase().split(/\s+/)
  for(let i=0;i+3<=sequence.length;i++){
    const key=sequence.slice(i,i+3).join(' ')
    if(seen.has(key))return false
    seen.add(key)
  }
  return true
}
export function languages(index,manual){
  const out=new Map()
  for(const file of index.docs.keys()){
    const text=index.pool.filter(r=>r.file===file).slice(0,35).map(r=>r.text).join(' ')
    out.set(file,manual==='auto'?languageOf(text):manual)
  }
  return out
}
// Batch by language pair. Keep one model in memory and retain the original row IDs.
async function translate(rows,job){
  const result=rows.map(r=>r.text)
  const pairs=new Map()
  rows.forEach(({source,target},i)=>{
    if(source===target)return
    const key=source+'-'+target
    if(!pairs.has(key))pairs.set(key,[])
    pairs.get(key).push(i)
  })
  for(const indices of pairs.values()){
    const {source,target}=rows[indices[0]]
    const items=indices.map(i=>rows[i].text)
    const outputs=await runWorker({task:'translate',source,target,items},job)
    indices.forEach((i,k)=>result[i]=faithfulTranslation(items[k],outputs[k])?outputs[k]:null)
  }
  return result
}
export async function translateOne(text,source,target,job){
  return (await translate([{text,source,target}],job))[0]
}
export async function buildDigest(selected,langs,target,generate,job){
  const data=selected.map(r=>{
    const source=langs.get(r.file)
    return {source,text:r.text,target:generate?'en':target==='original'?source:target}
  })
  const inputs=await translate(data,job)
  const groups=[]
  for(const [i,r] of selected.entries()){
    const to=target==='original'?langs.get(r.file):target
    const text=inputs[i],last=groups.at(-1)
    if(generate&&last?.text&&text&&last.file===r.file&&last.refs[0].section===r.section&&last.text.length+text.length<1550){
      last.text+=' '+text
      last.refs.push(r)
    }else groups.push({file:r.file,refs:[r],text,source:'en',target:to})
  }
  if(!generate)return groups
  const valid=groups.filter(g=>g.text)
  if(valid.length){
    const drafts=await runWorker({task:'write',items:valid.map(g=>g.text)},job)
    const accepted=[]
    valid.forEach((g,i)=>{
      g.text=faithfulDraft(g.text,drafts[i])?drafts[i]:null
      if(g.text)accepted.push(g)
    })
    const final=await translate(accepted,job)
    accepted.forEach((g,i)=>{
      const original=g.refs.map(r=>r.text).join(' ')
      const same=g.target===langs.get(g.file)
      g.text=same&&!groundedReturn(original,final[i])?null:final[i]
    })
  }
  return groups
}
export async function semanticRank(hits,q,job){
  const best=hits.slice(0,24)
  if(!best.length)return hits
  // Store vectors on the active document only.
  const fresh=best.filter(x=>!x.r.emb)
  const {query,vectors}=await runWorker({task:'rank',question:q,items:fresh.map(x=>x.r.text)},job)
  fresh.forEach((x,i)=>x.r.emb=vectors[i])
  const dot=v=>v.reduce((sum,x,i)=>sum+x*query[i],0)
  return best.map(x=>{
    const sim=dot(x.r.emb)
    return {...x,sim,score:.5*x.score+.5*Math.max(0,(sim-.7)/.3)}
  })
    .sort((a,b)=>b.score-a.score)
}

// Never present a pure embedding match as an exact answer. Show the source for review.
export function semanticCandidates(view,ranked){
  const selected=new Set(ranked.slice(0,8).map(h=>h.r))
  const pool=view.pool
  const left=24-selected.size
  for(let i=0;i<Math.min(left,pool.length);i++){
    selected.add(pool[pool.length<=left?i:Math.round(i*(pool.length-1)/(left-1))])
  }
  return [...selected].map(r=>({r,score:0}))
}
