// 复用调用者已经打开的 Playwright 页面。仅在内存保存截图，显式 save 后写入本地文件。
const fs = require('node:fs');
const path = require('node:path');
const probe = fs.readFileSync(path.join(__dirname,'inspect-viewport.js'),'utf8');
const esc = v => String(v).replace(/[&<>"']/g,c => ({
  '&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'
})[c]);
function status(t) {
  if (!t.count) return '未匹配';
  const choices = t.items.filter(x=>x.inView);
  if (!choices.length) return '当前视口不可见';
  return [...new Set(choices.map(x=>[x.clipped?'局部裁切':'在视口内',x.disabled?'禁用':'',x.centerHit?'':'中心未命中'].filter(Boolean).join(' · ')))].join(' / ');
}
module.exports = function visualPass({title,version,scope}) {
  const rows=[];
  async function capture(page,{step,point,targets={},frame=page,mask=[],caption=''}) {
    if (!step || !point) throw Error('请填写步骤与判断依据');
    await frame.evaluate(async()=>{await document.fonts.ready;await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r())))});
    const selectors=Object.values(targets);
    const data=await frame.evaluate('('+probe+'\n)('+JSON.stringify(selectors)+')');
    const view=page.viewportSize()||await page.evaluate(()=>({width:innerWidth,height:innerHeight}));
    const image=await page.screenshot({type:'jpeg',quality:81,fullPage:false,mask,scale:'css'});
    const labels=Object.keys(targets).map((name,i)=>name+' · '+status(data.targets[i]));
    if (data.overflowX) labels.unshift('横向溢出 '+data.overflowX+' px');
    if (frame!==page) labels.push('测量仅限内层文档');
    rows.push({step,point,view,labels,image,caption});
    return data;
  }
  function save(file) {
    if (!rows.length) throw Error('没有可展示的截图');
    const steps=[...new Set(rows.map(r=>r.step))];
    const link=(step,i)=>'<a href="#s'+i+'">'+esc(step)+'</a>';
    const sections=steps.map((step,i)=>{
      const list=rows.filter(r=>r.step===step).sort((a,b)=>b.view.width-a.view.width);
      const cards=list.map(r=>'<figure style="flex:'+r.view.width+' 1 0"><figcaption>'+r.view.width+' × '+r.view.height+' '+esc(r.caption)+'</figcaption><button aria-label="放大 '+esc(step)+'"><img loading="lazy" alt="'+esc(step)+'" src="data:image/jpeg;base64,'+r.image.toString('base64')+'"></button><small>'+r.labels.map(esc).join('<br>')+'</small></figure>').join('');
      return '<section id="s'+i+'"><h2><b>'+String(i+1).padStart(2,'0')+'</b>'+esc(step)+'</h2><p>'+[...new Set(list.map(r=>r.point))].map(esc).join('<br>')+'</p><div>'+cards+'</div></section>';
    }).join('');
    const html=`<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${esc(title)}</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#101112;color:#f8f4ec;font:16px/1.6 system-ui,"Microsoft Yahei",sans-serif}
main{max-width:1500px;margin:auto;padding:5vw 4vw}h1,h2,p{margin:0}h1{font-size:clamp(30px,4vw,64px);letter-spacing:-.03em}
header,section{padding:32px 0;border-bottom:1px solid #383738}p{color:#d1cfcb;max-width:54em;margin:10px 0 22px}b,a,em{font-style:normal;font-weight:500;color:#eac584;margin-right:18px}
nav{display:flex;flex-wrap:wrap;gap:10px}a{text-underline-offset:5px}
section div{display:flex;align-items:start;gap:20px}figure{min-width:0;margin:0}figure img{object-fit:contain;max-height:90vh;object-position:top left}
img,button{display:block;width:100%}button{cursor:zoom-in;border:none;padding:0;background:none}button:focus-visible{outline:3px solid #eac584}figcaption,small{display:block;color:#b9b6af;margin:8px 0}
dialog{padding:0;border:0;background:#101112;max-width:98vw;max-height:98vh}dialog::backdrop{background:#000d}dialog button{cursor:zoom-out}dialog img{width:auto;height:auto;max-height:96vh;max-width:96vw}
@media(max-width:800px){section div{display:block}figure+figure{margin-top:24px}section img{max-height:85vh;object-fit:contain;object-position:left top}h2{font-size:21px}}
</style><main><header><em>${esc(version)}</em><h1>${esc(title)}</h1><p>${esc(scope)}</p><nav>${steps.map(link).join('')}</nav></header>${sections}
<p>点击截图放大，按 Esc 或再次点击返回。几何测量只反映截图时的视口，实际动作、权限和真人理解需另验。</p></main><dialog><button aria-label="关闭预览"><img alt=""></button></dialog>
<script>const modal=document.querySelector('dialog');document.querySelectorAll('figure button').forEach(btn=>btn.onclick=()=>{modal.querySelector('img').src=btn.querySelector('img').src;modal.showModal()});modal.onclick=()=>modal.close()</script></html>`;
    fs.mkdirSync(path.dirname(file),{recursive:true});
    fs.writeFileSync(file,html,{flag:'wx'});
    return rows.length;
  }
  return {capture,save};
};
