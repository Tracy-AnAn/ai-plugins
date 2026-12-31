# 变量列表模板

全局变量列表与型号变量列表共用本模板的结构。顶层结构、键的命名与两类列表的职责只在本模板定义，其他文件不复述。

## 结构

- yaml 文件，顶层只有三个键：
  - `title`：列表标题，一句话（如 `Global variables of the DPDK automated test suite`）。
  - `description`：列表的用途与引用范围说明。
  - `params`：变量键值表，非空。键 snake_case 语义命名；值是键的含义说明（如 `dpdk_dir: "DPDK源码目录"`）。生成阶段只用键；运行前由使用者把说明换成真值。
- 两类列表同一形状，职责不同：
  - 全局变量列表：一套测试一份，承载 `<global_var.<键>>` 的键——环境事实与全局规格值（如 `dut_ip`、`nic_model`）。
  - 型号变量列表：同样一套测试一份，声明本套件支持的 `<model_var.<键>>` 键——随被测型号变化的取值（如 `overmtu_stat_name`、`min_mtu`）。它只声明键；真值在被测型号的 model 文件里（如某网卡的 model.yaml 写 `min_mtu: 100`），运行前按被测型号解析。

## 骨架

```yaml
title: Global variables of the DPDK automated test suite
description: DPDK自动化测试套件的全局变量定义文件，所有测试用例均可引用此文件中的变量
params:
  dpdk_dir: "DPDK源码目录"
  dpdk_buildir: "DPDK构建目录"
  dut_port_list: "被测网卡PCI地址列表"
  dut_ip: "被测网卡所在服务器 IP 地址"
  te_ip: "测试网卡所在服务器 IP 地址"
  te_ifname_list: "测试网卡端口名称"
  nic_model: "被测网卡型号"
```
