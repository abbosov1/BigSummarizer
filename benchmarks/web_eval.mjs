// Run with Node.js 18+. Optional argument: local XQuAD-Uz array of {context, question, answers:{text}}.
import {readFileSync} from 'node:fs'
import {indexPages,languageOf,normalize,rank,summarize,supported,tokens,topEvidence} from '../webapp/analysis.mjs'

const json=path=>readFileSync(path,'utf8').trim()
const records=json(new URL('../data/evaluation/multilingual_eval.jsonl',import.meta.url)).split('\n').map(line=>JSON.parse(line))
let lang=0,contained=0,recall=0,reduction=0
for(const {language,source_text,reference_summary} of records){
  const index=indexPages([{title:'Evaluation',page:1,text:source_text}])
  const rows=summarize(index)
  const text=rows.map(r=>r.text).join(' ')
  lang+=languageOf(source_text)===language
  contained+=rows.length>0&&rows.every(r=>source_text.includes(r.text))
  const reference=tokens(reference_summary),output=new Set(tokens(text))
  recall+=reference.filter(t=>output.has(t)).length/reference.length
  reduction+=1-text.length/source_text.length
}
console.log({records:records.length,lang,contained,meanReferenceTermRecall:recall/records.length,meanReduction:reduction/records.length})
if(process.argv[2]){
  const queries=JSON.parse(json(process.argv[2]))
  const docs=[...new Set(queries.map(x=>x.context))]
  const totals={contexts:docs.length,questions:queries.length,answered:0,pageAt1:0,answerAt1:0,answerAt3:0}
  // Each independent 40-page document contains consecutive unique contexts in source order.
  for(let start=0;start<docs.length;start+=40){
    const pages=docs.slice(start,start+40)
    const index=indexPages(pages.map((text,i)=>({title:'Evaluation',page:i+1,text})))
    if(index.clipped)throw Error('Evaluation exceeded the document limit')
    for(const {question,context,answers} of queries){
      const page=pages.indexOf(context)+1
      if(!page)continue
      const ranked=rank(index,question).filter(h=>supported(h,question))
      const hits=topEvidence(ranked)
      const match=r=>r.page===page&&answers.text.some(a=>r.key.includes(normalize(a)))
      totals.answered+=hits.length>0
      totals.pageAt1+=hits[0]?.page===page
      totals.answerAt1+=hits.slice(0,1).some(match)
      totals.answerAt3+=hits.some(match)
    }
  }
  console.log(totals)
}
