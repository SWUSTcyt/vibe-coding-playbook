# vibe-coding-playbook

用约束对抗熵增的 AI 编程 playbook。执行在 `skills/`，人读总览是 skills 的导出物。

> 一句话：用约束对抗熵增。让模型在持续运行中不降低自己的标准，稳定地把高质量代码合进去。

## 三条铁律

1. **标准前置，不可回调** — 验收标准定义在写代码之前，中途绝不降低
2. **信息触手可及，而非全部塞入** — Agent 需要什么能自己找到，不需要一次性灌入
3. **任务足够小，流程足够固化** — 大任务必拆分，重复流程必自动化

## 五层闭环

```
Plan（规划）→ Execute（执行）→ Verify（验证）→ Observe（观测）→ Improve（改进）
     ↑                                                              │
     └──────────────────────────────────────────────────────────────┘
```

| 层 | 核心动作 | 关键产出 |
|---|---|---|
| Plan | Spec Review（含用户使用路径）→ Epic → Milestone → Issue | Spec、Plan Document（<500 tokens）、P0-P3 验收标准 |
| Execute | 角色化 Agent 协作 + 并行 Issue 开发 | 代码、测试、Skill 模块 |
| Verify | 三层测试 + 分层验收 + 发布/合并安全 | 测试报告、PR Summary、发布回执 |
| Observe | Issue 看板 + Session 摘要 + 降质检测 | 状态看板、Session 日志 |
| Improve | 问题自动记录 → 定期总结 → 规则提炼 | 改进清单、新 Skill、更新后的方法论 |

## 仓库结构

```
AGENTS.md                            # 跨工具通用入口（Cursor/Claude Code/Codex）
docs/
  AI 编程方法论 — 人读版.md           # 人读导出（发版后可选更新；Agent 勿读）
  archive/                           # 冻结的飞书迁入稿 v1.2
  e2e-verify-guide.md                # E2E 验证指南（含可消费性验收）
  improvements/CHANGELOG.md          # 改进记录（五层闭环的 Improve 产出）
  plans/ / release-notes/            # 计划文档 / 发布说明归档
skills/                              # 八个流程 Skill 和按需使用的 frontend-flow 真源
templates/                           # Spec / Plan / Issue / 证据合同 / 发布清单等模板
scripts/sync-skills.py               # 把 skills/ 同步到各工具目录（支持 --install / --check）
tools/workflow-check/                # 可单独复制的离线回归练习、五阶段评分卡和触摸助手
.cursor/  rules/ + skills/           # Cursor 加载位（rules 常驻 + skills 副本）
.claude/  agents/ + skills/          # Claude Code 加载位（subagents + skills 副本）
reference/
  SKILL-writing-guide.md             # SKILL.md 写作规范
  service-refactor-guide.md          # 服务化重构参考（契约/分层/关注点剥离）
  architecture-visibility-guide.md   # 项目架构可见性（多能力或跨目录时按需；不是每个项目都写）
  model-and-connector-guide.md       # 模型/外部服务/连接器（失败关闭、隔离，按需读取）
  agent-design-guide.md              # 业务 Agent 方案（控制方式/记忆/知识库召回/运行边界五问，Spec 冻结前按需读取）
  ui-frontend-guide.md               # UI/前端（原型评审、技术方案推荐、真实入口验收、测试装置与凭据，有界面时按需读取）
  external-skills-guide.md           # 外部技能查找与试用（现有 Skill 解决不了时按需读取）
  vendored-skills/                   # 第三方参考 skill（gitignore，仅本地借鉴）
examples/                            # 端到端示例
CONTEXT_INDEX.md                     # Agent 信息入口
```

## 快速启动

### 从 GitHub 克隆

```bash
git clone https://github.com/<your-username>/vibe-coding-playbook.git
```

### 安装 Skill 到你的项目

```bash
cd vibe-coding-playbook
python scripts/sync-skills.py --install /path/to/your-project
```

安装命令会复制以下五类文件。若目标项目已有同名技能，先核对本地改动，安装会替换同名技能目录。

| 装什么 | 装到哪 | 说明 |
|---|---|---|
| 八个流程 Skill 和前端专项 `frontend-flow` | `<项目>/.cursor/skills/`、`<项目>/.claude/skills/` | 两个工具各一份，前端专项随库分发、按需调用 |
| Skill 引用的模板 | `<项目>/templates/` | Skill 正文按 `templates/xxx.md` 引用，不装会断链 |
| Skill 引用的参考文档 | `<项目>/reference/` | 如 `model-and-connector-guide.md`；`vendored-skills/` 不分发 |
| Skill 引用的共享指南 | `<项目>/docs/` | 只分发白名单里的指南（目前是 `e2e-verify-guide.md`）；`docs/issues-log.md` 等项目自有文件不碰 |
| `AGENTS.md` | `<项目>/AGENTS.md` | 已存在则跳过；要覆盖加 `--force-agents` |

装完校验一次：

```bash
python scripts/sync-skills.py --install /path/to/your-project --check
```

该命令按内容哈希比对 Skill 及其引用的模板、`reference/*.md` 和共享指南。缺失或与本仓库版本不一致时返回非 0。先区分旧版和本地定制，避免重新安装覆盖同名目录。`AGENTS.md` 归项目所有，不比对内容。

预计大量写盘时，开发和测试共用[存储指南](reference/storage-guide.md)。没有专项工具也能用系统读数，不自动清理。普通任务跳过。旧项目先用上面的命令校验副本，确认并保留本地差异后再更新。

> 装好后按项目实际情况修改 `AGENTS.md` 的「Skill 调用指引」表格，
> 如有项目级 Skill（如 `understand`、`feature`），补充到表中。
>
> 项目已有 `AGENTS.md` 时，重新安装不会覆盖它。playbook 的 `AGENTS.md`「关键约定」有新增条目时（例如「跟用户说话」），手工把那一条加进项目自己的 `AGENTS.md`。

### 一次升级多个已有项目

在可信的完整 Git 克隆中，用 Python 3.10 以上版本先预览，确认同级目录里哪些项目可以更新。第二行会从 `origin/master` 更新工作流源，再按已有入口更新副本。Windows 也可手动双击 [upgrade-workflows.cmd](scripts/upgrade-workflows.cmd) 执行第二行。

```bash
python -B -X utf8 scripts/upgrade_workflows.py --siblings
python -B -X utf8 scripts/upgrade_workflows.py --siblings --latest --apply
```

只想更新指定项目时，把 `--siblings` 换成 `--project "../my-project"`。已识别的实体副本按文件增量更新，有未知定制的项目保留并报告。共享联接直接跟随源版本。不会安装到新项目或自动提交。搜索深度、例外、备份和回退见[升级说明](scripts/upgrade-workflows.md)。

### 产品方向还没确定时

在 `plan-spec` 理解目标时，按[产品决策指南](reference/product-decision-guide.md)选用本机已有的专项能力。立项取舍用 `test-product-idea`，企业试点用 `enterprise-discovery`，数据结论用 `check-metric`。已确定的开发和普通修复跳过。

安装命令会带上这份指南，不安装三个专项技能。缺少技能时可直接按指南继续。旧项目先用上面的 `--check` 核对并保留本地差异。项目技能目录中的额外技能仍会被校验列为“多余”，这不代表需要删除它们。

### 前端任务怎么用

[Frontend Flow v6](skills/frontend-flow/SKILL.md) 与八步流程共用业务样例和验收结果。做页面设计、改版或交互修复时按需调用。纯后端和普通文案任务跳过。上面的命令不会更新 Codex 的个人技能目录。

- **改现有页面**　“用 frontend-flow 走一遍从选择材料到保存的流程。保留现有组件和操作习惯，先改最影响核对的一屏。”
- **处理手机报错**　“用 frontend-flow 复现保存失败。先看当时能看到什么，再试手指能否滑到重试按钮，点按后核对保存结果。”

已有 Playwright 测试的项目可以[在操作前留存画面](skills/frontend-flow/references/visual-pass.md)。截图只用模拟或获准的脱敏数据。维护者可用 Node.js 24 在仓库根目录运行 `node --test tests/frontend-flow.test.cjs` 检查测量和报告脚本。模拟测试不能代替真实产品验收。

### 按需验证工作流

可以单独复制 [工作流验收工具](tools/workflow-check/README.md) 所在目录。它不随技能安装，也不会给日常任务添加步骤。手机触摸与报错验收方法已写进 [前端指南](reference/ui-frontend-guide.md)，随现有安装流程分发。

- 记录一次任务或比较两次开发时，在本地浏览器打开 `tools/workflow-check/index.html`。按证据填五个阶段，分别保存 A、B 文件。工具不会自动读取项目或调用模型。
- 自测工具时，运行 `python -B -X utf8 tools/workflow-check/run.py verify`。它会生成独立的 `kit.zip`，并在空目录复跑。合成样例的结果不能用于放行你的产品。

### 在项目中使用

1. 阅读 `AGENTS.md` / `CONTEXT_INDEX.md` 定位所需信息
2. 需求模糊时用 `plan-spec` 先弄清谁拿结果做什么、怎样算办成，再写需求规格（`templates/spec-template.md`）。有 UI 的产品还要确定用户使用路径与主/次布局
3. 用 `plan-breakdown` 选出即使后续取消也能独立使用的阶段成果，先验证会推翻方案的风险。完整拆分按已冻结的规格映射到 Epic → Milestone → Issue，带 P0-P3 验收标准
4. 用 `PLAN.md` 保留当前阶段和活跃项入口（≤500 tokens）。已有计划只更新变化，不重复建档
5. 按阶段调用 `skills/`（execute-implement / verify-test / verify-review / verify-release / observe-session / improve-retro）

复杂流程默认围绕一张图讨论。先看范围、取舍、关键风险和需要决定的事，细节按需展开。简单改字等小任务保留最小规划和检查，无需另画图或写完整规格。见[回归示例](docs/plans/2026-12-13-workflow-decisions.md)。

### 保持 Skill 同步

```bash
# playbook 自身：skills/ 真源 -> 本仓库 .cursor/skills/ 和 .claude/skills/
python scripts/sync-skills.py
python scripts/sync-skills.py --check

# playbook 升级后，重新装到项目（幂等，会修复漂移与缺失）
python scripts/sync-skills.py --install /path/to/your-project

# 项目内同步：把项目自己的 .claude/skills/ 同步到 .cursor/skills/
# 注意这不是安装，不会从本仓库取 Skill，也不分发模板
python scripts/sync-skills.py --project /path/to/your-project
```

| 模式 | 源 | 用途 |
|---|---|---|
| 默认 | 本仓库 `skills/` | 维护 playbook 自身的工具副本 |
| `--install` | 本仓库 `skills/` + 被引用的 `templates/`、`reference/*.md` 与共享指南 | **安装到你的项目**（推荐） |
| `--project` | 项目自己的 `.claude/skills/` | 项目内两个工具目录互相对齐 |

## 版本历史

| 版本 | 主要内容 |
|---|---|
| [v0.6.0](https://github.com/SWUSTcyt/vibe-coding-playbook/releases/tag/v0.6.0) | 业务 Agent 方案（控制方式/记忆/知识库召回，Spec 冻结前写入同一份 Spec）；UI/前端工作指南（可点击原型、技术方案推荐待确认、真实入口验收、检查运行位置） |
| [v0.5.0](https://github.com/SWUSTcyt/vibe-coding-playbook/releases/tag/v0.5.0) | 证据合同与 `verify-release`；skills 瘦身与任务三档；有 UI 的使用路径；人读方法论与执行分离（v1.2 归档） |
| [v0.4.0](https://github.com/SWUSTcyt/vibe-coding-playbook/releases/tag/v0.4.0) | 安装闭环修复（`--install` + 内容哈希校验）+ Spec 治理瘦身（四态生命周期、前置 Spec 地图、可选 AC 追踪、外部写操作授权） |
| [v0.3.0](https://github.com/SWUSTcyt/vibe-coding-playbook/releases/tag/v0.3.0) | 融入服务化封装与工程骨架管理原则（接口契约前置、关注点剥离重构、密钥/分层/封装边界纪律、可消费性验收，框架无关） |
| [v0.2.0](https://github.com/SWUSTcyt/vibe-coding-playbook/releases/tag/v0.2.0) | 基于 Superpowers v6.1.1 直接对比的增量优化（Review Packet + 证据引用、子代理 dispatch 契约、P0 E2E 硬规则与 blocked 判定） |

完整改进记录见 `docs/improvements/CHANGELOG.md`。

## 来源

人读总览：`docs/AI 编程方法论 — 人读版.md`（由 skills 导出；Agent 启动不读）。

飞书原文（历史）：[AI 编程方法论 v1.2](https://my.feishu.cn/docx/QiJRdY898o0hs4xZXlwcs34ynFf)。迁入稿已冻结在 `docs/archive/`。
