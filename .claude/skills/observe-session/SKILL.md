---
name: observe-session
description: 可观测性与模型降质检测。Use when 一次开发会话结束、需要记录 Session 摘要、或怀疑模型出现降质（反复返工、标准滑坡、摸鱼）时。也适用于需要追踪 Issue 状态、生成 PR 摘要、复盘 token 花费的场景。
---

# Observe-Session：可观测性

## 概述

为长期运行建立可观测性：Issue 状态看板、PR Summary、Session 摘要，并基于指标检测模型降质，及时干预。

**核心原则：** 看得见才管得住。降质要靠指标早发现，而不是等结果烂了才察觉。回复用户时按 `templates/completion-note-template.md`：每一次都讲明白，不限于写摘要，也不限于有界面。

## 何时使用

- 一次开发会话结束 → 写 Session 摘要
- PR 提交 → 生成 PR Summary
- 怀疑模型降质（反复返工、标准滑坡）

## Issue 状态看板

标准流转：`todo → in-progress（标注 Agent）→ in-review → blocked（标注原因）→ done`。
本地/单人退化为 `PLAN.md` 表格或编辑器 TODO 列表。

## 进度检查与跨会话衔接

- 完成约定的检查节点、关键依赖到期、实验预算用尽或发生重大变化时，按 plan-breakdown 的「按需展开项目管理」（从当前工具的 skill 目录读取同名 `SKILL.md`）检查结果、证据、阻塞与下一动作；恢复任务时先读所属条目，不把旧摘要当作当前状态。检查可按事件触发，不统一加日报或固定会议。
- 有延期就核对已知原因 / 预计到位时间、影响及可继续的工作，提出调整选项；无真实回复的日期仍待确认，不自行改写承诺。需要决策时交用户确认（沿用现有确认方式，不新增门禁），未受影响的任务可继续。
- 先更新所属 Milestone / Issue / 依赖条目，再在摘要的 `external_blockers`、`next_owner`、`next_action` 中引用位置及下次动作 / 检查节点；已关闭事项在原条目记关闭依据，不继续当成新待办。历史摘要保留快照，不复制完整当前台账。
- 阶段结束时按已有验证规则报告可用结果与仍待外部验收的部分；若做过估算，比较实际与预期并记录等待 / 变化原因，交 improve-retro 判断是否值得沉淀。单次探索结果和模拟验证保留适用范围。

## Session 摘要

每次会话结束记录（用 `templates/session-summary-template.md`），存入 `docs/session-summaries/`。摘要按结构化字段写，把四类信息分开——**facts（可复核事实）/ decisions（负责人拍板）/ inferences（推断）/ external_blockers（外部待办）**——外加 `issue_id`、`spec_id`、`scope_changed`、`tests`（含 `baseline_sample_size`）、`secrets_or_customer_content_read`、`files_changed`、`commit_or_pr`、`next_owner`、`next_action`。

**硬规则：**

- `inference` 和 `external_blocker` 绝不写进 `verified`/`complete`/`done`。
- 摘要至少要有 **1 条 fact + 1 条 next_action**；缺则标 `incomplete_observation` 并说明缺什么，不静默丢记录。
- 写明开发工具（含终端环境）和各阶段用的模型档位与型号。工具或模型换过之后出了问题，分「工具造成」「模型造成」「分不清」三栏写，分不清的只记录，不下结论。

**模板自检（启动时）：** 先确认 `templates/session-summary-template.md` 存在。若缺失，输出 `template_missing_fallback` 诊断，并用最小安全结构（上面的必填字段）手写摘要，不能因为模板不在就跳过记录。

## PR Summary

每个 PR 末尾附摘要（用 `templates/pr-summary-template.md`）。交给用户的回复，和这份摘要里的阶段结果，都按 `templates/completion-note-template.md`。阶段结果写满四段，再写技术收据。原来的「用户视角」写进第 1 段。没有界面也不能省略。讲人话不从这里才开始，每一次回复都适用。

**Milestone/阶段完成时**，四段完成说明照写，沿用阶段记录的「用户使用路径增量」。有界面时说清现在能走通哪条路径，映射回 Spec 的关键路径步骤（见 plan-spec「用户使用路径与信息架构」）。无界面也保留，写明调用方或接收人从哪个实际入口办成了什么、如何回查。缺少实测时标明未验部分。技术试验只写所答问题、证据和下一步决定，不当作产品交付。

**Milestone/阶段完成时还要更新索引**（项目有 `CONTEXT_INDEX.md` 或同类索引时，没有就不为此新建）：把索引里标「当前」的条目改指本阶段的真源（最终回执、当前 Spec、当前 Milestone），删掉已过时的「当前」说法。被取代的过程文件（旧计划、带 pending 的回执、阶段记录）不改写正文、不删除失败记录，只在首行加「历史快照（截至 YYYY-MM-DD，当前见 <文件>）」。

**有没有索引都要查「以谁为准」**：`PLAN.md`、README 里「界面以 X 为准」这类说法，后续 Spec 改了界面或行为，就改指新 Spec；旧原型或旧文档首行加同样的历史快照标签。

## 模型降质检测

| 指标 | 正常值 | 告警阈值 | 处理方式 |
|---|---|---|---|
| Review 轮次 | 1-2 轮 | ≥ 4 轮 | 检查 Issue 是否太大，或换模型 |
| 同一问题反复 | 0 次 | ≥ 2 次 | 检查验收标准是否清晰 |
| 标准滑坡 | 无 | P0 被标为 P2 | 强制重读标准文档 |
| 绕过确认 | 0 次 | ≥ 1 次：写不出已确认 Issue 和原话就改代码、事后补 Issue、自己判断很急 | 停下告诉用户，回到确认门禁；建议规划和审查换高级模型 |
| Issue 完成率 | > 80% | < 50% | 拆分 Issue，或换模型 |

**识别信号：** 连续 3 个 Issue review > 4 轮 → 换模型；review 开始说"差不多了合吧" → 查滑坡；同一 Bug 修 2 次没好 → 模型在摸鱼。

## 产出

- Session 摘要（`docs/session-summaries/`）、PR Summary、降质告警与处理建议

## 常见错误

- **只记成功不记错误** → 复盘失去价值。错误与解法必须记。
- **发现降质不干预** → 任由标准烂下去。命中告警阈值就按处理方式动作。
- **事实/推断/外部待办混写** → 一次观察被当成产品事实、外部 pending 被当成完成。四类分开写。
- **模板不在就跳过记录** → 会话记录静默丢失。缺模板走 `template_missing_fallback` 最小结构补记。
- **阶段结束不更新索引** → 后续 Agent 按 `CONTEXT_INDEX.md` 读到几个阶段前的「当前」，误判状态或多读大量文件。阶段收尾更新「当前」条目，旧文件首行标历史快照。
- **为消除旧 pending 改写历史回执** → 失败和等待的记录丢了。旧回执原样保留，只加历史快照标签，最终结果写在新回执里。
- **收工只报合并和检查通过** → 决策人看不懂前因后果，还得追问。完成说明四段在前。没有界面也要写。

## 参考

- 模板：`templates/session-summary-template.md`、`templates/pr-summary-template.md`、`templates/completion-note-template.md`
- 下一步：`skills/improve-retro/SKILL.md`（把记录提炼成规则/新 skill）
