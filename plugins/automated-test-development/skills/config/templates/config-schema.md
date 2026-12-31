# 用例配置模板

每条用例一个配置文件。结构、必填键、命名与取值规则只在本模板定义，其他文件不复述。

## 结构

四个顶层键，缺一不可，不多不少：

- `case_id`：用例编号，与 case 文件一致（`TC-<模块代码>-<三位序号>`）
- `module`：所属模块
- `title`：用例标题
- `params`：可参数化取值的键值表，非空。收录 case 测试数据与 steps 步骤文档里的值占位符：`<var.<键>>` 的键全部进 params；`<global_var.<键>>` 的键在未提供全局变量文件时也进 params（提供了 → 值在全局文件里，params 不重复写）

全局变量文件（调用者提供，变量列表结构见 `skills/testcase/templates/var-list.md`）：`global_var` 类的值家，params 键 snake_case，值可写含义说明（运行前换成真值）。

## 命名与取值

- 键名 snake_case 语义命名：`max_failed_attempts`、`lock_duration_minutes`、`username_min_length`。
- 值用 case 原值：数字、字符串、布尔、数组或对象。范围用 `[min, max]` 数组；循环次数是数字；边界值单独成键。
- 待定的取值写 `null`（json/yaml 原生支持；toml 无 null，待定键省略并在来源注释里说明），不用「待定（…）」字符串占位——生成代码要能机器区分「值」与「占位」。
- 每键可带来源注释（yaml/toml 支持，json 省略）：

```yaml
max_failed_attempts: 5     # 来源：测试点「连续输错密码 5 次」
lock_duration_minutes: 30  # 来源：预期结果 2「锁定 30 分钟」
```

## 类型

支持 json、yaml、toml，其他类型报错停止。不指定时自动选择：跟随输出目录里已有配置文件的格式惯例；没有先例 → yaml（可带来源注释）。

## 示例

```yaml
case_id: TC-LOGIN-002
module: 登录
title: 连续输错密码五次账号锁定三十分钟
params:
  max_failed_attempts: 5     # 来源：测试点「连续输错密码 5 次」
  attempts_before_lock: 4    # 来源：操作步骤 1「第 1 至 4 次输入错误密码」
  lock_duration_minutes: 30  # 来源：预期结果 2「锁定 30 分钟」
  username: user01            # 来源：测试数据
```

```json
{
  "case_id": "TC-LOGIN-001",
  "module": "登录",
  "title": "已注册用户用正确账号密码登录成功",
  "params": {
    "username": "user01",
    "password": "Passw0rd!"
  }
}
```

```toml
case_id = "TC-LOGIN-001"
module = "登录"
title = "已注册用户用正确账号密码登录成功"

[params]
username = "user01"
password = "Passw0rd!"
```