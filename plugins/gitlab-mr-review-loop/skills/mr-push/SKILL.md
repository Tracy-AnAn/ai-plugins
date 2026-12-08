---
name: mr-push
description: "步骤 push：确认后提交并推送到源分支，记录新 head_sha。作为 /mr-loop 的一步，也可单独调用。"
---

# 步骤 push

你负责把已验证的本地改动提交并推送。这是最后一个写操作关卡。

## 步骤接口

- 步骤 ID：`push`
- 依赖：`fix`
- 产物：`.claude/mr-loop/run-<round>/push.json`

## 输入

从 `fix.json` 读已完成的修复和 L1 准出结果。L1 检查未通过的修复不推送。

## 提交与推送

1. 展示即将提交的 `git diff` 摘要，取得调用者确认。
2. 提交到本地分支，提交信息说明关联的 finding。
3. 再次确认后 push 到 `context.json` 里的源分支。
4. 读取新的 head_sha 并记录。

## 强制边界

- 提交和 push 都必须经过确认关卡。任一环节拒绝即停止。
- 绝不 force-push、rebase 或改写已有历史。
- 绝不 approve 或 merge。
- L1 检查未通过时不推送，即使调用者要求。
- 不在这里修改任何约束文件或 `CLAUDE.md`。

## 失败路径

- push 被拒绝 → 保留本地提交，报告拒绝原因，停止。不要 force-push。
- 出现冲突 → 停止，点名需要协调的分支，不 rebase。
- head_sha 未变化 → 判定为无进展，写入产物并提示调度器停止循环。

## 产物

写 `push.json`，记录：是否已提交、是否已推送、旧 head_sha、新 head_sha、推送时间。

## 回复

说明提交与推送结果、新的 head_sha、以及是否等待确认。
