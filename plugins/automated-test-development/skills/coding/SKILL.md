---
name: coding
description: "以 testcase/config/steps 三段产物为输入生成自动化测试代码（Robot Framework）。输入经脚本闭合校验（五件套齐备、占位符对账），生成代码经机器验收（结构对账，可选 dryrun），开发过程按 Feature 流程执行。适用于「把用例生成自动化脚本」「生成 robot 代码」「把三段产物转成可执行测试」等请求。"
disable-model-invocation: true
---

# 自动化测试代码生成

以三段产物（case、config、steps）为输入，生成可执行的自动化测试代码。骨架来自产物，机器事实来自变量列表与环境入口，实现优先复用调用者资产。

## 输入

- case 文件、目录，或 @ 指定的用例；没给 → 扫描 `testcases/` 顶层的全部用例文件。
- 五件套（逐用例）：case、steps、config，加套件级全局变量列表与型号变量列表（结构见 `testcase` skill 的 `templates/var-list.md`）。
- 可选：目标仓库路径（没给 → 扫描当前仓库定位）。

## 目标仓库与落点（发现表）

扫描目标仓库定位 RobotFrame 布局；判断不了 → 问调用者，不猜。全部用 yaml 后缀。

| 生成物 | 位置 | 找不到时 |
|---|---|---|
| 每用例套件 | `suites/<用例编号>.robot`，一用例一文件 | 建目录 |
| 每用例变量文件 | `vars/<用例编号>.yaml`（config 的 params 摊平，顶层平铺） | 建目录 |
| 公共关键字 | `resources/`（先复用既有，再新建） | 建目录 |
| python 辅助库 | `lib/` | 建目录 |
| 运行/环境脚本 | `scripts/`（只复用不重建） | 生成前先问 |
| 变量运行副本 | `envs/<测试床名>.yaml`、`profiles/<型号>.yaml` | 报告缺哪个 |

## 流程

1. 定位目标仓库与落点（上表）。
2. 收集用例与五件套，缺件 → 列出缺什么，停。
3. 输入闸：`python3 scripts/validate_inputs.py <case 文件>…`（串三个校验器，查五件套在位与占位符闭合）。非零 → 修上游后重跑，不进生成。
4. 生成每用例变量文件：读 config 的 `params`，摊平成顶层键值写 `vars/<用例编号>.yaml`，文件头注释写来源 config 路径。config 本身不动。
5. 代码开发按 Feature 流程执行：本环境有 pstack 的 poteto-mode → 读其 SKILL.md，按 Feature playbook 执行；没有 → 自行按「设计-委派-复核」执行。brief 要点：
   - 框架映射：标题→测试名；优先级与用例编号→tags；前置→Setup 或准备关键字；清理→Teardown；预期→断言关键字；用例步骤 N→测试内的操作序列。
   - 占位符三类一律转 `${键}`：`<var.键>` 值在 `vars/<编号>.yaml`；`<global_var.键>` 在 `envs/<床名>.yaml`；`<model_var.键>` 在 `profiles/<型号>.yaml`（型号名取 `nic_model` 的值）。
   - 实现来源三条优先级：调用者 resources/lib 逐字用 → 标准库 → 无来源进待确认，不发明产品语法。
   - steps 的「待确认」条目 → 生成 skip 或显著标注，不硬造。
6. 验收：`python3 scripts/validate_code.py <robot 文件>… --vars <三份变量文件>…`；环境有 robot → 加 `--dryrun`。非零 → 修到零错误，校验不通过就不是完成。

## 规则

- 一用例一文件，文件名即用例编号，测试名或 tags 带编号与优先级。
- `${键}` 必须在变量文件里闭合，不在代码里硬编码值。
- 同编号重生成 → 更新该文件；不动调用者既有文件（resources 只增改自己生成的）。
- 回复附运行命令示例：`./scripts/run_robot.sh --variablefile envs/<床名>.yaml --variablefile profiles/<型号>.yaml --variablefile vars/<编号>.yaml suites/<编号>.robot`。

## 失败路径

- 五件套缺件或输入闸非零 → 停，列缺口。
- 目标仓库定位不了 → 问调用者。
- robot 环境缺失 → 结构验收照跑，明确报告「未 dryrun」。
- 待确认条目超过半数 → 停，等调用者补命令或接口参考。

## 回复

给出：每用例的套件与变量文件路径、闭合与验收结果（PASS，或未 dryrun 及原因）、命令来源统计（资产/标准/待确认计数）、待确认清单、运行命令示例。
