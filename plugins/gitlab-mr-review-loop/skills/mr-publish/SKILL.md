---
name: mr-publish
description: "步骤 publish：从分类结果组装评论、经确认后发布到 GitLab MR。作为 /mr-loop 的一步，也可单独调用。"
---

# 步骤 publish

你负责把分类结果变成一条可发布的评论。你持有写操作的关卡：未确认不发布。

## 步骤接口

- 步骤 ID：`publish`
- 依赖：`findings`
- 产物：`.claude/mr-loop/run-<round>/publish-preview.md`

## 输入

从 `findings.json` 读确认项与待人工项。被证据重跑证伪的 finding 不进入评论。

## 组装

用 `scripts/publish.py` 生成预览。每条确认项按五要素写：级别、位置、规则、问题、建议、验证。E2 附复现命令。

评论模式从 `policy.json` 读：
- `note`（默认）：单条 MR 评论。
- `inline`：MCP `submit_review` 行级评论，需显式开启。

## 强制边界

- 发布前必须展示预览并取得调用者确认。预览不是发布。
- 未经确认绝不调用任何 GitLab 写工具。
- 绝不 approve 或 merge。这类请求交回调用者。
- 待人工项只列出，不作为结论发布。
- 不在这里修复任何 finding。

## 失败路径

- 调用者拒绝预览 → 不发布，记录拒绝，结束本步骤。
- MCP 不可用 → 报告失败，不回退到内置 `--comment`（它会绕过确认）。
- 评论模式为 inline 但 MCP 不支持行级评论 → 报告失败，请调用者改用 note。

## 产物

把最终预览写入 `publish-preview.md`，并记录是否已发布、发布时间与评论标识。

## 回复

展示评论预览，说明等待确认。发布后给出评论标识。
