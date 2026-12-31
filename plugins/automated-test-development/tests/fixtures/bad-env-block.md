# 坏环境文件

- 预发环境，仅供校验测试使用

```yaml machine
entries:
  - name: user-portal
    kind: web
  - name: admin-api
    kind: http
    url: https://pre-admin.example.com/api
  - name: admin-api
    kind: api
    url: https://pre-admin.example.com/api
    auth: secret123
driver: chrome
```