# 测试步骤：TC-NIC-001

- **用例标题**：超长包在 MTU 边界被丢弃并计数
- **所属模块**：网卡
- **优先级**：P1
- **来源**：testcases/TC-NIC-001.md；testcases/configs/TC-NIC-001.yaml

## 测试环境

背靠背直连，打流机与被测机网卡 0 口互通；被测网卡型号由运行环境指定

```yaml machine
entries:
  - name: dut-testpmd
    kind: cli
    via: ssh
    session: interactive
```

## 前置准备

1. [自动化|dut-testpmd] 确认网口 0 的 MTU 已配置为 <var.mtu_norm> 字节
2. [自动化|数据] 记录发送前网口 0 的超 MTU 丢包计数基线（计数名 <model_var.overmtu_stat_name>）

## 详细步骤

### 步骤 1（用例步骤 1：向网口 0 发送长度为超长帧长度的报文）

1. 在打流机向网口 0 发送长度 <var.frame_overmtu> 字节的报文

**验证**：
1. 通道：dut-testpmd；查询网口 0 统计，正常转发计数与基线一致；等待：默认

### 步骤 2（用例步骤 2：查询网口 0 的超 MTU 丢包计数）

1. 在 dut-testpmd 会话查询网口 0 的超 MTU 丢包计数（计数名 <model_var.overmtu_stat_name>）

**验证**：
1. 通道：dut-testpmd；超 MTU 丢包计数（<model_var.overmtu_stat_name>）比基线加一；等待：默认

## 清理

1. 在 dut-testpmd 会话恢复网口 0 默认 MTU

## 待确认

无
