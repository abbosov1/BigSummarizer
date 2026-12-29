import {maxChars,maxPages,maxMiB} from './limits.mjs'
import {csvBlocks,tableBlocks} from './tables.mjs'
import {pdfBlocks} from './pdf-layout.mjs'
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
  const para=p=>{
    const style=tags(p,'pStyle')[0]?.getAttribute('w:val')||''
    const kind=/^(title|heading1)$/i.test(style)?'title':/^heading/i.test(style)?'heading':'text'
    return {kind,text:tags(p,'t').map(t=>t.textContent).join('')}
  }
  const direct=(e,k)=>[...e.children].filter(x=>x.localName===k)
  const blocks=[]
  const body=tags(doc,'body')[0]
  if(!body)return [tags(doc,'p').map(para)]
  for(const child of body.children){
    if(child.localName==='p'){blocks.push(para(child));continue}
    if(child.localName!=='tbl'){blocks.push(...tags(child,'p').map(para));continue}
    const rows=direct(child,'tr')
    const cells=rows.map(row=>direct(row,'tc'))
    const complex=tags(child,'tbl').length||['gridSpan','vMerge','hMerge','gridBefore','gridAfter'].some(k=>tags(child,k).length)||
      !cells.length||!cells[0].length||cells.some(row=>row.length!==cells[0].length)||tags(child,'tr').length!==rows.length||
      tags(child,'tc').length!==cells.flat().length||tags(child,'p').length!==cells.flat().reduce((n,cell)=>n+direct(cell,'p').length,0)
    if(complex){blocks.push(...tags(child,'p').map(para));continue}
    const values=cells.map(row=>row.map(cell=>direct(cell,'p').map(p=>para(p).text).join(' ').trim()))
    // Only an explicit, unambiguous Word header may supply column labels.
    const marker=row=>direct(row,'trPr').flatMap(p=>direct(p,'tblHeader')).some(p=>['','1','true','on'].includes((p.getAttributeNS(p.namespaceURI,'val')||'').toLowerCase()))
    const titles=values[0],header=rows.length>1&&marker(rows[0])&&!rows.slice(1).some(marker)&&titles.length>1&&
      titles.every(Boolean)&&new Set(titles.map(t=>t.toLowerCase())).size===titles.length
    for(const [i,row] of values.entries()){
      const text=row.map((v,j)=>header&&i&&v?titles[j]+' = '+v:v).join(' · ')
      if(row.some(Boolean))blocks.push({kind:header&&!i?'heading':'fact',text})
    }
  }
  return [blocks]
 }
 const strings=files['xl/sharedStrings.xml']?tags(xml(files['xl/sharedStrings.xml']),'si').map(x=>x.textContent):[]
 return Object.entries(files).filter(([k])=>k.includes('worksheets/')).sort(([a],[b])=>a.localeCompare(b,'en',{numeric:true})).map(([,f])=>{
  const rows=tags(xml(f),'row').map(row=>{
   const values=[]
   for(const c of tags(row,'c')){
    const v=tags(c,'v')[0]?.textContent??tags(c,'t')[0]?.textContent??''
    const ref=c.getAttribute('r')?.match(/^[A-Z]{1,3}/)?.[0]
    const column=ref?[...ref].reduce((n,t)=>26*n+t.charCodeAt(0)-64,0)-1:values.length
    if(column<16384)values[column]=c.getAttribute('t')==='s'?(strings[Number(v)]||''):v
   }
   return values
  })
  return tableBlocks(rows)
 })
}
export async function read(f,lang=null,progress=()=>{},signal){
 if(!f||f.size>maxMiB*1024*1024)throw Error('Har bir fayl 35 MB gacha bo‘lsin.')
 const ext=f.name.split('.').at(-1).toLowerCase(),out=[]
 let left=maxChars
 const push=(v,page=1,blocks=null)=>{
  if(!left&&out.length){out.at(-1).truncated=true;return}
  const budget=left,clipped=v.length>budget
  let text=v.slice(0,budget)
  left-=text.length
  // Text-only imports have no intact block array to recover a clipped line.
  if(clipped&&!blocks&&v[budget]!=='\n'&&v.slice(budget,budget+2)!=='\r\n'&&!text.endsWith('\n')){
   const last=text.lastIndexOf('\n')
   text=text.slice(0,last+1)
  }
  if(text.trim()||(clipped&&blocks?.length))out.push({title:f.name,page,text,blocks,truncated:clipped})
  else if(clipped&&out.length)out.at(-1).truncated=true
  else if(clipped)throw Error(f.name+' · 600 000 belgi chegarasida to‘liq matn qatori topilmadi.')
 }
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
   for(let i=1;i<=Math.min(maxPages,doc.numPages)&&left>0;i++){
    signal?.throwIfAborted()
    progress(f.name+' · '+i+' / '+doc.numPages)
    const page=await doc.getPage(i)
    const viewport=page.getViewport({scale:1})
    let blocks=pdfBlocks((await page.getTextContent()).items,viewport.height,viewport.width)
    let text=blocks.map(b=>b.text).join('\n')
    let scanned=false
    // A scanned page may have a searchable footer or just a page number.
    const imagePage=lang&&text.length<85&&(await page.getOperatorList()).fnArray.some(op=>
       op===pdfjs.OPS.paintImageXObject||op===pdfjs.OPS.paintInlineImageXObject)
    if((imagePage||!text)&&lang){
     const a=page.getViewport({scale:1}),v=page.getViewport({scale:Math.min(2,1750/Math.max(a.width,a.height))}),canvas=document.createElement('canvas')
     canvas.width=v.width;canvas.height=v.height
     await page.render({canvasContext:canvas.getContext('2d'),viewport:v}).promise
     const result=await scan(canvas)
     if(result.length>text.length){blocks=null; text=result;scanned=true}
     canvas.width=canvas.height=0
    }
    signal?.throwIfAborted()
    if(text.trim()){
     push(text,i,blocks)
     Object.assign(out.at(-1),{scanned,totalPages:doc.numPages})
    }
    if(out.length&&(i===maxPages||!left)&&doc.numPages>i)out.at(-1).truncated=true
    page.cleanup()
   }
  }finally{await doc.destroy()}
 }else if(['docx','xlsx'].includes(ext)){
  office(new Uint8Array(await f.arrayBuffer())).forEach((blocks,i)=>push(blocks.map(b=>b.text).join('\n'),i+1,blocks))
 }else if(ext==='csv'){
  const raw=await f.text(),blocks=csvBlocks(raw.slice(0,maxChars),raw.length>maxChars)
  if(!blocks.some(b=>b.text.trim())&&raw.length>maxChars)throw Error(f.name+' · 600 000 belgi chegarasida to‘liq CSV qatori topilmadi.')
  push(blocks.map(b=>b.text).join('\n'),1,blocks)
  if(out.length&&raw.length>maxChars)out.at(-1).truncated=true
 }else if(['txt','md'].includes(ext))push(await f.text())
 else if(lang&&['png','jpg','jpeg','webp'].includes(ext)){
  const img=await createImageBitmap(f)
  if(img.width*img.height>16e6){img.close();throw Error('16 megapikselgacha rasm tanlang')}
  const canvas=document.createElement('canvas');canvas.width=img.width;canvas.height=img.height;canvas.getContext('2d').drawImage(img,0,0);img.close();push(await scan(canvas))
 }else throw Error('Fayl turi mos kelmadi')
 if(!out.length)throw Error(f.name+' ichida matn topilmadi. Matnli PDF yoki TXT tanlang.')
 return out
}
