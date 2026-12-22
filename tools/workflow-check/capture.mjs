// 先取报错现场，再碰输入框。自动滚动或聚焦都会改变遮挡证据。
import { browser, root } from './browser.mjs'
import fs from 'node:fs'
import path from 'node:path'
import {createHash} from 'node:crypto'
import {reach,tap} from './touch.mjs'

const folder = path.resolve(process.argv[2])
if (path.dirname(folder) !== path.join(root, 'artifacts')) throw Error('仅写本轮证据目录')
const results = {}
await browser(async ({send, open, wait, frames, shot, ev, version}) => {
  for (const id of ['U2', 'U1','U4','U3']) {
    const gesture = ['U3','U4'].includes(id)
    for (const size of gesture ? [[320,420],[812,320]] : [[390,420], [320,420], [390,844], [1366,768]]) {
      const [width,height] = size
      const label = id+'-'+size.join('x')
      const start = performance.now()
      await open('booking.html?'+id, width, height, '!!document.querySelector("form")?.onsubmit',gesture||width<600)
      const state = () => ev(`(()=>{
        const box = s => {
          const el=q(s), b=el.getBoundingClientRect()
          const x=b.x+b.width/2, y=b.y+b.height/2, at=document.elementFromPoint(x,y)
          return {x,y,hit:at===el,at:at?.tagName??null,inside:b.width>0&&b.height>0&&b.left>=0&&
            b.right<=innerWidth&&b.top>=0&&b.bottom<=innerHeight}
        }
        return {layout:document.body.dataset.type,value:q('input').value,scrollY,
          alert:q('aside').innerText,hidden:q('aside').hidden,input:box('input'),
          hint:box('aside'),button:box('button'),disabled:q('button').disabled,
          output:q('output').textContent,accepted}
      })()`)
      async function click({x,y}) {
        if (gesture || width < 600) {
          await send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x,y}]})
          await send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]})
        } else {
          for (const type of ['mousePressed','mouseReleased']) {
            await send('Input.dispatchMouseEvent',{type,x,y,button:'left',clickCount:1})
          }
        }
        await frames()
      }

      const before = await state()
      if (before.layout !== id) throw Error('未切换到目标入口')
      await click(before.button)
      await wait("!q('aside').hidden")
      await frames()
      const error = await state()
      const file = path.join(folder,label+'.png')
      await shot(file)
      const sha256 = createHash('sha256').update(fs.readFileSync(file)).digest('hex')
      const uri = 'data:image/png;base64,'+fs.readFileSync(file).toString('base64')
      if (!await ev(`(async()=>{const im=new Image();im.src='${uri}';await im.decode()
        return im.naturalWidth===${width}&&im.naturalHeight===${height}})()`)) throw Error('截图无法解码或尺寸不符')
      await click(error.input)
      await wait("document.activeElement===q('input')")
      await ev("q('input').select()")
      await send('Input.insertText',{text:'3'})
      await frames()
      const edit = await state()
      let touch=null,done=null,final=null
      if(gesture){
        const measure=async()=>{
          const s=await state()
          return {...s.button,scroll:s.scrollY,disabled:s.disabled,accepted:s.accepted}
        }
        touch=await reach({send,measure,limit:2,swipe:{x:width/2,start:height-35,end:40}})
        if(touch.ready)await tap(send,await measure())
      }else await click(edit.button)
      if(!gesture || touch.ready){
        await wait('accepted>0')
        await frames()
        done=await state()
        await click(done.button)
        await frames()
      }
      final=await state()
      results[label] = {size,sha256,before,error,edit,touch,done,final,ms:Math.round(performance.now()-start)}
      fs.writeFileSync(path.join(folder,'ui.json'),JSON.stringify({version,results},null,2))
    }
  }
})
