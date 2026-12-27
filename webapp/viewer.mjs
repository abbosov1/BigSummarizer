// Keep the original PDF only in memory. Mark the original runs on the canvas when
// PDF.js yields a contiguous match. OCR text doesn't have reliable coordinates.
const $=id=>document.getElementById(id)
let current,revision=0,doc,task
export function closePreview(){
  revision++
  task?.cancel()
  task=null
  doc?.destroy()
  doc=null
  current=null
  $('preview').width=$('preview').height=0
}
function compact(s){
  return s.normalize('NFKC').toLowerCase().replace(/[^\p{L}\d]/gu,'')
}
function highlight(items,refs,context,viewport){
  let content=''
  const runs=[]
  for(const item of items){
    if(!item.str)continue
    const from=content.length
    content+=compact(item.str)
    if(content.length>from)runs.push({item,from,to:content.length})
  }
  let marked=false
  context.fillStyle='rgba(255,210,30,.33)'
  for(const ref of refs){
    const key=compact(ref.text),start=content.indexOf(key)
    if(start<0||key.length<4)continue
    for(const {item,from,to} of runs){
      if(to<=start||from>=start+key.length)continue
      const [,,,height,x,y]=item.transform
      const [left,top]=viewport.convertToViewportPoint(x,y)
      const h=Math.abs(item.height||height)*viewport.scale
      const w=item.width*viewport.scale/(to-from)
      const offset=Math.max(0,start-from)
      context.fillRect(left+offset*w,top-h,Math.max(2,w*(Math.min(to,start+key.length)-from-offset)),h*1.25)
      marked=true
    }
  }
  return marked
}
export function currentPage(){
  return {page:current.num,file:current.anchor.file}
}
async function draw(number){
  task?.cancel()
  const stamp=++revision
  const canvas=$('preview')
  canvas.hidden=true
  $('pdfNotice').textContent='Asl sahifa ochilmoqda…'
  $('pageNo').textContent=number+' / '+doc.numPages
  $('prev').disabled=number<=1
  $('next').disabled=number>=doc.numPages
  current.num=number
  $('refTitle').textContent=current.anchor.title+' · '+number+'-sahifa'
  $('quote').hidden=!current.refs.length||current.anchor.page!==number
  try{
    const page=await doc.getPage(number)
    if(stamp!==revision)return
    const unit=page.getViewport({scale:1})
    const view=page.getViewport({scale:Math.min(1600/unit.width,2400/unit.height)})
    canvas.width=Math.ceil(view.width)
    canvas.height=Math.ceil(view.height)
    const ctx=canvas.getContext('2d')
    task=page.render({canvasContext:ctx,viewport:view})
    await task.promise
    if(stamp!==revision)return
    task=null
    const items=await page.getTextContent()
    if(stamp!==revision)return
    const marked=current.anchor.page===number&&highlight(items.items,current.refs,ctx,view)
    canvas.hidden=false
    $('pdfNotice').textContent=marked?'Sariq rang bilan dalil belgilangan.':'Asl PDF sahifasi'
    page.cleanup()
  }catch{
    if(stamp===revision)$('pdfNotice').textContent='Sahifa tasvirini ochib bo‘lmadi.'
  }
}
export async function preview(index,refs,file,showQuote=true){
  closePreview()
  const stamp=revision
  const anchor=refs[0]
  current={anchor,refs:showQuote?refs:[],num:anchor.page}
  $('refTitle').textContent=anchor.title+' · '+anchor.page+(/\.xlsx$/i.test(anchor.title)?'-varaq':'-sahifa')
  const chosen=new Set(refs.map(r=>r.i))
  const near=new Set(refs.flatMap(r=>[r.i-1,r.i,r.i+1]))
  const quote=$('quote')
  quote.replaceChildren()
  quote.hidden=!showQuote
  let prev=null
  for(const i of [...near].sort((a,b)=>a-b)){
    const r=index.entries[i]
    if(!r||r.file!==anchor.file||r.page!==anchor.page||r.noise&&!chosen.has(i))continue
    if(prev!==null&&prev+1!==i)quote.append(' … ')
    prev=i
    const el=document.createElement(chosen.has(i)?'mark':'span')
    el.textContent=r.text
    quote.append(el,' ')
  }
  $('pageTools').hidden=$('preview').hidden=true
  $('pdfNotice').textContent=''
  $('viewer').showModal()
  $('viewer').scrollTop=0
  if(!file||!file.name.toLowerCase().endsWith('.pdf'))return
  try{
    const pdf=await import('./pdf.min.mjs')
    const loaded=await pdf.getDocument({data:await file.arrayBuffer(),isEvalSupported:false,maxImageSize:16000000}).promise
    if(stamp!==revision){await loaded.destroy();return}
    doc=loaded
    $('pageTools').hidden=false
    await draw(anchor.page)
  }catch{
    if(stamp===revision)$('pdfNotice').textContent='PDF tasvirini ochib bo‘lmadi.'
  }
}
$('viewer').onclose=closePreview
$('prev').onclick=()=>draw(current.num-1)
$('next').onclick=()=>draw(current.num+1)
