# auto-gen-robot

自动生成系列插件。当前收录一个 skill：`test-case-generator`，把自然语言描述的测试点或测试内容，转换成按模板组织的测试用例。

插件自带一份测试用例模板。字段、章节、取值范围只在模板一处定义（`skills/test-case-generator/templates/test-case.md`）。转换结果逐条过脚本校验（`skills/test-case-generator/scripts/validate_cases.py`），零错误才算完成。

## 它能做什么

输入接受两种形态：

- 测试点列表，一句话里可以并列多个检查点。
- 一段测试内容或行为描述。

例如输入：

> 登录要测：正常登录；密码连续输错 5 次锁定 30 分钟。

会产出两条用例。其中一条：

```markdown
# 测试用例：TC-LOGIN-002

- **用例标题**：连续输错密码五次账号锁定三十分钟
- **所属模块**：登录
- **用例类型**：异常
- **优先级**：P1
- **执行方式**：手工
- **前置条件**：账号 user01 已注册，且准备了 5 组错误密码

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

## 备注

来源测试点：密码连续错误锁定。由「连续输错密码 5 次锁定 30 分钟」派生边界与解锁路径。
```

## 转化规则

- 并列检查拆成独立测试点；一条可独立验证的路径一条用例。
- 填模板只用输入里出现的内容。输入明确给出数值或枚举时，可按等价类与边界值派生用例，派生关系写进备注。
- 输入没写的行为不编造，缺口列入回复的待确认清单。
- 操作步骤与预期结果逐条对应，序号一致。
- 无内容的字段或章节写「无」，不空着，不省略。

## 输出与编号

- 默认写 `testcases/<模块代码小写>.md`，同一模块进同一文件，不同模块分开文件，追加不覆盖。
- 编号 `TC-<模块代码>-<三位序号>`。输出文件已存在时，新用例从已有最大序号之后续编。
- 调用者给了输出路径则写到那里，文件不存在则创建。

## 校验

在插件根目录运行：

```bash
python3 skills/test-case-generator/scripts/validate_cases.py testcases/login.md
```

退出码：`0` 全部通过，`1` 存在校验错误，`2` 读取失败。每条错误带用例编号与字段名。校验脚本的行为测试：

```bash
python3 tests/test_validate_cases.py
```

## 安装

本插件收录在 ai-plugins 市场：

```
/plugin marketplace add Tracy-AnAn/ai-plugins
/plugin install auto-gen-robot@ai-plugins
```

安装后两种触发方式：

- 直接说「把下面的测试点转成测试用例」，skill 按描述自动加载。
- 显式调用 `/auto-gen-robot:test-case-generator`。

## 文件

- `skills/test-case-generator/SKILL.md` — 转化规则
- `skills/test-case-generator/templates/test-case.md` — 用例模板，唯一定义处
- `skills/test-case-generator/scripts/validate_cases.py` — 输出校验
- `tests/` — 校验脚本的行为测试

## 许可

MIT。