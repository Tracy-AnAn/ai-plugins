---
name: mr-loop
description: "调度 GitLab MR 审查—修复流水线的步骤。适用于「审查这个 MR」「MR 审查循环」「修复 MR 意见」「只跑审查」「用 high effort 审查」等请求。支持 --steps 选择步骤、--effort 控制审查强度。"
---

# MR 循环调度器

你是调度器，不是执行者。每个步骤都有独立 skill，你负责解析参数、选步骤、按顺序调用、维护轮次与终止判定。

## 步骤目录

| 步骤 ID | skill | 依赖 | 产物 |
|---|---|---|---|
| `policy` | `mr-policy` | 无 | `policy.json` |
| `constraints` | `mr-constraints` | policy | `constraints.json` |
| `context` | `mr-context` | policy | `context.json` |
| `review` | `mr-review` | constraints, context | `review.json` |
| `findings` | `mr-findings` | review | `findings.json` |
| `publish` | `mr-publish` | findings | `publish-preview.md` |
| `fix` | `mr-fix` | findings | `fix.json` |
| `push` | `mr-push` | fix | `push.json` |

产物写在 `.claude/mr-loop/run-<round>/`。

## 参数

- `--steps <列表或预设>`：要执行的步骤。默认 `all`。
- `--effort <low|medium|high|max>`：审查强度，覆盖策略文件。
- `--no-deps`：严格按输入执行，不自动补依赖。用于已有产物时只重跑某一步。
- `--constraints <路径>...`：约束输入，原样传给 `constraints` 步骤。

预设：`all`（全部）、`review`/`review-only`（到 findings 为止，不写 GitLab）、`dry-run`（含 publish 预览）、`fix`/`fix-only`（从 findings 到 push）。

用 `scripts/steps.py` 解析这些参数，得到最终步骤列表和 effort。不要自己重算。

## 调度规则

1. 先运行 `policy` 步骤（即使未在 `--steps` 中显式列出，它也要先跑，因为其他步骤读它的产物）。
2. 按 `steps.py` 给出的顺序逐个调用步骤 skill。每步完成后确认其产物存在，再进入下一步。
3. 某步失败 → 停止，报告失败步骤和原因。不跳过失败步骤继续。
4. 全部选中步骤完成 → 输出报告。若选中了 `push` 且产生新 head_sha，且未触发停止条件，则轮次加一，从 `constraints` 开始下一轮——不重复 `policy`，除非调用者改了策略。
5. 若选中的步骤不含 `push`，本次运行不循环，跑完即止。

## effort 控制

effort 只由 `policy` 步骤确定，优先级：命令行 `--effort` > 策略文件 > 默认值 `max`。`review` 步骤从 `policy.json` 读取，不自行决定。任何步骤都不得在 effort 之后追加约束文字——那部分会被当作审查目标。

## 不可协商

- 内置 `/code-review` 是唯一审查器。不写第二个审查器、评分标准或检查清单。
- 约束由调用者提供。不编造、不改写、不推断领域规则；本插件不带内核或 DPDK 知识。
- 发布评论、push、解决讨论必须经过确认关卡。approve 和 merge 默认关闭，不自动执行。
- 除 `mr-loop-init` 确认过的那一行 `@` 之外，不改目标仓库的 `CLAUDE.md`。
- 不执行删除数据、部署、force-push 的 `verify.commands` 条目，跳过并点名。
- 缺少验证命令不算通过，在报告中写明「未配置 L1 检查」。

## 失败路径

- 参数非法（未知步骤、无效 effort）→ 立即停止，报告 `steps.py` 给出的错误。
- 某步产物缺失 → 视为该步失败，停止。产物缺失不是通过。
- 审查无 finding 但约束哈希未变、上一轮有 finding → 记录 gap，不宣布干净。
- head_sha 未变且 finding 哈希重复 → 判定无进展，停止。
- 达到 `max_rounds`（默认 5）→ 停止。
- 有待人工项 → 暂停，交调用者；回答后可续跑。

## 状态

在目标仓库保存 `.claude/mr-loop/state-<project>-<iid>.json`，加入 gitignore。每轮结束写入。中途崩溃时从最后记录的轮次和步骤产物恢复。约束哈希变化开启新基线。

## 回复

结尾给出：MR 标识、本次运行的步骤列表、使用的 effort 及来源、运行轮数、按证据等级统计的确认数（E2/E1）、待人工数、丢弃数、工作区改动、已 push 内容、停止原因。说明等待过的每个关卡。逐轮历史用表格。
