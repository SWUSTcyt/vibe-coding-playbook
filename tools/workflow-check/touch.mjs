// Chromium 触摸助手。调用方提供同一页的 CDP send、只读测量函数和手指起止点。
// 不自动聚焦、不改滚动位置、不自动提交。业务成功与否由调用方用最终状态判断。
const pause=ms=>new Promise(resolve=>setTimeout(resolve,ms))
const usable=b=>b.inside===true && b.hit===true && b.disabled===false &&
  Number.isFinite(b.x) && Number.isFinite(b.y) && b.x>=0 && b.y>=0
const dispatch=(send,type,point)=>send('Input.dispatchTouchEvent',{type,touchPoints:point?[point]:[]})

export async function tap(send,box){
  if(!usable(box))throw Error('目标不完整、被遮住、已禁用或未测量')
  await dispatch(send,'touchStart',{x:box.x,y:box.y})
  await dispatch(send,'touchEnd')
}

export async function reach({send,measure,swipe,limit=4}){
  const {x,start,end}=swipe
  if(![x,start,end].every(Number.isFinite)||x<0||end<0||end>=start||
     !Number.isInteger(limit)||limit<1||limit>20)throw Error('上滑参数无效')
  const steps=[await measure()],gestures=[]
  while(!usable(steps.at(-1)) && steps.length<=limit){
    const events=[]
    const record=async(type,point)=>{
      await dispatch(send,type,point)
      events.push(point?[type,point.x,point.y]:[type])
    }
    await record('touchStart',{x,y:start})
    try{
      for(let i=1;i<=10;i++){
        await pause(20)
        await record('touchMove',{x,y:start+(end-start)*i/10})
      }
      await pause(100)
    }finally{
      await record('touchEnd')
    }
    await pause(160)
    gestures.push(events)
    steps.push(await measure())
  }
  return {ready:usable(steps.at(-1)),steps,swipe,gestures}
}
