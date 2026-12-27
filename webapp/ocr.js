let engine,prior,notify
export async function ocr(canvas,lang='uzb',log=()=>{}){
 notify=log
 if(prior!==lang&&engine){await engine.terminate();engine=null}
 if(!engine){
  const path=new URL('./',location.href).href
  engine=await Tesseract.createWorker(lang,1,{workerPath:path+'worker.min.js',langPath:path.slice(0,-1),corePath:path,logger:e=>notify?.(e.status+' · '+Math.round(100*e.progress||0)+'%'),errorHandler:e=>console.warn(e)})
  prior=lang
 }
 try{return (await engine.recognize(canvas)).data.text.trim()}
 finally{notify=null}
}
