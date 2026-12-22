const assert=require('node:assert/strict')
const S=require('./score.js')
let n=0
function test(label,fn){fn();n++;console.log('ok',label)}
const a=S.blank()
S.keys.forEach(k=>a[k]='记录-'+k)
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
 for(const proof of ['-','N/A','无','待验证','待补','暂无','未提供']){
  assert.equal(S.calc(alt({proof})).gate,'待核证据')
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
console.log(n,'项评分自检完成')
