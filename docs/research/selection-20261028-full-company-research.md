# 2026-10-28 当日选股与公司研究

完整数据核验通过后运行四个启用策略，去重得到 **0只** 最终候选。
当日0AMV收盘 **1,412.786**，较2026-10-27的1,369.356变动 **+3.1716%**。
状态 `bear`，信号 `hold`；按现有策略配置执行门控。
本日涨幅未达到现有4%转牛阈值，状态继续为bear。

## 数据核验

市值5576条，源日期全部为2026-10-28；7/7指数覆盖当日。
完整扫描5853个代码，5570只正成交股票K线全部核验。
6只全天停牌及277个历史、退市或换码代码逐只留证。
普通可交易缺失0，errors和failed_list均空。只声明近期策略窗口核验，更早保留行不声明完成全历史回测审计。
[当日保留输入](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/data/selection_inputs/20261028>)

## 发布延迟与执行顺序

两台0AMV服务器在09:39:13Z前均正常认证但只返回27日。最新、目标日、未来上界及550条历史查询已排除查询边界问题，按退避节奏切换两源续查。
10:08:58Z首次获得28日，2026-10-28T10:09:08+00:00落库；完整门禁于2026-10-28T10:10:04+00:00通过后才执行选股，未以旧日数据或选股结果替代。

## 四策略结果

| 启用策略 | 最终候选数 |
| --- | ---: |
| zhixing_b2_key_k | 0 |
| bbi_short_long | 0 |
| bbi_kdj | 0 |
| bbi_kdj_line_lifecycle | 0 |

生命周期策略有6个原始信号被当日0AMV `bear` 门控过滤；过滤前的信号不属于最终候选，未用于逐股调研。

## 研究结论

没有需要逐股调研的最终候选，因此本日不启动逐股研究。
没有将门控过滤前的信号或前一交易日候选列作今日结果。

## 核验记录

[运行报告](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261028/run_report.md>)
[完整数据门禁](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261028/final_data_verification.json>)
[四策略及JSON/CSV一致性](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261028/selection_verification.json>)
[研究来源核验](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261028/research_source_verification.json>)
[执行与故障恢复记录](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261028/execution_notes.md>)
