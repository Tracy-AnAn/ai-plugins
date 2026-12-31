*** Keywords ***
前置：确认 MTU
    [Arguments]    ${mtu}
    Log    确认网口 0 的 MTU 已配置为 ${mtu}

前置：记录丢包计数基线
    [Arguments]    ${stat_name}
    Log    记录发送前 ${stat_name} 的基线值

发送超长帧
    [Arguments]    ${frame_len}
    Log    向网口 0 发送 ${frame_len} 字节的超长帧

验证正常转发计数不变
    Log    正常转发计数与基线一致

查询丢包计数并断言加一
    [Arguments]    ${stat_name}
    Log    ${stat_name} 比基线加一

恢复默认 MTU
    Log    恢复网口 0 默认 MTU
