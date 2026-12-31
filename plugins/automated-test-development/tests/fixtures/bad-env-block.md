# 坏环境文件

- 预发环境，仅供校验测试使用

```yaml machine
entries:
  - name: user-portal
    kind: web
    session: exec
  - name: admin-api
    kind: http
    url: https://pre-admin.example.com/api
  - name: admin-api
    kind: api
    url: https://pre-admin.example.com/api
    auth: secret123
    host: 10.0.0.1
  - name: dut-console
    kind: cli
    session: repl
  - name: dut-serial
    kind: cli
    via: ssh
    session: interactive
vars:
  dut_pci_addr: "待定（装机的 PCI 槽位）"
driver: chrome
```