# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

本目录是 Claude Code 插件 `automated-test-development`，ai-plugins 市场仓库（`~/nic-git-repo/ai-plugins`，git 根在上一级）的一个子目录。收录五个功能 skill（`testcase`/`config`/`steps`/`coding`/`in-your-own-words`）与 23 条从 pstack 原样收录的 `principle-*` 工程 skill。插件内容（README、SKILL.md、模板、校验脚本、测试）用中文；principle skill 原文是英文。

## 常用命令

都在插件根目录运行：

```bash
# 校验脚本的行为测试（纯 unittest，无 pytest，直接跑文件）
python3 tests/test_validate_cases.py        # 单跑一个
python3 -m unittest discover -s tests       # 全部测试文件

# 四段产物的校验器（skill 输出后必须零错误才算完成）
python3 skills/testcase/scripts/validate_cases.py testcases/TC-LOGIN-002.md
python3 skills/config/scripts/validate_configs.py testcases/configs/TC-LOGIN-002.yaml --cases testcases/TC-LOGIN-002.md --steps testcases/steps/TC-LOGIN-002.md   # 可加 --global-vars 与 --model-vars <平铺变量列表>
python3 skills/steps/scripts/validate_steps.py testcases/steps/TC-LOGIN-002.md --cases testcases/TC-LOGIN-002.md
python3 skills/coding/scripts/validate_inputs.py testcases/TC-LOGIN-002.md     # coding 的输入闸：五件套在位 + 串三个校验器
python3 skills/coding/scripts/validate_code.py suites/TC-LOGIN-002.robot --vars vars/TC-LOGIN-002.yaml --vars testcases/global-vars.yaml --vars testcases/model-vars.yaml   # 生成代码的结构对账，可加 --dryrun
```

校验器退出码：0 通过，1 校验错误，2 用法/读取失败。yaml 校验需 PyYAML，toml 需 Python 3.11+ 的 tomllib；缺依赖时脚本会明确报「未校验」，不是通过。

## 架构

### 四段流水线

`testcase` → `config` → `steps` → `coding` 是一条流水线：前三段产物（`testcases/` 下的 case、configs、steps）是第四段的输入，`coding` 生成 Robot Framework 代码（逐用例 `suites/<编号>.robot` + 摊平的 `vars/<编号>.yaml`），落点按发现表扫目标仓库、歧义即问（发现表在 `skills/coding/SKILL.md`）。设计决策的来龙去脉记录在 `docs/codegen-inputs.md`。产物间靠三样东西互相咬合，改任何一处都要顾及另外两处：

- **用例编号** `TC-<模块代码>-<三位序号>` 贯穿 case 文件、config 文件、steps 文档，文件名即编号。
- **值占位符**三类：`<var.<键>>` 用例局部（值在本用例 config 的 params）、`<global_var.<键>>` 全局共享、`<model_var.<键>>` 型号相关（config 校验不对账）。变量列表结构唯一定义在 `skills/testcase/templates/var-list.md`，**键顶层平铺、含义写注释**（列表运行副本是 robot `--variablefile` 输入，包 params 壳用例取不到值）：全局列表 `testcases/global-vars.yaml` 一套一份，运行副本 `envs/<测试床名>.yml` 按测试床填真值；型号列表 `testcases/model-vars.yaml` 也是一套一份只声明键，运行副本 `profiles/<型号>.yaml` 文件名对 `nic_model` 值。提供列表则选键优先复用，缺合适的键或未提供则补建并报告；`validate_configs --global-vars` 收平铺键集，params 壳报错。旧 `<vars.<键>>` 语法已废弃，校验报错。
- **环境机器读块**：环境文件末尾可选的 ```yaml machine 块（`entries` 入口清单 + `driver`）。入口名是 steps 文档验证通道与前置标注的引用键，校验器对账——编造的入口名过不了。

### 唯一定义处（本仓库最重要的规则）

产物结构（字段清单、章节、取值范围、键集）只在 `skills/*/templates/` 定义一处：`test-case.md`、`env-file.md`、`config-schema.md`、`steps-schema.md`。SKILL.md 明确不复述这些内容，README 也不另立标准。**改产物结构 = 模板 + 校验脚本 + tests/fixtures/ 坏样例 + 行为测试四处同步改**，缺一处测试就红或漏网。

校验脚本之间也是复用不复制：`validate_steps.py` 与 `validate_configs.py` 通过 `sys.path` 注入从 `validate_cases.py` 导入 `parse_cases`、`collect_var_placeholders`、机器读块解析等（见脚本头部的 `PLUGIN_ROOT` 处理）。改 testcase 的解析逻辑会波及另外两个校验器。

### skill 布局

每个功能 skill 三件套：`SKILL.md`（流程与规则）、`templates/`（结构唯一定义处）、`scripts/`（校验器）。所有 skill（含 principle）frontmatter 都设 `disable-model-invocation: true`，只支持显式调用，`tests/test_skills_frontmatter.py` 强制这一点，并断言 frontmatter name 与目录名一致、principle 恰为 23 条。

### 不可修改的部分

- `skills/principle-*/` 与 `skills/in-your-own-words/`：pstack 原样收录，改动应去上游 pstack 插件，不在这里改。
- `docs/codegen-inputs.md` 是调查与决策记录（为什么这样设计），不是规范；规范在模板与校验脚本里。改设计先在那里补记决策。

## 约定

- 待定取值写 `null`（toml 无 null 则省略键），不写「待定（…）」字符串——生成代码要机器区分值与占位。
- 无内容的字段或章节写「无」，不空着不省略。
- `auth` 等凭据只写 `env:变量名` / `vault:路径` 引用，明文不落文件。
- 校验器只读、只报告，不修改任何文件。
