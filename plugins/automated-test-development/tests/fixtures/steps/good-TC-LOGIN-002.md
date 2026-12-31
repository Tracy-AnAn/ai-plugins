# 测试步骤：TC-LOGIN-002

- **用例标题**：连续输错密码五次账号锁定三十分钟
- **所属模块**：登录
- **优先级**：P1
- **来源**：testcases/TC-LOGIN-002.md；testcases/configs/TC-LOGIN-002.yaml

## 测试环境

引用：../login-env.md

## 前置准备

1. [自动化|数据] 准备 4 组错误密码：WrongPw1、WrongPw2、WrongPw3、WrongPw4（配置项 attempts_before_lock = 4）
2. [自动化|数据] 记录正确密码 Passw0rd!
3. [人工依赖] 在管理员后台确认账号 user01 已注册且状态正常（无查询接口参考，代码生成时跳过并标注需人工先执行）
4. 确认登录页可达
   ```bash
   curl -s -o /dev/null -w '%{http_code}' https://pre.example.com/login
   ```

## 详细步骤

### 步骤 1（用例步骤 1：打开登录页，用 user01 连续第 1 至 4 次输入错误密码并点击「登录」）

1. 在测试机 Chrome 132 打开登录页 `<global_var.login_url>`
2. 输入用户名 `user01`、密码 `WrongPw1`，点击「登录」按钮
3. 重复第 2 步，分别换用 `WrongPw2`、`WrongPw3`、`WrongPw4`，累计 4 次

**验证**：
1. 通道：login-portal；每次提交后页面提示「用户名或密码错误」（按目标环境核对提示文案）；等待：默认
2. 通道：login-portal；第 4 次后账号未锁定，密码框仍可输入；等待：默认

### 步骤 2（用例步骤 2：第 5 次输入错误密码并点击「登录」）

1. 在登录页输入用户名 `user01`、密码 `WrongPw5`，点击「登录」按钮

**验证**：
1. 通道：login-portal；页面提示「账号已锁定」并显示预计解锁时间（按目标环境核对提示文案）；等待：默认
2. 通道：curl -s https://pre-admin.example.com/api/users/user01 -H "Authorization: Bearer $ADMIN_TOKEN"；账号的 lock_remaining_minutes 为 30（lock_duration_minutes = 30）；等待：默认

### 步骤 3（用例步骤 3：等待 30 分钟后输入正确密码并点击「登录」）

1. 等待 <var.lock_duration_minutes> 分钟（配置项 lock_duration_minutes = 30），以页面显示的预计解锁时间为准
2. 在登录页输入用户名 `user01`、密码 `Passw0rd!`，点击「登录」按钮

**验证**：
1. 通道：login-portal；登录成功，跳转到用户首页，显示账号 user01 的昵称；等待：以预计解锁时间为准（lock_duration_minutes = 30）

## 清理

1. 等待账号自动解锁
2. 如 30 分钟后仍未解锁，在管理员后台解锁 user01

## 待确认

无