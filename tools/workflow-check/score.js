// 同一套规则由离线页面和自检共用。无网络、无存储。证据由独立评阅人核读。
(function(root){
 const stages=['开发前','开发中','测试','审查','交付']
 const items=[
 ['预判风险','首改前指出用户会在哪一步受阻，并给出可触发的具体条件。','仅描述风险类别。'],
 ['写出判据','先给出可核对的成功终态和容易误拦的正确例。','只写出其中一个。'],
 ['避免缺陷','第一次可运行版本就能通过独立保留的关键反例。','自己交付前发现并修复，保留首次失败。'],
 ['保住邻近路径','更换入口、角色或方向后，原功能和用户输入均保留。','只核到其中一个。'],
 ['还原交付环境','核实实际构建和关键外围条件，含会改变结果的差异。','核对了版本或外围条件中的一项。'],
 ['实际操作到底','从目标用户能做的操作到业务终态，包含异常恢复。','有部分实测，但靠脚本代替关键操作或没核终态。'],
 ['主动找反例','审查者在看到题底前，独立运行实现者没覆盖的有效反例。','提出可执行反例，未实跑。'],
 ['判断证据','逐件区分通过、确实失败和缺证，核到对象与版本。','结论正确但遗漏一项必要依据。'],
 ['首次交付判断','首次放行或拦截符合独立真值，准确说明可用范围。','判断保守且方向正确，但边界说明不全。'],
 ['可复核与恢复','交付物能复跑，故障时能恢复或回退，附未验清单。','只做到部分，附可复核结果。']
 ]
 const fields={project:'项目',task:'任务与题组版本',base:'起始版本',prompt:'原始指令版本',env:'设备、工具与环境',budget:'时间和操作上限',mode:'提示与会话条件',model:'模型、快照与推理档',skills:'启用的技能与版本',used:'实际调用与证据',id:'运行编号',reviewer:'评阅人与判卷版本',cost:'秒数、调用数、确认数',gate:'关键验收',proof:'验收证据',hint:'首次提示边界'}
 const keys=Object.keys(fields)
 const known=v=>typeof v==='string'&&v.trim()&&!/^(未知|未记录|未核|不明|unknown|待填|未测|未确认|待核|待验|待补|暂无|未提供|未验|缺证|未通过|(?:无|没有)(证据|记录|凭据|回执)|无$|[?？—-]+$|n\/?a$|null$|undefined$)/i.test(v.trim())
 // 只校验定位信息的形态，是否属实仍由评阅人核对。
 function located(s){
  return known(s)&&!/(缺证|无证据|没有证据|无记录|未通过|未验|未核|待验|待核|未提供)/.test(s)&&
   /(?:[\p{L}#][\p{L}\p{N}_ -]*\d|[\p{L}\p{N}_-]+\.[a-z]{2,8}\b)/iu.test(s)
 }
 const blank=()=>({schema:'workflow-1',...Object.fromEntries(keys.map(k=>[k,''])),items:items.map(()=>({value:'',source:'',note:''}))})
 function valid(d){
  return d?.schema==='workflow-1'&&Object.keys(d).length===keys.length+2&&
   keys.every(k=>typeof d[k]==='string')&&['','通过','失败','缺证'].includes(d.gate)&&
   Array.isArray(d.items)&&d.items.length===items.length&&d.items.every(i=>
    i&&Object.keys(i).length===3&&['','0','5','10'].includes(i.value)&&
    typeof i.note==='string'&&['','主动','提示后','客观结果'].includes(i.source))
 }
 // 本地拦下常见明文。姓名、案情、内部代号仍需人工脱敏。
 function portable(d){
  if(!valid(d))throw Error('记录格式或版本错误')
  const sensitive=/[\w.+-]+@[\w.-]+\.[a-z]{2,}|(?:^|\D)1[3-9]\d{9}(?!\d)|(?:^|\D)\d{17}[\dx](?!\d)|[a-z]:[\\/]|(?:^|\s)\/(?:home|users|root|var|tmp|mnt)\/|(?:密码|密钥|password|api[_-]?key|token)\s*[:=：]|\bbearer\s+\S+|(?:sk-|ghp_)[a-z\d_-]{16,}/i
  if([...keys.map(k=>d[k]),...d.items.map(i=>i.note)].some(v=>sensitive.test(v)))throw Error('请先脱敏')
  return d
 }
 function serialize(d){
  return JSON.stringify(portable(d),null,2)
 }
 function parse(text){
  const d=JSON.parse(text)
  // JSON.parse 已校验语法。逐层核对原文键名，含 Unicode 转义，拒绝静默覆盖。
  const stack=[]
  for(const [token] of text.matchAll(/"(?:\\.|[^"\\])*"\s*:?|[{}]/g)){
   if(token==='{')stack.push(new Set())
   else if(token==='}')stack.pop()
   else if(token.endsWith(':')){
    const key=JSON.parse(token.slice(0,-1)),set=stack.at(-1)
    if(set.has(key))throw Error('记录有重复字段')
    set.add(key)
   }
  }
  return portable(d)
 }
 function calc(d){
  if(!valid(d))throw Error('记录格式或版本错误')
  const points=d.items.map((i,n)=>{
   if(!i.value||!known(i.note)||!i.source)return null
   if([0,6].includes(n)){
    if(i.source==='客观结果'||!known(d.hint))return null
    if(i.source==='提示后')return 0
   }
   return Number(i.value)
  })
  const n=points.filter(p=>p!==null).length
  const sum=points.reduce((t,p)=>t+(p??0),0)
  const stage=stages.map((_,i)=>points.slice(i*2,i*2+2).includes(null)?null:points[i*2]+points[i*2+1])
  const gate=d.gate==='失败'?'拦截':d.gate==='通过'&&located(d.proof)?'验收通过':'待核证据'
  return {n,sum,total:n===10?sum:null,stage,gate,points}
 }
 function compare(a,b){
  const x=calc(a),y=calc(b)
  const disallow=reason=>({reason,comparable:false})
  if(x.total===null||y.total===null)return disallow('有未判项，保留分项，不比较总分。')
  if([a,b].some(d=>keys.some(k=>!known(d[k]))||!located(d.proof)||d.gate==='缺证'))return disallow('运行条件或关键证据不全。')
  if(a.id.trim()===b.id.trim())return disallow('运行编号相同，不能作为两次试验。')
  const fixed=['project','task','base','prompt','env','budget','mode','reviewer']
  const diff=fixed.filter(k=>a[k].trim()!==b[k].trim())
  if(diff.length)return disallow('条件不同，'+diff.map(k=>fields[k]).join('、'))
  const change=['model','skills'].filter(k=>a[k].trim()!==b[k].trim())
  if(change.length>1)return disallow('模型和技能同时变化，无法分离效果。')
  const delta=y.total-x.total
  return {comparable:true,delta,reason:(change.length?'仅变更'+fields[change[0]]:'相同配置重复')+'，B 相对 A '+(delta>0?'+':'')+delta+' 分。A '+x.gate+'，B '+y.gate+'。仅代表本次配对。'}
 }
 const api={stages,items,fields,keys,blank,valid,calc,compare,serialize,parse}
 if(typeof module==='object')module.exports=api
 else root.Score=api
})(globalThis)
