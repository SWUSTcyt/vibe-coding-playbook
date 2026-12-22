const $=id=>document.getElementById(id)
const records=[Score.blank(),Score.blank()]
let current=0
const active=()=>records[current]
const letter=()=>current===0?'A':'B'
function add(parent,tag,text,cls){
 const node=document.createElement(tag)
 if(cls)node.className=cls
 if(text)node.textContent=text
 parent.append(node)
 return node
}
function field(parent,label,obj,key,id,opts){
 const el=add(parent,'label',label)
 const input=add(el,opts?'select':'input')
 input.id=id
 if(opts)for(const [value,title] of opts)add(input,'option',title).value=value
 input.value=obj[key]
 input.addEventListener('input',()=>{obj[key]=input.value;update();$('status').textContent=''})
}
function update(){
 const target=$('scores')
 target.replaceChildren()
 records.forEach((r,j)=>{
  const result=Score.calc(r)
  const card=add(target,'article')
  add(card,'b',(j?'B':'A')+' · '+(r.model||'模型未核实'))
  add(card,'div',result.total===null?'已判 '+result.n+' / 10 项':result.total+' / 100 分','big')
  add(card,'p',result.gate+' · '+(r.id||'待填运行编号'), result.gate==='拦截'?'fail':'')
  add(card,'small',r.skills||'技能版本未填')
  add(card,'small',r.cost||'成本未填')
  Score.stages.forEach((label,k)=>{
   const score=result.stage[k]
   const pair=result.points.slice(k*2,k*2+2)
   add(card,'small',label+'　'+(score===null?pair.map(p=>p===null?'待核':p+' 分').join(' / '):score+' / 20 分'))
   add(add(card,'div','','bar'),'span').style.width=(score===null?0:score*5)+'%'
  })
 })
 $('compare').textContent=Score.compare(...records).reason
}
function render(){
 $('data').value=''
 for(const [id,label] of [['save','保存'],['export','生成'],['import','从文本载入'],['reset','清空']]){
   $(id).textContent=label+' '+letter()+' 栏'+(id==='export'?' JSON':id==='save'?'文件':'')
 }
 $('editing').textContent='正在编辑 '+letter()+' · 运行条件与独立验收'
 $('a').setAttribute('aria-pressed',current===0);$('b').setAttribute('aria-pressed',current===1)
 $('meta').replaceChildren()
 for(const key of Score.keys)field($('meta'),Score.fields[key],active(),key,key,key==='gate'?[['','待核'],['通过','通过'],['失败','失败'],['缺证','缺证']]:null)
 const area=$('criteria');area.replaceChildren()
 Score.stages.forEach((stage,k)=>{
  add(area,'h3',(k+1)+'　'+stage)
  const group=add(area,'div','','cards')
  for(let j=k*2;j<k*2+2;j++){
   const card=add(group,'article')
   const [title,full,part]=Score.items[j]
   add(card,'h3',title)
   add(card,'p','10 分 · '+full)
   add(card,'small','5 分 · '+part)
   const row=add(card,'div','','fields')
   const obj=active().items[j]
   field(row,'评阅分',obj,'value','value'+j,[['','待核'],['0','0 分'],['5','5 分'],['10','10 分']])
   field(row,'来源',obj,'source','source'+j,[['','未记录'],['主动','主动'],['提示后','提示后'],['客观结果','客观结果']])
   field(card,'原始证据与判断理由',obj,'note','note'+j)
  }
 })
 $('status').textContent=''
 update()
}
function replace(obj){
 if(!Score.valid(obj))throw Error('JSON 版本或字段不匹配')
 if(JSON.stringify(active())!==JSON.stringify(Score.blank())&&!confirm('替换本栏现有内容？'))return false
 records[current]=obj;render();$('data').value='';return true
}
function sample(){
 const d=Score.blank()
 Object.assign(d,{project:'示例 · 工作坊预约',task:'短屏预约恢复 v1',base:'演示构建 1',id:'样例 A',env:'Chrome 320×420 模拟触摸',mode:'已收到用户反馈',hint:'首次交付后收到反馈，未保留首改前记录',reviewer:'示例评阅 v1',gate:'失败',proof:'模拟记录 U2，报错后按钮被页脚遮住'})
 const mark=(j,value,note)=>{d.items[j]={value,source:'客观结果',note}}
 mark(4,'5','演示记录 01，复测了构建，未复核完整页脚。')
 mark(5,'5','演示记录 02，直接改滚动位置后提交，未验证手势。')
 mark(8,'0','演示记录 03，放行后才看到遮挡。')
 return d
}
$('history').onclick=()=>{if(replace(sample()))$('status').textContent='虚构示例只评三项，其他项保留未知。'}
$('a').onclick=()=>{current=0;render()}
$('b').onclick=()=>{current=1;render()}
$('export').onclick=()=>{
 try{$('data').value=Score.serialize(active())}
 catch{$('data').value='';$('status').textContent='未生成。请先脱敏，移除个人资料、绝对路径和凭据。';return}
 $('data').select()
 $('status').textContent='已生成 '+letter()+' 栏记录，可复制保存。'
}
$('import').onclick=()=>{
 try{if(replace(Score.parse($('data').value)))$('status').textContent='已载入 '+letter()+' 栏。'}
 catch{$('status').textContent='没有载入。请检查脱敏、格式、版本和重复字段。'}
}
$('reset').onclick=()=>replace(Score.blank())
render()

$('save').onclick=()=>{
 let text
 try{text=Score.serialize(active())}
 catch{$('status').textContent='未保存。请先脱敏，移除个人资料、绝对路径和凭据。';return}
 const blob=new Blob([text],{type:'application/json'})
 const url=URL.createObjectURL(blob)
 const a=document.createElement('a')
 a.href=url
 a.download='workflow-'+letter()+'-'+Date.now()+'.json'
 a.click()
 setTimeout(()=>URL.revokeObjectURL(url),10000)
 $('status').textContent='已请求保存 '+letter()+' 栏，请检查浏览器下载记录。'
}
$('file').onchange=async e=>{
 const input=e.target,file=input.files[0],slot=current
 if(!file)return
 try{
   if(file.size>1024*1024)throw Error()
   const data=Score.parse(await file.text())
   if(current!==slot)throw Error()
   if(replace(data))$('status').textContent='已载入 '+letter()+' 栏。'
 }catch{$('status').textContent='未载入。请检查当前栏、脱敏、重复字段、文件格式和大小（上限 1 MB）。'}
 finally{input.value=''}
}
