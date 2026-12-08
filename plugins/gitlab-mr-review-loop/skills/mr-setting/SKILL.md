---
name: mr-setting
description: "配置本插件在项目内的设置。适用于「配置 MR 审查插件」「设置 GitLab 地址」「设置 effort」「检查插件配置」。配置保存在项目 .claude/mr-loop/settings.local.json。也可被 init 调用。"
---

# 设置

你负责收集并保存插件的项目级设置。配置属于当前项目，写在项目 `.claude/` 内，不写进插件目录，不写进用户全局配置。

## 配置存储

文件：`.claude/mr-loop/settings.local.json`

必须加入项目 `.gitignore`。若 `.gitignore` 未忽略该路径，先加入。这个文件是项目私有的，绝不提交。

字段：

```json
{
  "version": 1,
  "gitlab": {
    "instance": "gitlab.com",
    "url": "https://gitlab.com/api/v4/mcp",
    "token_env": "GITLAB_TOKEN"
  },
  "review": {"effort": "max"},
  "steps": "all",
  "configured": false
}
```

- `gitlab.instance`：`gitlab.com` 或 `self-managed`。
- `gitlab.url`：MCP 端点。自托管实例为 `https://<host>/api/v4/mcp`。
- `gitlab.token_env`：**只存环境变量名**，不存 token 值。默认值 `GITLAB_TOKEN`。
- `review.effort`：`low`/`medium`/`high`/`max`。
- `steps`：默认步骤选择。
- `configured`：是否完成引导。

## 收集流程

1. 用 `scripts/settings.py show` 读当前设置。文件不存在就先 `init`。
2. 询问 GitLab 实例类型：gitlab.com 还是自托管。
3. 自托管实例 → 询问 MCP URL。gitlab.com → 用默认值，除非调用者要改。
4. 询问 token 的环境变量名，默认 `GITLAB_TOKEN`。**绝不询问 token 值本身，绝不写入明文。**
5. 询问默认 effort，默认 `max`。
6. 询问默认步骤选择，默认 `all`。
7. 逐项用 `scripts/settings.py set --key <键> --value <值>` 写入。
8. 校验通过后用 `scripts/settings.py complete` 标记完成。
9. 用 `scripts/settings.py check` 报告结果，包括 token 环境变量是否已设置。

只改调用者明确要求改的项，其余保留原值。

## token 的处理

插件不保存 token 明文。settings 里只有环境变量名。调用者需要在自己的环境里提供该变量：shell 导出、或 `~/.claude/settings.json` 的 `env` 块。check 只报告"已设置/未设置"，不读取也不回显值。

插件的 `.mcp.json` 已给两个变量加了默认值，所以未设置时插件仍能加载，但 GitLab 相关步骤会因无凭证而失败。这不是配置错误，是凭证缺失。

## 强制边界

- 绝不把 token、密码、密钥写进任何文件。
- 绝不把 `settings.local.json` 提交到版本控制；必须确认 `.gitignore` 覆盖它。
- 绝不修改插件目录内的配置来适配某个项目。
- 不擅自改变调用者未提及的设置项。

## 失败路径

- 设置值非法（effort、URL、实例类型）→ 报告具体错误，保留原值，不写入。
- 环境变量未设置 → 不算配置失败，明确提示调用者去设置，配置仍可标记完成。
- 文件无法写入 → 报告路径和原因，停止，不改用全局配置。

## 回复

给出最终设置摘要：实例类型、URL、token 环境变量名及其是否已设置、effort、步骤选择、配置文件路径。确认 `.gitignore` 已覆盖它。不要回显 token 值。
