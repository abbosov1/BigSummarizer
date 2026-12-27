// Static build contract: link the exact app's module tree without a DOM or model download.
// A mixed-version deploy should fail here, before publishing.
import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {SourceTextModule} from 'node:vm'
const manifest=JSON.parse(readFileSync(new URL('../web-assets.json',import.meta.url),'utf8'))
const root=new URL('../webapp/',import.meta.url)
test('Every static runtime import is declared, exists, and links',async()=>{
  const modules=new Map()
  function get(path){
    assert.ok(manifest.files.includes(path),path+' is not in the manifest')
    if(!modules.has(path))modules.set(path,new SourceTextModule(readFileSync(new URL(path,root),'utf8'),{identifier:path}))
    return modules.get(path)
  }
  for(const name of ['reading.mjs','study.mjs','viewer.mjs','limits.mjs','namuna.pdf'])assert.ok(manifest.files.includes(name),name)
  await get('app.js').link(path=>get(path.replace(/^\.\//,'')))
  assert.ok(modules.has('reading.mjs'))
  assert.ok(modules.has('study.mjs'))
})
