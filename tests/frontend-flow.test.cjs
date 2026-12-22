/* 使用 Node 内置测试器。只模拟测量需要的布局属性，实际触摸另在产品上验证。 */
const { test } = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const vm = require('node:vm');
const scripts = path.resolve(__dirname, '../skills/frontend-flow/scripts');
const file = path.join(scripts, 'inspect-viewport.js');
const source = fs.readFileSync(file, 'utf8');
const visualPass = require(path.join(scripts, 'visual-pass.cjs'));

function fixture() {
  const root = { clientWidth: 320, clientHeight: 480, scrollWidth: 337 };
  const rect = { x: 8, y: 10, width: 100, height: 40, left: 8, top: 10, right: 108, bottom: 50 };
  const button = {
    matches: () => false, closest: () => null, contains: node => node === button,
    getBoundingClientRect: () => rect, parentElement: root
  };
  const document = {
    documentElement: root, querySelectorAll: s => s === '#save' ? [button] : [],
    elementFromPoint: () => button, fonts: { ready: Promise.resolve() }
  };
  const context = vm.createContext({
    document, innerWidth: 320, innerHeight: 480, requestAnimationFrame: fn => fn(),
    getComputedStyle: el => ({ visibility: 'visible', opacity: 1, ...el.style })
  });
  const inspect = vm.runInContext(source, context, { filename: file });
  const item = () => inspect(['#save']).targets[0].items[0];
  return { document, context, button, item, inspect };
}

test('正常、未匹配、中心被覆盖、禁用和透明', () => {
  const { document, button, item, inspect } = fixture();
  assert.equal(inspect().overflowX, 17);
  assert.equal(inspect(['#absent']).targets[0].count, 0);
  assert.equal(item().centerHit, true);
  assert.equal(item().clipped, false);
  document.elementFromPoint = () => ({});
  button.matches = () => true;
  assert.equal(item().centerHit, false);
  assert.equal(item().disabled, true);
  button.style = { opacity: 0 };
  assert.equal(item().centerHit, null);
});

test('祖先容器裁切或完全隐藏', () => {
  const { button, item } = fixture();
  button.parentElement = {
    clientWidth: 80, clientHeight: 30, clientLeft: 0, clientTop: 0,
    style: { overflowX: 'hidden', overflowY: 'hidden' },
    getBoundingClientRect: () => ({ left: 0, top: 0 })
  };
  assert.equal(item().clipped, true);
  assert.equal(item().inView, true);
  button.parentElement.clientHeight = 8;
  assert.equal(item().inView, false);
});

test('报告区分缺失、未命中和不可见，转义标题并拒绝覆盖', async t => {
  const { context, document, button } = fixture();
  const dir = fs.mkdtempSync(path.join(__dirname, '.visual-pass-'));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  const target = path.join(dir, 'check.html');
  const page = {
    evaluate: expr => vm.runInContext(typeof expr === 'string' ? expr : '(' + expr + ')()', context),
    viewportSize: () => null,
    screenshot: async options => {
      assert.equal(options.fullPage, false);
      assert.deepEqual(options.mask, ['mask']);
      return Buffer.from('sample');
    }
  };
  const run = visualPass({ title: '<标题>', version: 'v6', scope: '模拟' });
  assert.throws(() => run.save(target), /没有可展示/);
  await assert.rejects(run.capture(page, {}), /判断依据/);
  const input = { step: '提交', point: '是否可见', mask: ['mask'], targets: { 正常: '#save', 缺件: '#other' } };
  await run.capture(page, input);
  document.elementFromPoint = () => null;
  await run.capture(page, { ...input, frame: { evaluate: page.evaluate } });
  button.style = { visibility: 'hidden' };
  await run.capture(page, input);
  assert.equal(run.save(target), 3);
  const html = fs.readFileSync(target, 'utf8');
  for (const label of ['&lt;标题&gt;', '当前视口不可见', '中心未命中', '未匹配', '横向溢出 17 px', '内层文档']) {
    assert.ok(html.includes(label), label);
  }
  assert.throws(() => run.save(target), { code: 'EEXIST' });
  assert.equal(fs.readFileSync(target, 'utf8'), html);
});
