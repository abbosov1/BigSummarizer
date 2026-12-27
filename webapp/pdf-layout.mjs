// PDF.js text items can be single glyphs, complete lines, or synthetic spaces.
// Reconstruct adjacent glyphs first. Keep cell boundaries out of paragraphs.
function lineRuns(items){
  const rows=[]
  let line
  const flush=()=>{
    if(line?.text.trim()){
      line.text=line.text.trim().replace(/[ \t]+/g,' ').normalize('NFC')
      rows.push(line)
    }
    line=null
  }
  for(const item of items){
    if(typeof item.str!=='string')continue
    const [a,b,,,x,y]=item.transform
    const size=item.height||Math.hypot(a,b)||10
    const gap=line?x-line.end:0
    if(line&&(Math.abs(y-line.y)>Math.max(size,line.size)*.45||gap>size*2.5||gap< -size))flush()
    if(item.str.trim()){
      if(!line)line={x,y,size,end:x,text:''}
      if(line.text&&gap>.13*size&&!/\s$/.test(line.text)&&!/^\s/.test(item.str))line.text+=' '
      line.text+=item.str
      line.end=x+item.width
    }else if(line&&item.str)line.text+=' '
    if(item.hasEOL)flush()
  }
  flush()
  return rows
}
function bodySize(lines){
  const histogram=new Map()
  for(const l of lines){
    const key=Math.round(l.size*2)/2
    histogram.set(key,(histogram.get(key)||0)+l.text.length)
  }
  return [...histogram].sort((a,b)=>b[1]-a[1])[0]?.[0]||10
}
const list=/^(?:[-•▪*]|\d{1,3}[.)])\s/u
// Consecutive short rows with aligned columns are a table. Leave long columns as prose.
function mergeTables(lines,normal){
  const rows=[]
  for(const l of lines){
    const last=rows.at(-1)
    if(last&&Math.abs(last[0].y-l.y)<normal*.35&&last.at(-1).end<l.x-normal)last.push(l)
    else rows.push([l])
  }
  const output=[]
  for(let i=0;i<rows.length;i++){
    const row=rows[i]
    const aligned=b=>b?.length===row.length&&row.every((l,j)=>Math.abs(l.x-b[j].x)<=normal*2&&l.text.length<=64&&l.size<normal*1.3)
    if(row.length>=2&&(aligned(rows[i-1])||aligned(rows[i+1]))){
      output.push({...row[0],table:true,text:row.map(x=>x.text).join(' · ')})
    }else output.push(...row)
  }
  return output
}
// PDFs may interleave two columns in drawing order. Only split where there is
// a persistent gutter and multiple long lines on both sides, leaving tables intact.
function readingOrder(runs,width,normal){
  if(!width||runs.length<8)return runs
  const middle=width/2
  const side=r=>r.end<=middle+normal*.25&&r.x<middle*.7?1:
    r.x>=middle-normal*.25&&r.end>middle*1.25?2:0
  const wide=r=>r.text.length>=32&&r.size<=normal*1.16
  if([1,2].some(n=>runs.filter(r=>wide(r)&&side(r)===n).length<4))return runs
  if(runs.filter(r=>wide(r)&&!side(r)).length>runs.length*.2)return runs
  const order=[...runs].sort((a,b)=>b.y-a.y||a.x-b.x),out=[]
  let region=[]
  function flush(){
    out.push(...region.filter(r=>side(r)===1),...region.filter(r=>side(r)===2))
    region=[]
  }
  for(const row of order){
    if(!side(row)){flush();out.push(row)}
    else region.push(row)
  }
  flush()
  return out
}
export function pdfBlocks(items,pageHeight=0,pageWidth=0){
  const runs=lineRuns(items)
  const normal=bodySize(runs)
  const lines=mergeTables(readingOrder(runs,pageWidth,normal),normal)
  const result=[]
  const cells=new Map()
  // Pair large value / small label cards. A rectangular row of cards is data, not prose.
  for(let i=0;i+1<lines.length;i++){
    const a=lines[i],b=lines[i+1]
    if(a.size>normal*1.25&&b.size<a.size*.8&&a.text.length<28&&b.text.length<60&&
       /^\d/.test(a.text)&&Math.abs(a.x-b.x)<normal&&a.y>b.y&&a.y-b.y<2*a.size)
      cells.set(a,b)
  }
  const labels=new Set(cells.values())
  let previous
  for(const row of lines){
    if(row.table){result.push({kind:'fact',text:row.text});previous=null;continue}
    if(labels.has(row))continue
    if(cells.has(row)){
      result.push({kind:'fact',text:row.text+' '+cells.get(row).text})
      previous=null
      continue
    }
    const {size,text,x,y}=row
    const nearMargin=pageHeight&&(y<pageHeight*.045||y>pageHeight*.955)
    const kind=nearMargin&&size<normal*.92?'margin'
      :size>normal*1.55&&!/^\d+\s/.test(text)&&/\p{L}{2}/u.test(text)&&text.length<=120?'title'
      :size>normal*1.15&&text.length<=140?'heading':'text'
    const distance=previous?previous.y-y:0
    const sameColumn=previous&&Math.abs(x-previous.x)<size*1.8
    const wrap=kind==='text'&&previous?.kind==='text'&&sameColumn&&
      distance>size*.6&&distance<size*1.76&&Math.abs(size-previous.size)<normal*.13&&
      !list.test(text)&&previous.text.length>=14&&!/[.!?:;…]$/u.test(previous.text)
    if(wrap){
      const last=result.at(-1)
      const hyphen=/\p{Ll}[-\u00ad]$/u.test(last.text)&&/^\p{Ll}/u.test(text)
      last.text=hyphen?last.text.slice(0,-1)+text:last.text+' '+text
    }else{
      result.push({kind,text})
    }
    previous={...row,kind}
  }
  return result
}
