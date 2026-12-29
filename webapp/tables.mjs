import {maxChars} from './limits.mjs'
// Keep the relationship between a column and its value when extracting a table.
export function tableBlocks(rows){
  if(!rows.length)return []
  const titles=Array.from(rows[0],x=>x?.trim()||'')
  const hasHeader=rows.length>1&&titles.length>=2&&titles.some(t=>/\p{L}/u.test(t))&&
    titles.every(t=>t.length<90&&!/^\d+(?:[.,]\d+)?$/.test(t))
  const blocks=[]
  let length=0
  for(const [i,row] of rows.entries()){
    const values=[]
    for(const column of Object.keys(row)){
      const value=row[column]
      if(!value?.trim())continue
      const label=hasHeader&&i&&titles[column]
      values.push(label?label+' = '+value.trim():value.trim())
    }
    const text=values.join(' · ')
    blocks.push({kind:hasHeader&&!i?'heading':'fact',text})
    length+=text.length
    if(length>=maxChars)break
  }
  return blocks
}
export function csvBlocks(text,clipped=false){
  const first=(text.split(/\r?\n/,1)[0]||'').replace(/"[^"]*"/g,'')
  const delimiter=[',',';','\t'].sort((a,b)=>first.split(b).length-first.split(a).length)[0]
  const rows=[]
  let row=[],cell='',quoted=false
  // At a raw input cap, only actual unquoted newline-terminated rows are trusted.
  for(let i=0;i<text.length+Number(!clipped);i++){
    const ch=i===text.length?'\n':text[i]
    if(ch==='"'){
      if(quoted&&text[i+1]==='"'){cell+='"';i++}
      else quoted=!quoted
    }else if(!quoted&&(ch===delimiter||ch==='\n')){
      row.push(cell.trim())
      cell=''
      if(ch==='\n'){
        if(row.some(Boolean))rows.push(row)
        row=[]
      }
    }else cell+=ch
  }
  if(quoted&&!clipped)throw Error('CSV ichida qo‘shtirnoq yopilmagan.')
  return tableBlocks(rows)
}
