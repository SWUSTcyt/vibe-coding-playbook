import {test} from 'node:test'
import assert from 'node:assert/strict'
import {reach, tap} from './touch.mjs'

const box={inside:true,hit:true,disabled:false,x:100,y:200,scroll:60}
const off={...box,inside:false,hit:false,scroll:0,y:460}
const swipe={x:160,start:270,end:55}
function fixture(...states){
  const calls=[]
  const send=async(method,{type})=>{assert.equal(method,'Input.dispatchTouchEvent');calls.push(type)}
  return {calls,send,swipe,limit:2,measure:async()=>states.length>1?states.shift():states[0]}
}
test('可见不滑动，提交必须显式点按',async()=>{
  const run=fixture(box)
  const result=await reach(run)
  assert.equal(result.ready,true)
  assert.deepEqual(run.calls,[])
  await tap(run.send,result.steps.at(-1))
  assert.deepEqual(run.calls,['touchStart','touchEnd'])
})
test('移动后命中才可用，不能代替业务断言',async()=>{
  const run=fixture(off,box)
  const result=await reach(run)
  assert.ok(result.ready)
  assert.equal(result.steps.length,2)
  assert.equal(result.gestures.length,1)
  assert.deepEqual(result.gestures[0].map(event=>event[0]),run.calls)
  assert.deepEqual(result.gestures[0][0],['touchStart',160,270])
  assert.deepEqual(result.gestures[0].at(-2),['touchMove',160,55])
  assert.ok(run.calls.includes('touchMove'))
  assert.equal(run.calls.at(-1),'touchEnd')
})
test('有限次数后仍不可达，禁用或被遮挡不得点按',async()=>{
  const run=fixture(off)
  const result=await reach(run)
  assert.equal(result.ready,false)
  assert.equal(result.steps.length,3)
  for(const bad of [off,{...box,hit:false},{...box,disabled:true}, {inside:true,hit:true}]){
    await assert.rejects(tap(run.send,bad))
  }
  await assert.rejects(reach({...run,limit:Infinity}))
  await assert.rejects(reach({...run,swipe:{...swipe,end:300}}))
})
