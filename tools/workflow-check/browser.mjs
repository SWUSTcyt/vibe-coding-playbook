// 使用本机 Chrome 的管道接口。临时配置只放在本目录，绝不连接用户正在使用的浏览器。
import {spawn} from 'node:child_process'
import {once} from 'node:events'
import fs from 'node:fs'
import path from 'node:path'
import {fileURLToPath,pathToFileURL} from 'node:url'
export const root=path.dirname(fileURLToPath(import.meta.url))
export async function browser(work){
 fs.mkdirSync(path.join(root,'artifacts'),{recursive:true})
 const profile=fs.mkdtempSync(path.join(root,'artifacts','profile-'))
 const child=spawn(process.env.RETRO_CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
 ['--headless=new','--remote-debugging-pipe','--user-data-dir='+profile,'--no-first-run','--no-default-browser-check',
 '--disable-background-networking','--disable-sync','--disable-component-update','--disable-extensions',
 '--disable-breakpad','--disable-crash-reporter','--disable-default-apps','--no-pings','--disable-quic',
 '--host-resolver-rules=MAP * ~NOTFOUND','--proxy-server=127.0.0.1:1','about:blank'],
 {windowsHide:true,stdio:['ignore','ignore','pipe','pipe','pipe'],env:{...process.env,TEMP:profile,TMP:profile}})
 let stderr='', seq=0, buffer='', session
 child.stderr.on('data',d=>stderr=(stderr+d).slice(-2000))
 const ended=new Promise(resolve=>child.once('close',resolve)), pending=new Map()
 child.stdio[4].setEncoding('utf8').on('data',s=>{
  buffer+=s
  for(let i;(i=buffer.indexOf('\0'))>=0;){
   let msg=JSON.parse(buffer.slice(0,i));buffer=buffer.slice(i+1)
   pending.get(msg.id)?.(msg)
  }
 })
 const send=(method,params={},sessionId=session)=>new Promise((resolve,reject)=>{
  const id=++seq
  const timer=setTimeout(()=>{pending.delete(id);reject(Error(method+' timeout '+stderr))},12000)
  pending.set(id,m=>{clearTimeout(timer);pending.delete(id);m.error?reject(Error(JSON.stringify(m.error))):resolve(m.result)})
  child.stdio[3].write(JSON.stringify({id,method,params,sessionId})+'\0')
 })
 const ev=async expression=>{
  const m=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true})
  if(m.exceptionDetails)throw Error(JSON.stringify(m.exceptionDetails))
  return m.result.value
 }
 const wait=async expr=>{for(let i=0;i<120;i++){
  if(await ev(expr))return
  await new Promise(r=>setTimeout(r,25))
 }throw Error('未就绪 '+expr)}
 const frames=()=>ev('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(true))))')
 const open=async(file,width,height,ready,mobile=width<600)=>{
  if(session)await send('Page.close')
  session=undefined
  const {targetId}=await send('Target.createTarget',{url:'about:blank'})
  session=(await send('Target.attachToTarget',{targetId,flatten:true})).sessionId
  await send('Network.enable')
  await send('Network.setBlockedURLs',{urls:['http://*','https://*','ws://*','wss://*']})
  await send('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile})
  await send('Emulation.setTouchEmulationEnabled',{enabled:mobile})
  const [doc,query='']=file.split('?');const url=pathToFileURL(path.join(root,doc));url.search=query;await send('Page.navigate',{url:url.href})
  await wait(ready);await frames()
 }
 const shot=async name=>fs.writeFileSync(name,Buffer.from((await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:false})).data,'base64'))
 try{
  await once(child,'spawn'); const version=(await send('Browser.getVersion')).product
  await work({send,ev,open,wait,frames,shot,version})
 }finally{
  session=undefined
  if(child.pid && child.exitCode===null)await send('Browser.close').catch(()=>child.kill())
  const code=await ended
  if(code!==0){process.exitCode=2;console.error('Chrome 非正常退出',code,stderr)}
  if(path.dirname(profile)===path.join(root,'artifacts')&&path.basename(profile).startsWith('profile-'))
    fs.rmSync(profile,{recursive:true,force:true,maxRetries:6,retryDelay:200})
 }
}
