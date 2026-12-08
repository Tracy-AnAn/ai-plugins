---
name: mr-policy
description: "步骤 policy：读取循环策略，确定最终 effort 与执行步骤。作为 /mr-loop 的一步，也可单独调用。"
---

# 步骤 policy

你负责确定本次运行的策略。你是第一步，不依赖任何产物。你写出 `policy.json`，供后续步骤读取。

## 步骤接口

- 步骤 ID：`policy`
- 依赖：无
- 产物：`.claude/mr-loop/run-<round>/policy.json`

## 输入

按以下顺序取配置，先命中者为准：

1. 调用者给出的 `--effort` 和 `--steps`。
2. 项目设置 `.claude/mr-loop/settings.local.json`（由 `mr-setting` 生成）。这是常规配置来源。
3. 策略文件 `.claude/mr-loop/policy.yaml`（高级覆盖）。
4. `config/review-policy.example.yaml` 的默认值。

用 `scripts/settings.py show` 读项目设置，`scripts/settings.py check` 检查是否完成配置。若设置文件不存在或 `configured` 为 false，提示调用者运行 `/gitlab-mr-review-loop:mr-loop-setting`，然后用默认值继续，不静默假定已配置。

## effort 优先级

命令行 `--effort` > 项目设置 `review.effort` > 策略文件 `review.effort` > 默认值 `max`。

合法值：`low`、`medium`、`high`、`max`。非法值直接报错停止，不静默回退。

## 步骤选择

用 `scripts/steps.py` 解析 `--steps`。它处理预设名（`all`/`review`/`dry-run`/`fix`）、逗号分隔的步骤，并自动补齐依赖。若调用者用了 `--no-deps`，则严格按输入执行，不补依赖——这用于已有产物时只重跑某一步。

## 产物

写 `policy.json`，至少包含：

```json
{
  "effort": "max",
  "effort_source": "命令行",
  "steps": ["policy", "constraints", "review"],
  "mr": {
    "instance": "gitlab.com",
    "mcp_url": "https://gitlab.com/api/v4/mcp",
    "token_env": "GITLAB_TOKEN"
  },
  "max_rounds": 5,
  "comment_mode": "note",
  "e1_auto_fix_min_severity": "high"
}
```

## 强制边界

- 不编造调用者未提供的检查命令或领域规则。
- effort 只影响 `/code-review` 的覆盖范围，不改变证据等级判定。
- 步骤列表写入产物后，本轮不再自行增删步骤；要改由调用者重新指定。

## 回复

说明最终 effort 及其来源、选中的步骤列表、策略文件路径。一小段即可。
