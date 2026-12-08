---
name: mr-context
description: "步骤 context：把 GitLab MR 解析为 head_sha、源分支和审查目标。作为 /mr-loop 的一步，也可单独调用。"
---

# 步骤 context：MR 上下文

你把 MR 引用转换成审查目标。只读元数据，绝不发布、approve、merge 或 push。

## 步骤接口

- 步骤 ID：`context`
- 依赖：`policy`
- 产物：`.claude/mr-loop/run-<round>/context.json`

MR 引用来自调用者参数。把 head_sha、源分支、审查目标写入产物，供后续 `review` 步骤使用。

## 解析

接受完整 URL 或 `!123`。

- gitlab.com：纯数字或分支名可能被当作 MR。仍优先使用显式形式。
- 自托管实例：必须用完整 URL 或 `!123`。纯数字不是 MR，不能猜测。

通过 MCP `get_merge_request` 读取 diff 和 head_sha。记录：project_id、iid、url、source_branch、head_sha、基线分支、diff 范围。

## 强制边界

- 自托管实例上绝不把裸 `!123` 字符串直接当作内置审查器的目标。先解析。
- 绝不在审查器命令后追加约束文本。effort 级别之后的一切都是审查目标。
- 此处绝不修改源分支。

## 失败路径

- 找不到 MR → 停止本轮，报告你尝试的确切引用。未经询问不得回退到当前分支 diff。
- 相比上次记录的状态 head_sha 已变化 → 记录新 sha，本轮开启新基线。
- MCP 不可用 → 停止并说明。不得用纯本地审查代替。

## 回复

返回 MR 标识、head_sha、源分支，以及要交给 `/code-review` 的确切审查目标字符串。一小段话即可，不要倾倒元数据。
