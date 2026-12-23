// Each optional model lives in a separate worker. Terminating it cancels downloads and inference.
import {splitText} from './analysis.mjs'
import {env,pipeline} from './transformers.min.js'
env.allowLocalModels=false
env.backends.onnx.wasm.numThreads=1
env.backends.onnx.wasm.wasmPaths=new URL('./',self.location.href).href
const specs={
  write:['summarization','Xenova/distilbart-cnn-12-6','a6c58857723a89bde6162f7cd64a80fd644711f6'],
  translate:['translation','Xenova/nllb-200-distilled-600M','261c31d1a5732c67cdd16d80e8d6088507c7ccea']
}
let model,job
let tick=0
function progress(x){
  if(x.status==='progress'&&Number.isFinite(x.progress)&&performance.now()-tick>180){
    tick=performance.now()
    postMessage({status:`${x.file.split('/').pop()} · ${Math.round(x.progress)}%`})
  }
}
const language={uz:'uzn_Latn',ru:'rus_Cyrl',en:'eng_Latn'}
self.onmessage=async({data:{task,items,question='',source,target}})=>{
  try{
    if(task==='rank'){
      const {encode}=await import('./e5.bundle.js')
      const query=await encode(question,true),vectors=[]
      for(const [i,item] of items.entries()){
        postMessage({status:'E5 · '+(i+1)+' / '+items.length})
        vectors.push(await encode(item))
      }
      postMessage({results:{query,vectors}})
      return
    }
    if(!model||job!==task){
      if(model)await model.dispose()
      const [kind,name,revision]=specs[task]
      job=task
      model=await pipeline(kind,name,{revision,device:'wasm',dtype:'q8',progress_callback:progress})
    }
    const results=[]
    for(const [i,item] of items.entries()){
      postMessage({status:(task==='write'?'Xulosa yozilmoqda':'Tarjima qilinmoqda')+` · ${i+1} / ${items.length}`})
      if(task==='translate'){
        const chunks=splitText(item).flatMap(s=>s.match(/[\s\S]{1,360}(?:\s|$)|[\s\S]{1,360}/g)||[])
        const out=[]
        for(const chunk of chunks){
          const r=await model(chunk.trim(),{src_lang:language[source],tgt_lang:language[target],max_new_tokens:200,do_sample:false})
          out.push(r[0].translation_text.trim())
        }
        results.push(out.join(' '))
      }else{
        const max=Math.max(24,Math.min(120,Math.ceil(item.split(/\s+/).length*0.76)))
        const out=await model(item,{max_new_tokens:max,min_length:0,min_new_tokens:5,num_beams:1,do_sample:false,no_repeat_ngram_size:3})
        let summary=out[0].summary_text.replace(/\s+([.,!?])/g,'$1').trim()
        // A decoder token limit may cut a sentence in half.
        if(!/[.!?]["”]?$/.test(summary)&&/[.!?]\s/.test(summary))summary=summary.replace(/[^.!?]+$/,'')
        results.push(summary)
      }
    }
    postMessage({results})
  }catch(e){postMessage({error:String(e.message||e).slice(0,230)})}
}
