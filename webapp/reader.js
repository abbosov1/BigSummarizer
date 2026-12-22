function xml(data){
 const doc=new DOMParser().parseFromString(fflate.strFromU8(data),'application/xml')
 if(doc.querySelector('parsererror,doctype')||doc.doctype)throw Error('Office fayl formati noto‘g‘ri')
 return doc
}
const tags=(e,k)=>[...e.getElementsByTagNameNS('*',k)]
function office(buf){
 let size=0,blocked=false
 const files=fflate.unzipSync(buf,{filter:f=>{
  if(!/^(word\/document|xl\/sharedStrings|xl\/worksheets\/sheet[0-9]+)\.xml$/.test(f.name))return false
  size+=f.originalSize
  if(!Number.isFinite(size)||size>18e6||size<0){blocked=true;return false}
  return true
 }})
 if(blocked)throw Error('Office hujjatining hajmi katta.')
 if(files['word/document.xml']){
  const doc=xml(files['word/document.xml'])
  return [tags(doc,'p').map(p=>tags(p,'t').map(t=>t.textContent).join('')).join('\n')]
 }
 const strings=files['xl/sharedStrings.xml']?tags(xml(files['xl/sharedStrings.xml']),'si').map(x=>x.textContent):[]
 return Object.entries(files).filter(([k])=>k.includes('worksheets/')).sort(([a],[b])=>a.localeCompare(b,'en',{numeric:true})).map(([,f])=>tags(xml(f),'row').map(row=>tags(row,'c').map(c=>{
  let v=tags(c,'v')[0]?.textContent??tags(c,'t')[0]?.textContent??''
  return c.getAttribute('t')==='s'?(strings[Number(v)]||''):v
 }).join(' · ')).join('.\n'))
}
export async function read(f,lang=null,progress=()=>{}){
 if(!f||f.size>15*1024*1024)throw Error('Har bir fayl 15 MB gacha bo‘lsin.')
 const ext=f.name.split('.').at(-1).toLowerCase(),out=[]
 let left=180000
 const push=(v,page=1)=>{const text=v.slice(0,left);left-=text.length;if(text.trim())out.push({title:f.name,page,text})}
 const scan=async canvas=>{
  if(!lang)return ''
  const {ocr}=await import('./ocr.js')
  return ocr(canvas,lang,progress)
 }
 if(ext==='pdf'){
  const pdfjs=await import('./pdf.min.mjs')
  pdfjs.GlobalWorkerOptions.workerSrc='./pdf.worker.min.mjs'
  const doc=await pdfjs.getDocument({data:await f.arrayBuffer(),isEvalSupported:false,stopAtErrors:true,maxImageSize:16000000}).promise
  try{
   for(let i=1;i<=Math.min(40,doc.numPages)&&left>0;i++){
    progress(f.name+' · '+i+' / '+doc.numPages)
    const page=await doc.getPage(i)
    let text=(await page.getTextContent()).items.map(x=>x.str).join(' ').trim()
    if(!text&&lang){
     const a=page.getViewport({scale:1}),v=page.getViewport({scale:Math.min(2,1750/Math.max(a.width,a.height))}),canvas=document.createElement('canvas')
     canvas.width=v.width;canvas.height=v.height
     await page.render({canvasContext:canvas.getContext('2d'),viewport:v}).promise
     text=await scan(canvas)
    }
    push(text,i);page.cleanup()
   }
  }finally{await doc.destroy()}
 }else if(['docx','xlsx'].includes(ext)){
  office(new Uint8Array(await f.arrayBuffer())).forEach((s,i)=>push(s,i+1))
 }else if(['txt','csv','md'].includes(ext))push(await f.text())
 else if(lang&&['png','jpg','jpeg','webp'].includes(ext)){
  const img=await createImageBitmap(f)
  if(img.width*img.height>16e6){img.close();throw Error('16 megapikselgacha rasm tanlang')}
  const canvas=document.createElement('canvas');canvas.width=img.width;canvas.height=img.height;canvas.getContext('2d').drawImage(img,0,0);img.close();push(await scan(canvas))
 }else throw Error('Fayl turi mos kelmadi')
 if(!out.length)throw Error(f.name+' ichida matn topilmadi. Matnli PDF yoki TXT tanlang.')
 return out
}
