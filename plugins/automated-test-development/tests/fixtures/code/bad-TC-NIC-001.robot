*** Settings ***
Documentation     超长包在 MTU 边界被丢弃并计数（TC-NIC-001，坏样例：一文件两测试、tags 缺优先级、变量未闭合、resource 不存在）
Resource          resources/no_such_resource.robot

*** Test Cases ***
TC-NIC-001 超长包在 MTU 边界被丢弃并计数
    [Tags]    TC-NIC-001
    [Setup]    Run Keywords    前置：确认 MTU    ${mtu_norm}
    ...    AND    前置：记录丢包计数基线    ${overmtu_stat_name}
    发送超长帧    ${frame_overmtu}
    验证正常转发计数不变
    查询丢包计数并断言加一    ${nope_key}

TC-NIC-001 重发超长帧再验证一次
    [Tags]    TC-NIC-001
    发送超长帧    ${frame_overmtu}
    查询丢包计数并断言加一    ${overmtu_stat_name}
