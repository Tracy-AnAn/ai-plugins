---
name: mr-review
description: "步骤 review：用选定的 effort 调用内置 /code-review，输出结构化 JSON。作为 /mr-loop 的一步，也可单独调用。"
---

# 步骤 review

你负责调用内置审查器。审查器是唯一的审查来源，你不审查、不评分、不补规则。

## 步骤接口

- 步骤 ID：`review`
- 依赖：`constraints`、`context`
- 产物：`.claude/mr-loop/run-<round>/review.json`

## 输入

从 `policy.json` 读 effort，从 `context.json` 读审查目标，从 `constraints.json` 确认约束已在 `@` 链上可见。

## 调用

以非交互模式运行 JSON 输出，`--fix` 关闭，effort 按策略：

```
claude -p --output-format json "/code-review <effort> <MR 目标>"
```

effort 取 `low`/`medium`/`high`/`max`，直接来自 `policy.json`。绝不在 effort 级别之后追加约束文字——那部分会被当作审查目标。

## 强制边界

- 内置 `/code-review` 是唯一审查器。绝不编写第二个审查器、评分标准或检查清单。
- `--fix` 保持关闭。修复由后续 `fix` 步骤负责，需单独确认。
- 绝不使用内置 `--comment`。它会在审查结束直接发布，绕过确认关卡。
- 绝不用本地检查的输出冒充审查器的 finding。L1 检查只用于证据验证。

## 失败路径

- JSON 解析失败 → 用文本输出重试一次。第二次失败记录为 gap 并停止本步骤，不写出 review.json。gap 不算干净的一轮。
- 审查器没有返回 finding → 检查约束哈希是否变化。若未变而上一轮有 finding，标记 gap，不宣布干净。
- effort 无效 → 报错停止，不静默回退到 max。

## 产物

把审查器的原始 JSON 写入 `review.json`，并记录本次使用的 effort。不要在这一步做 E2/E1/E0 分类，那是 `findings` 步骤的职责。

## 回复

说明使用的 effort、审查目标、finding 数量（原始，未分类）。若发生 gap，明确说明。
