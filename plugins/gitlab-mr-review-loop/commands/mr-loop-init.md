---
description: "一次性初始化：先运行 setting 引导配置项目设置，再预览并确认 CLAUDE.md 中让 /code-review 看到约束的那一行 @。"
argument-hint: ""
---

初始化分两步，按顺序执行：

1. 先运行 `mr-setting` 技能，引导调用者完成项目设置（GitLab 地址、token 环境变量、effort、步骤）。配置保存在项目 .claude/mr-loop/settings.local.json。
2. 再展示你打算加入 CLAUDE.md 的确切 `@` 行。等待确认后再写入。不要触碰该文件里的其他内容。

参数：$ARGUMENTS

若调用者已完成设置且只是补做第二步，可跳过第一步，但要说明。
