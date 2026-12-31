*** Settings ***
Documentation     超长包在 MTU 边界被丢弃并计数（TC-NIC-001）
Resource          resources/nic_common.robot

*** Test Cases ***
TC-NIC-001 超长包在 MTU 边界被丢弃并计数
    [Tags]    TC-NIC-001    P1
    [Setup]    Run Keywords    前置：确认 MTU    ${mtu_norm}
    ...    AND    前置：记录丢包计数基线    ${overmtu_stat_name}
    发送超长帧    ${frame_overmtu}
    验证正常转发计数不变
    查询丢包计数并断言加一    ${overmtu_stat_name}
    [Teardown]    恢复默认 MTU
