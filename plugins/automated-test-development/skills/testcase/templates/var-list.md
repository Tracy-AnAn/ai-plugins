# 变量列表模板

全局变量列表与型号变量列表共用本模板的结构。结构、键的命名与两类列表的职责只在本模板定义，其他文件不复述。

## 结构

- yaml 文件，变量键**顶层平铺**，一层键值表。不包 `params` 之类的壳：列表的运行副本由 robot 以 `--variablefile` 加载，壳会让用例取不到值。
- 文件头注释写标题与用途；每个键上方一行注释写含义说明。
- 键 snake_case 语义命名。生成阶段值可写占位或说明；复制成运行副本前全部换成真值。
- 两类列表同一形状，职责不同：
  - 全局变量列表：一套测试一份（默认 `testcases/global-vars.yaml`），承载 `<global_var.<键>>` 的键——环境事实与全局规格值（如 `dut_ip`、`nic_model`）。运行副本 `envs/<测试床名>.yaml`，一份测试床一份，复制后填真值。
  - 型号变量列表：同样一套测试一份（默认 `testcases/model-vars.yaml`），声明本套件支持的 `<model_var.<键>>` 键——随被测型号变化的取值（如 `mtu_drop_stat_name`、`min_mtu`）。运行副本 `profiles/<型号>.yaml`，文件名与全局键 `nic_model` 的值对应，一个型号一份；真值来自规格手册与实际输出核对。
- 运行时加载两份副本：`--variablefile envs/<床名>.yaml --variablefile profiles/<型号>.yaml`，平铺合并，用例里直接 `${键}` 取值。

## 骨架（全局，testcases/global-vars.yaml）

```yaml
# DPDK 自动化测试全局变量模板
# 复制为 envs/<测试床名>.yaml，填入真实值，运行时用 --variablefile 指定
# 变量名必须顶层平铺；列表顺序两端必须一一对应

# DPDK 源码目录（DUT 服务器上的路径）
dpdk_dir: /path/to/dpdk

# DPDK 构建目录（DUT 服务器上的路径，testpmd 等可执行文件所在）
dpdk_buildir: /path/to/dpdk/build

# 被测网卡 PCI 地址列表（DUT 服务器，dpdk-devbind.py --status 可查）
dut_port_list: ["0000:17:00.0", "0000:17:00.1"]

# 被测网卡所在服务器（DUT）IP
dut_ip: 192.168.1.10

# 测试仪表网卡所在服务器（TE）IP
te_ip: 192.168.1.20

# 测试网卡端口名称列表（TE 服务器，ip link 可查；顺序与 dut_port_list 一一对应）
te_ifname_list: [ens1f0, ens1f1]

# 被测网卡型号（关联 profiles/<型号>.yaml）
nic_model: model-a
```

## 骨架（型号，testcases/model-vars.yaml）

```yaml
# 型号变量声明模板（一份测试一份，声明本套件用到的 model_var 键）
# 复制为 profiles/<型号>.yaml，文件名与 envs/<床名>.yaml 里 nic_model 的值对应
# 数值来源是网卡规格手册与实际输出核对；变量名必须顶层平铺

# 最小 MTU 值（规格手册）
min_mtu: 68

# 最大 MTU 值（规格手册）
max_mtu: 9600

# 最大接收队列数（规格手册）
max_rxq: 64

# 超 MTU 丢包计数名称（testpmd show port xstats 输出里的计数行名，按实际输出核对）
mtu_drop_stat_name: rx_oversize_packets
```
