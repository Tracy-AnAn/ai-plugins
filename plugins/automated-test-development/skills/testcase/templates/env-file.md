# 共享测试环境模板

同一环境的用例引用同一个环境文件。环境文件的结构、机器读块的键与取值只在本模板定义，其他文件不复述。

## 结构

- 一级标题 `# <环境名称>`，其后是人读的环境与拓扑描述（平台、浏览器或操作系统、环境、网络结构、账号体系、数据规模），逐条写。
- 末尾可带一个机器读块：以 ```yaml machine 开头的 yaml 代码块。机器读块给代码生成阶段用（入口、协议、账号引用、驱动），人读描述给手工测试用。没有机器读块也合法。

## 机器读块

- `entries`：被测系统入口清单，非空列表，必带。每项：
  - `name`：入口名，唯一。步骤文档的验证通道与自动化标注用名字引用它。
  - `kind`：`web` / `api` / `cli` / `db`，取一。决定代码生成用哪类驱动（浏览器、HTTP、SSH 命令、SQL）。
  - `via`：连接方式，`ssh` / `local` / `serial` / `tcp` 取一。`cli` 必带——怎么连（testpmd 交互终端是 ssh 后的交互会话、本机进程还是串口）是本阶段要明确的事实；具体地址（哪台机、哪个端口）是部署信息，不写在这里，由运行环境注入。
  - `session`：`cli` 可带，`interactive`（持久交互会话，如 testpmd `-i`）或 `exec`（单次执行），缺省 `exec`。
  - `url`：入口地址；`web` 与 `api` 必带，`cli` 与 `db` 视环境可省。
  - `auth`：可选，认证引用。只写 `env:变量名` 或 `vault:路径`，不写明文；明文不落文件，token 由使用者的环境提供。
- `vars`：共用环境事实的键值表，可选。键 snake_case，值标量，可带来源注释；待定值写 `null`。步骤文档的环境占位符用 `<vars.<键>>` 引用它（见 steps-schema.md 的占位符一节）。
- `driver`：可选，映射。UI 自动化的驱动参数（如 `browser`）。

## 骨架

````markdown
# <环境名称>

- <人读环境与拓扑描述，逐条>

```yaml machine
entries:
  - name: <入口名>
    kind: <web|api|cli|db>
    via: <ssh|local|serial|tcp；cli 必带>
    session: <interactive|exec；cli 可带，缺省 exec>
    url: <入口地址；web/api 必带，cli/db 可省>
    auth: <env:变量名 或 vault:路径；无认证则省>
vars:
  <共用环境事实键值，可带来源注释；待定写 null>
driver:
  <驱动参数键值>
```
````

引用规则（路径相对于用例文件、引用的文件必须存在）在 `test-case.md` 定义。