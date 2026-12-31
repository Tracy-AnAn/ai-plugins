# automated-test-development

自动化测试开发插件。当前收录五个功能 skill：`testcase` 把测试点或测试内容转换成按模板组织的测试用例，输入可以是一段话、一份需求文档，或已有的类用例描述；`config` 从用例描述文件提取配置信息，生成该用例的配置文件；`steps` 基于用例生成详细测试步骤文档，含具体操作命令与验证点，可直接照做手工测试；`coding` 以三段产物为输入生成 Robot Framework 代码，输入闭合校验与机器验收；`in-your-own-words` 让 Claude 用自己的话复述你的目标，是 pstack 插件同名 skill 的原样收录。

插件自带一份测试用例模板。字段、章节、取值范围只在模板一处定义（`skills/testcase/templates/test-case.md`）。转换结果逐条过脚本校验（`skills/testcase/scripts/validate_cases.py`），零错误才算完成。

插件自身的开发与产出物共用一套工程原则：pstack 的 23 条 `principle-*` skill 原样收录在 `skills/principle-*/`（pstack 共 25 条，Kernel Source Evidence、Explain the Number 两条域外不收），只支持显式调用。

## 它能做什么

输入接受三种形态：

- 一段话：测试点或测试内容描述，一句话里可以并列多个检查点。
- 需求文档：路径或粘贴的片段，测试点从需求条目里提取。
- 类用例描述：已有的类似测试用例描述，字段与结构映射进模板，缺的写「无」或「待定」。

例如输入：

> 登录要测：正常登录；密码连续输错 5 次锁定 30 分钟。

会产出两条用例。其中一条：

```markdown
# 测试用例：TC-LOGIN-002

- **用例标题**：连续输错密码五次账号锁定三十分钟
- **所属模块**：登录
- **关联需求**：R-102 登录失败处理
- **用例类型**：异常
- **优先级**：P1
- **执行方式**：自动化
- **前置条件**：账号 user01 已注册，且准备了 5 组错误密码

## 测试环境

引用：envs/login-env.md

## 测试数据

无

## 操作步骤

1. 打开登录页，用 user01 连续第 1 至 4 次输入错误密码并点击「登录」
2. 第 5 次输入错误密码并点击「登录」
3. 等待 30 分钟后输入正确密码并点击「登录」

## 预期结果

1. 前 4 次均提示「用户名或密码错误」，账号未锁定，可继续尝试
2. 第 5 次提示「账号已锁定」，并显示预计解锁时间
3. 锁定满 30 分钟后登录成功，进入用户首页

## 后置清理

等待 30 分钟让账号自动解锁；如未解锁，用管理员账号解锁 user01

## 备注

来源测试点：密码连续错误锁定。由「连续输错密码 5 次锁定 30 分钟」派生边界与解锁路径。
```

## 转化规则

- 并列检查拆成独立测试点；一条可独立验证的路径一条用例。
- 提取后交互确认：调用者勾选要转的测试点，可自由输入或对话调整（补充、改写、合并、删除都行）。调用者事先说明不交互（「直接生成」这类话）→ 跳过确认全部转；非交互环境把测试点列在回复里等下一轮。
- 测试框架不进用例字段。框架在脚本生成时才指定，同一用例可用不同框架生成多次，用例与脚本解耦；框架选择由后续的脚本生成 skill 接管。
- 填模板只用输入里出现的内容。输入明确给出数值或枚举时，可按等价类与边界值派生用例，派生关系写进备注。
- 输入没写的行为不编造，缺口列入回复的待确认清单。
- 操作步骤与预期结果逐条对应，序号一致。
- 操作步骤写抽象操作：命名操作与对象，带参数值（登录；配置 MTU；配置网口 1 和网口 2 的 bond 组，模式为 active-backup）。不写具体配置命令、脚本、文件路径，实现由脚本生成阶段按框架落地。
- 操作步骤写明操作对象与入口（页面与按钮、网口与配置项），不写「检查是否正常」这类不可验证语句。预期结果显式写数据变化与状态变化，不只写页面提示。
- 输入提到或隐含平台、浏览器、环境、网络结构、账号体系 → 写进测试环境。同一批用例环境相同 → 抽成共享环境文件，用例引用它，不逐条复制。
- 输入给出需求编号或需求文档路径 → 填关联需求；没给写「无」。
- 无内容的字段或章节写「无」，不空着，不省略。

## 输出与编号

- 默认写 `testcases/<用例编号>.md`，一条用例一个文件，文件名即用例编号；同编号重转 → 更新该文件。
- 编号 `TC-<模块代码>-<三位序号>`。新用例的序号避开 `testcases/` 里已有的编号，同模块代码从最大序号之后续编。
- 共享环境文件放 `testcases/envs/<名称>.md`，用例写一行「引用：<路径>」指向它。引用路径相对于用例文件。环境文件可带机器读块（`entries` 入口清单——cli 入口必带 `via` 连接方式，具体地址留空由运行环境注入；`driver` 驱动——结构见 `skills/testcase/templates/env-file.md`），`auth` 只写 `env:`/`vault:` 引用，不落明文。
- 共享变量键沉淀在变量列表：全局 `testcases/global-vars.yaml`、型号 `testcases/model-vars.yaml`（结构见 `skills/testcase/templates/var-list.md`）。提供了列表 → 选键优先复用已有键；缺合适的键或未提供 → 补进列表并报告。
- 调用者给了输出路径则写到那里，文件不存在则创建。

## 校验

在插件根目录运行：

```bash
python3 skills/testcase/scripts/validate_cases.py testcases/TC-LOGIN-002.md
```

退出码：`0` 全部通过，`1` 存在校验错误，`2` 读取失败。每条错误带用例编号与字段名。测试环境里「引用：」指向的文件必须真实存在，校验脚本会查。校验脚本的行为测试：

```bash
python3 tests/test_validate_cases.py
python3 tests/test_validate_configs.py
python3 tests/test_validate_steps.py
```

## config：用例配置生成

从 case 描述文件与 steps 步骤文档里提取可参数化取值，每条用例生成一个配置文件。提取范围：case 测试数据与 steps 里的值占位符（`<var.<键>>` 全进 params；`<global_var.<键>>` 未提供全局变量文件时也回填进 params，提供了则不重复写——值在全局文件里；全局变量文件为变量列表结构（键顶层平铺，运行副本即 robot 的 `--variablefile` 输入）；`<model_var.<键>>` 不进 config，键在套件的型号变量列表声明，真值在被测型号的 model 文件）、功能规格（最大错误次数、锁定时长）、测试边界（区间端点）、循环次数、取值范围、测试数据里的输入值。只提取 case 与 steps 里出现的值，键语义命名，每键可带来源注释。

类型 json/yaml/toml 由调用者指定；不指定 → 跟随输出目录已有配置文件的格式惯例，没有先例 → yaml。其他类型报错停止。待定取值写 `null`（toml 无 null 则省略该键），不用「待定（…）」字符串占位，生成代码才能机器区分值与占位。

```bash
# 在插件根目录运行校验；提供了全局变量文件再加 --global-vars <文件>
python3 skills/config/scripts/validate_configs.py testcases/configs/TC-LOGIN-002.yaml --cases testcases/TC-LOGIN-002.md --steps testcases/steps/TC-LOGIN-002.md
```

输出默认写 `testcases/configs/<用例编号>.<扩展名>`。结构、必填键与命名规则见 `skills/config/templates/config-schema.md`。

## steps：详细测试步骤生成

基于 testcase 的用例文件生成详细测试步骤文档，含具体操作命令与验证点，测试人员照文档可直接完成手工测试。配置文件存在 → 参数值用配置里的；不存在 → 用 case 的测试数据值。

命令来源三条优先级：调用者给的命令参考逐字落地；没给 → 通用操作用标准命令并标注「按目标环境核对」；产品特定 CLI 无参考 → 不编造，进待确认章节。前置条件展开成前置准备，条目标注自动化路径（命令块不用标；不带的写 `[自动化|数据]`、`[自动化|<入口名>]`、`[人工依赖]`），后置清理展开成具体命令。用例步骤 N 与文档步骤 N 小节一一对应，每小节一个验证块：断言逐条编号，每条带通道（环境入口名或完整命令，无来源进待确认）、观察点与期望值、等待（条件或时长，无来源用默认值）。值占位符分三类：`<var.键>`（用例局部，值在用例 config yaml 的 params）、`<global_var.键>`（全局共享，值在调用者给的全局变量 yaml；未提供则回填进 config yaml）、`<model_var.键>`（型号相关，键在套件型号变量列表声明，真值在被测型号的 model 文件，不进 config）；旧 `<vars.键>` 语法废弃。

```bash
# 在插件根目录运行校验
python3 skills/steps/scripts/validate_steps.py testcases/steps/TC-LOGIN-002.md --cases testcases/TC-LOGIN-002.md
```

输出默认写 `testcases/steps/<用例编号>.md`，一条用例一份。结构、展开与命令来源规则见 `skills/steps/templates/steps-schema.md`。

## in-your-own-words

让 Claude 用自己的话复述它理解的你的目标与要解决的问题，检查理解是否一致。来自 pstack 插件的原样收录，不自动触发，只支持显式调用：

```
/automated-test-development:in-your-own-words
```

## 安装

本插件收录在 ai-plugins 市场：

```
/plugin marketplace add Tracy-AnAn/ai-plugins
/plugin install automated-test-development@ai-plugins
```

安装后显式调用。所有 skill（含 23 条 `principle-*` 原则 skill）都设了 `disable-model-invocation`，不自动触发：

- `/automated-test-development:testcase` — 把测试点或测试内容转成测试用例。
- `/automated-test-development:config` — 从用例描述文件生成配置文件。
- `/automated-test-development:steps` — 从用例生成详细测试步骤文档。
- `/automated-test-development:code` — 以三段产物生成自动化测试代码。
- `/automated-test-development:in-your-own-words` — 复述目标。

23 条工程原则 skill 原样收录自 pstack（`principle-*`），同样显式调用，如 `/automated-test-development:principle-test-behavior-not-implementation`、`/automated-test-development:principle-fix-root-causes`。

## 文件

- `skills/principle-*/` — 工程原则 skill，pstack 原样收录 23 条
- `skills/testcase/SKILL.md` — 转化规则
- `skills/testcase/templates/test-case.md` — 用例模板，唯一定义处
- `skills/testcase/templates/env-file.md` — 共享环境文件模板（含机器读块），唯一定义处
- `skills/testcase/templates/var-list.md` — 变量列表模板（全局与型号变量），唯一定义处
- `skills/testcase/scripts/validate_cases.py` — 输出校验
- `skills/config/SKILL.md` — 配置提取规则
- `skills/config/templates/config-schema.md` — 配置结构模板，唯一定义处
- `skills/config/scripts/validate_configs.py` — 配置校验
- `skills/steps/SKILL.md` — 详细步骤生成规则
- `skills/steps/templates/steps-schema.md` — 步骤文档模板，唯一定义处
- `skills/steps/scripts/validate_steps.py` — 步骤文档校验
- `skills/coding/SKILL.md` — 代码生成规则与目标仓库发现表
- `skills/coding/scripts/validate_inputs.py` — 输入闸（五件套在位 + 串三个校验器）
- `skills/coding/scripts/validate_code.py` — 生成代码的结构对账
- `skills/in-your-own-words/SKILL.md` — 复述目标，pstack 同名 skill 原样收录
- `docs/codegen-inputs.md` — 自动化代码生成的输入缺口分析与决策记录
- `tests/` — 校验脚本的行为测试

## 许可

MIT。