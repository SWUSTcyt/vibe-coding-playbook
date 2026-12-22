import {browser,root} from './browser.mjs'
import fs from 'node:fs'
import path from 'node:path'
import assert from 'node:assert/strict'

// 只检查离线工具，保存测试记录的浏览器下载目录也限制在本次临时配置之外的独立目录。
const folder=fs.mkdtempSync(path.join(root,'artifacts','view-'))
console.log(path.basename(folder))
await browser(async({open,ev,send,wait,frames,shot,version})=>{
  console.log(version)
  for(const [w,h] of [[1366,768],[390,844],[320,420],[812,320]]){
    await open('index.html',w,h,'!!document.querySelector("#value9")',w<1000)
    const assertPage=async()=>assert.ok(await ev('document.documentElement.scrollWidth <= innerWidth+1'))
    const click=async id=>{await ev('document.getElementById('+JSON.stringify(id)+').click();true');await frames()}
    await assertPage()
    assert.ok(await ev('document.querySelector("#scores").innerText.includes("已判 0 / 10")'))
    await shot(path.join(folder,w+'.png'))
    await click('history')
    assert.ok(await ev('document.querySelector("#scores").innerText.includes("拦截")'))
    await click('export')
    const text=await ev('document.querySelector("#data").value')
    assert.equal(JSON.parse(text).items[5].value,'5')
    await send('Browser.setDownloadBehavior',{behavior:'allow',downloadPath:folder})
    await click('save')
    let files=[]
    for(let i=0;i<60;i++){
      files=fs.readdirSync(folder).filter(x=>x.endsWith('.json'))
      if(files.length===1)break
      await new Promise(r=>setTimeout(r,50))
    }
    assert.equal(files.length,1)
    const file=path.join(folder,files[0])
    assert.equal(fs.readFileSync(file,'utf8'),text)
    await click('b')
    assert.equal(await ev('document.getElementById("data").value'),'')
    assert.equal(await ev('document.getElementById("model").value'),'')
    const duplicate=text.replace('"gate":','"gate":"通过","gate":')
    await ev('document.getElementById("data").value='+JSON.stringify(duplicate))
    await click('import')
    assert.equal(await ev('document.getElementById("gate").value'),'')
    const setProject=value=>ev('(()=>{const p=document.getElementById("project");p.value='+JSON.stringify(value)+';p.dispatchEvent(new Event("input"));return true})()')
    await setProject('demo@example.invalid')
    await click('export')
    assert.ok(await ev('document.getElementById("status").innerText.includes("先脱敏")'))
    await click('save')
    assert.ok(await ev('document.getElementById("status").innerText.includes("未保存")'))
    await setProject('')
    await ev('document.getElementById("data").value="{}"')
    await click('import')
    assert.ok(await ev('document.querySelector("#status").innerText.includes("没有载入")'))
    const {root:doc}=await send('DOM.getDocument')
    const {nodeId}=await send('DOM.querySelector',{nodeId:doc.nodeId,selector:'#file'})
    await send('DOM.setFileInputFiles',{nodeId,files:[file]})
    await wait('document.getElementById("gate").value==="失败"')
    await click('export')
    assert.equal(await ev('document.getElementById("data").value'),text)
    fs.renameSync(file,path.join(folder,w+'-sample.txt'))
    await assertPage()
    await click('a')
    assert.equal(await ev('document.getElementById("gate").value'),'失败')
    await open('index.html',w,h,'!!document.querySelector("#value9")',w<1000)
    assert.equal(await ev('document.getElementById("gate").value'),'')
    await ev('document.querySelector("#data").value='+JSON.stringify(text))
    await click('import')
    assert.equal(await ev('document.querySelector("#gate").value'),'失败')
    console.log(w,h,'通过')
  }
})
