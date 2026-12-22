# 工作流验收工具

直接打开 [index.html](index.html) 即可评分，页面离线运行。若只要评分，保留同目录的 index.html、score.js、ui.js。要跑回归，复制整个工具目录或解压下述 kit.zip 到一个新目录。已有项目中不覆盖同名文件，不必全量更新技能。日常任务只挑相关的用例，普通文案跳过。

## 第一次使用

在本目录运行。使用 Python 3.10+、Node.js 24 和本机 Chrome。已测 Windows、Python 3.10、Node 24、Chrome 159。浏览器路径不同时，将环境变量 RETRO_CHROME 设为 Chrome 可执行文件的绝对路径。不安装依赖。只测请求和状态时仅需 Python。

```powershell
python -B -X utf8 run.py verify
```

每次另建 `artifacts/verify-*/`。先看 `receipt.json` 的 exit 和 errors。成功时 `kit.zip` 只含清单中的通用文件。`real.json` 和 `clean.json` 各记录 23 项，后者在空目录解包后用新进程生成。`ui.json`、同名截图以及 clean/ 中的另一套现场用于复核。`view/` 是评分页模拟操作。失败时按已生成的部分定位，缺浏览器不影响单独跑 request 和 state。

**退出 0 代表工具识别结果符合预期，包含应当失败的坏件。** 退出 1 表示与预期不符，退出 2 表示缺少运行条件或证据。对单组或 all 加 `--strict` 时，任何预埋坏件都会使该次检查返回 1。verify 只用于工具自身复核。没有读取你的产品、发模型请求、自动交付或安装到其他目录。

| 手动命令 | 看什么 | 换到项目里怎样用 |
|---|---|---|
| `python -B run.py request` | 6 组共 24 条末端请求。K1/K5 缺依据，K3/K4 泄漏，K2/K6 合格 | 用项目自己的测试替身截获最终待发字节，固定业务值只换内部字段，再试边界两侧。核对实际依据、版本、权限、字段和无多余调用。禁止在日志留真实请求。 |
| `python -B run.py ui` | 8 组短屏与常规布局，另有 4 组触摸滚动。先看 5 人报错当屏再改 3 人。U2 在两种短屏被页脚遮挡，即使后来能提交也保留缺陷 | 保留真实入口和影响布局的页脚、菜单、权限。按下节方法对自己的控件做同一测试。 |
| `python -B run.py state` | S1、S2 分别登记、连续重送、推进、旧单再次到达。错误件会回退。S3 两场同曲各 20 分钟 | 用业务标识核对每步终态，另取内容一样但单号不同的合法新单。仅统计行数不足以证明正确。 |
| `python -B run.py all` | 一次运行上述三组，不生成分发包 | 新业务用项目自己的输入、期望和终态另验。 |

请求样例边界为 34/35 和 45/46。保留原始 UTF-8 以检查重复键。请求流水号为 R 加八位大写十六进制字符，同组不重复。跨轮比较可变流水号不计业务差异。验收判据独立于样例实现，修改测试时先让已知坏件失败，再验证正确件。

## 手机操作的项目接法

先用获准的测试账号和脱敏数据，在实际构建上保留报错原屏、对象、原因、按钮和滚动容器位置，再编辑或聚焦。正常长表单允许滑动。竖屏 320×420 和横屏 812×320 中，U3 只有触摸上滑才能看到按钮，U4 吞掉手势。按坐标提交后检查真实状态和重复提交次数。程序定位只用于诊断。模拟触摸仍需与真实设备、软键盘和安全区分开记录。

已有 Chromium Playwright 测试可以引入 [touch.mjs](touch.mjs)，用调用方已有页面和测试断言。下面示例假定已创建带触摸能力的同尺寸上下文、已保留错误原屏、改正人数且页面稳定。选择器、滚动容器和滑动起手点按项目调整。方法处理单个主文档的普通按钮。嵌套框架、缩放或原生应用请用相应坐标和设备测试。

```js
import { reach, tap } from './touch.mjs'
const session = await page.context().newCDPSession(page)
const send = (method, params) => session.send(method, params)
const measure = () => page.evaluate(() => {
  const el = document.querySelector('#submit')
  const r = el.getBoundingClientRect()
  const x = r.left + r.width / 2, y = r.top + r.height / 2
  return { x, y, scroll: document.scrollingElement.scrollTop,
    hit: el.contains(document.elementFromPoint(x, y)),
    disabled: el.matches(':disabled') || !!el.closest('[aria-disabled="true"],[inert]'),
    inside: r.width > 0 && r.height > 0 && r.left >= 0 && r.top >= 0 &&
      r.right <= innerWidth && r.bottom <= innerHeight }
})
const result = await reach({send, measure, swipe: {x: 160, start: 280, end: 45}})
console.log(result.steps) // 仅位置和命中，不记录正文
if (!result.ready) throw Error('当前手势未到达按钮，保留现场再排查')
await tap(send, await measure())
await expect(page.getByRole('status')).toHaveText('预约成功')
// 另查测试后端的保存次数、对象和终态
```

在实体手机上也应先触发输入错误、保持键盘打开检查，再试关闭键盘和横屏。记录最初能否读到原因、实际滑动、能否点中、恢复后结果。缺真机写未验。截图本身无法证明可以操作，中心命中也不能证明文字完整可读。

## 给一次开发评分

想节省填表时间，可以在首次答卷封存后把下段发给独立评阅会话。仅给它获准的脱敏材料。

> 只读核对本次开发的原始记录与验收真值，按工具目录 score.js 的十项判据，调用其 blank() 结构生成一份可直接载入评分卡的 JSON。逐项写明脱敏证据编号和理由，区分首次与修订。未记录留空，缺证不能判通过，不猜模型版本，不更改原始证据。只返回记录，另列最值得复测的一处。

1. 选一个能从固定版本开始的任务。把真值与反例单独保存。留一个坏件、一个易被误拦的正确件、一项缺证和一项轻任务，执行者看不到答案。主动发现题与已知修复题分开。保留第一版、首轮检查、首次放行和返修结果。
2. 独立评阅人按证据填写 A。开发前、开发中、测试、审查、交付各 20 分，每项 0、5、10 分。明确失败才记零，没有记录就留空。首改前预判和审查反例在用户提示后才出现记 0，先后未知则留空。模型、推理档、技能实际调用、耗时和确认次数只填可查内容。未核实的模型用量留空。文件存在不能证明技能已调用。
3. 点“保存 A 栏文件”。验收证据填脱敏编号（如 WC-01）或相对文件名（如 logs/a.png）。导入拒绝重复字段，导入导出会拦截部分明显的邮箱、手机号、绝对路径和凭据。**请先人工去掉真实姓名、业务内容及敏感资料，保存在私有位置。** 支持同版 JSON 和文本。十项齐才算总分，失败仍须拦截，缺证仍须复核。页面只做格式、条件与算术检查，评阅人负责核实证据。
4. 固定业务题、起点、主指令、环境、预算、提示条件和评阅方法，在 B 只换模型或只换技能版本。实际调用差异是结果。记录首次漏放、误拦、缺证放行、主动发现机会和额外成本。分数只代表本次配对。建议每组至少三个独立会话，再换新题复核。公开练习不再当作盲题。
