const assert=require('node:assert/strict')
const loaded=require('./score.js')
const S=loaded.blank ? loaded : globalThis.Score
let n=0
function test(label,fn){fn();n++;console.log('ok',label)}
const a=S.blank()
S.keys.forEach(k=>a[k]='记录-'+k)
a.proof='检查记录 WC-01'
a.gate='通过'
for(const i of a.items)Object.assign(i,{value:'10',source:'主动',note:'合成自检证据'})
const alt=(patch={})=>({...structuredClone(a),id:'B',...patch})
test('空卷不计零分',()=>assert.equal(S.calc(S.blank()).total,null))
test('完整记录',()=>assert.equal(S.calc(a).total,100))
test('事后提示不计主动分',()=>{const b=alt();b.items[0].source=b.items[6].source='提示后';assert.equal(S.calc(b).total,80)})
test('缺首次提示顺序',()=>assert.equal(S.calc(alt({hint:''})).n,8))
test('高分仍拦截',()=>assert.equal(S.calc(alt({gate:'失败'})).gate,'拦截'))
test('通过必须有证据',()=>assert.equal(S.calc(alt({proof:'未知'})).gate,'待核证据'))
test('只变模型可配对',()=>assert.ok(S.compare(a,alt({model:'另一个模型'})).comparable))
test('同模型配对评技能',()=>{const b=alt({skills:'精简'});b.items[7].value='5';assert.equal(S.compare(a,b).delta,-5)})
test('不同题不配对',()=>assert.ok(!S.compare(a,alt({task:'新任务'})).comparable))
test('多重变化不配对',()=>assert.ok(!S.compare(a,alt({model:'新模型',skills:'另配'})).comparable))
test('拒绝同卷或格式错误',()=>{assert.ok(!S.compare(a,a).comparable);assert.throws(()=>S.calc({}))})
test('无来源不配对',()=>{const b=alt();b.items[4].note='';assert.ok(!S.compare(a,b).comparable)})

test('未知占位符不能作为放行依据',()=>{
 for(const proof of ['-','N/A','无','待验证','待补','暂无','未提供','无证据','未验','无记录','未通过','未通过 #12','没有证据','随便填','123']){
  assert.equal(S.calc(alt({proof})).gate,'待核证据')
  assert.equal(S.compare(a,alt({proof})).comparable,false)
 }
})
test('脱敏证据编号或记录位置才可放行',()=>{
 for(const proof of ['WC-01','本地回执 42','ui.json','checks/现场.png','#32']){
  assert.equal(S.calc(alt({proof})).gate,'验收通过',proof)
 }
})
test('缺证的高分不作比较',()=>assert.ok(!S.compare(a,alt({gate:'缺证'})).comparable))
test('额外字段不可经导入带入导出',()=>{
 assert.ok(!S.valid(alt({unrelated:'冗余'})))
 const b=alt();b.items[1].other='多余字段';assert.ok(!S.valid(b))
})
test('错误判卷及无主动证据',()=>{
 const b=alt();b.items[0].source='客观结果';assert.equal(S.calc(b).n,9)
 b.items[1].value='20';assert.equal(S.valid(b),false)
})
test('重复裁决或嵌套分数不能用后值覆盖',()=>{
 const text=JSON.stringify(a)
 assert.deepEqual(S.parse(text),a)
 assert.throws(()=>S.parse(text.replace('"gate":','"gate":"失败","g\\u0061te":')))
 assert.throws(()=>S.parse(text.replace('"value":','"value":"0","value":')))
 assert.throws(()=>S.parse('{}'))
})
test('导入导出拒绝明显的个人资料和凭据，保留相对路径',()=>{
 for(const project of ['a@example.invalid','D:\\work\\name','/Users/example/file','密钥=example','Bearer example123','13800000000']){
  const d=alt({project})
  assert.throws(()=>S.serialize(d))
  assert.throws(()=>S.parse(JSON.stringify(d)))
 }
 assert.equal(S.parse(S.serialize(alt({proof:'logs/a.png'}))).proof,'logs/a.png')
})
console.log(n,'项评分自检完成')
