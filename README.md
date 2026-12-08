# ai-plugins

Claude Code 插件市场。当前收录一个插件。

## 插件

| 插件 | 说明 |
|---|---|
| `gitlab-mr-review-loop` | 对 GitLab MR 运行审查—修复循环：内置 `/code-review` 负责审查，插件驱动循环、承载证据、把守写操作关卡。审查约束由调用者提供，插件不携带任何领域规则。 |

## 安装

先添加市场：

```
/plugin marketplace add Tracy-AnAn/ai-plugins
```

再安装插件：

```
/plugin install gitlab-mr-review-loop@ai-plugins
```

也可以一步完成（需要 Claude Code v2.1.275 以上）：

```
/plugin install gitlab-mr-review-loop --marketplace Tracy-AnAn/ai-plugins
```

安装后选择作用域（user / project / local）。

## 插件配置

插件安装后，在每个要使用的项目里运行一次性初始化：

```
/gitlab-mr-review-loop:mr-loop-init
```

它会先引导你配置项目设置（GitLab 地址、token 环境变量、effort、步骤），配置写入项目 `.claude/mr-loop/settings.local.json`，不保存 token 明文；再确认 `CLAUDE.md` 中让 `/code-review` 看到约束的那一行 `@`。

## 控制审查

```
# 指定 effort
/gitlab-mr-review-loop:mr-loop !123 --effort medium

# 只跑审查和分类，不写 GitLab
/gitlab-mr-review-loop:mr-loop !123 --steps review

# 已有产物，只重跑发布
/gitlab-mr-review-loop:mr-loop !123 --steps publish --no-deps
```

`--effort` 取 `low`/`medium`/`high`/`max`。`--steps` 支持预设和逗号分隔的步骤列表。

## 目录结构

```text
ai-plugins/
├── .claude-plugin/marketplace.json   # 市场清单
└── plugins/
    └── gitlab-mr-review-loop/        # 插件本体
        ├── .claude-plugin/plugin.json
        ├── .mcp.json
        ├── README.md                 # 插件详细文档
        ├── skills/                   # 主编排 + 8 个步骤 skill + 设置 skill
        ├── commands/
        ├── scripts/
        └── config/
```

## 安全

插件的 `.mcp.json` 使用带默认值的环境变量占位符，未设置凭证时不会导致加载失败。token 由使用者在自己的环境中提供，插件不保存明文。
