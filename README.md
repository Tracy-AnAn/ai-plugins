# ai-plugins

Claude Code 插件市场。当前收录两个插件。

## 插件

| 插件 | 说明 |
|---|---|
| `gitlab-mr-review-loop` | 对 GitLab MR 运行审查—修复循环：内置 `/code-review` 负责审查，插件驱动循环、承载证据、把守写操作关卡。审查约束由调用者提供，插件不携带任何领域规则。 |
| `automated-test-development` | 自动化测试开发插件。收录 `testcase` skill（自带测试用例模板，把一段话里的测试点、需求文档或已有类用例描述转换成按模板组织的测试用例，输出经脚本校验）、`config` skill（从用例描述文件提取配置信息生成配置文件，类型 json/yaml/toml 可指定或自动选择）、`steps` skill（基于用例生成详细测试步骤文档，含具体操作命令与验证点，可直接照做手工测试）与 `in-your-own-words` skill（复述目标，来自 pstack）。另原样收录 pstack 的 23 条工程原则 skill（`principle-*`）。 |

## 安装

先添加市场：

```
/plugin marketplace add Tracy-AnAn/ai-plugins
```

再安装插件：

```
/plugin install gitlab-mr-review-loop@ai-plugins
/plugin install automated-test-development@ai-plugins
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

## automated-test-development

自动化测试开发插件，收录四个功能 skill。`testcase` 把测试点或测试内容转成测试用例，输入可以是一段话、一份需求文档，或已有的类用例描述。模板由插件自带，字段与取值只在模板一处定义，输出经脚本校验，零错误才算完成。用例默认写入 `testcases/<用例编号>.md`，一条用例一个文件。共享环境文件可带机器读块（被测系统入口清单与驱动参数，auth 只写引用不落明文），为代码生成沉淀入口事实。`config` 从用例描述文件提取配置信息，每条用例生成一个配置文件，类型 json/yaml/toml 由调用者指定或自动选择。`steps` 基于用例生成详细测试步骤文档，含具体操作命令与验证点，测试人员照文档可直接完成手工测试。验证断言逐条带通道与等待，前置准备标注自动化路径，为后续代码生成铺平输入。`in-your-own-words` 让 Claude 用自己的话复述你的目标，pstack 同名 skill 原样收录，只支持显式调用 `/automated-test-development:in-your-own-words`。另有 pstack 的 23 条工程原则 skill（`principle-*`）原样收录在 `skills/` 下，同样只支持显式调用，如 `/automated-test-development:principle-laziness-protocol`。

```
/automated-test-development:testcase
登录要测：正常登录；密码连续输错 5 次锁定 30 分钟。
```

```
/automated-test-development:config
testcases/TC-LOGIN-002.md
```

```
/automated-test-development:steps
testcases/TC-LOGIN-002.md
```

详见 `plugins/automated-test-development/README.md`。

## 目录结构

```text
ai-plugins/
├── .claude-plugin/marketplace.json   # 市场清单
└── plugins/
    ├── gitlab-mr-review-loop/         # 插件本体
    │   ├── .claude-plugin/plugin.json
    │   ├── .mcp.json
    │   ├── README.md                 # 插件详细文档
    │   ├── skills/                   # 主编排 + 8 个步骤 skill + 设置 skill
    │   ├── commands/
    │   ├── scripts/
    │   └── config/
    └── automated-test-development/  # 自动化测试开发插件
        ├── .claude-plugin/plugin.json
        ├── README.md                  # 插件详细文档
        ├── skills/
        │   ├── testcase/
        │   │   ├── SKILL.md               # 转化规则
        │   │   ├── templates/test-case.md # 用例模板（唯一定义处）
        │   │   ├── templates/env-file.md   # 环境文件模板（含机器读块）
        │   │   └── scripts/validate_cases.py
        │   ├── config/
        │   │   ├── SKILL.md               # 配置提取规则
        │   │   ├── templates/config-schema.md # 配置结构模板
        │   │   └── scripts/validate_configs.py
        │   ├── steps/
        │   │   ├── SKILL.md               # 详细步骤生成规则
        │   │   ├── templates/steps-schema.md # 步骤文档模板
        │   │   └── scripts/validate_steps.py
        │   ├── in-your-own-words/
        │   │   └── SKILL.md           # 复述目标（来自 pstack）
        │   └── principle-*/          # 工程原则 skill ×23（来自 pstack）
        │       └── SKILL.md
        └── tests/                     # 校验脚本的行为测试
```

## 安全

插件的 `.mcp.json` 使用带默认值的环境变量占位符，未设置凭证时不会导致加载失败。token 由使用者在自己的环境中提供，插件不保存明文。
