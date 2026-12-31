# 登录模块测试环境

- 网页端 Chrome 132，分辨率 1920×1080
- 预发环境，账号体系与生产隔离
- 短信通知走测试通道，预留手机号固定尾号 0000

```yaml machine
entries:
  - name: login-portal
    kind: web
    url: https://pre.example.com/login
  - name: admin-api
    kind: api
    url: https://pre-admin.example.com/api
    auth: env:ADMIN_TOKEN
vars:
  login_url: https://pre.example.com/login  # 来源：环境描述，预发环境登录页
driver:
  browser: chrome
```