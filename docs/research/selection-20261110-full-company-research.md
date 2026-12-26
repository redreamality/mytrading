# 2026-11-10 选股与数据核验简报

编制时间：2026-11-10T20:10:03+10:00。

当日活跃市值0AMV收盘 **1491.578**，较2026-11-09的1483.988上涨 **0.5115%**。当前市场状态为bear、信号为hold。

四个启用策略全部完成，最终候选 **0只**。

## 数据核验

| 项目 | 结果 |
| --- | --- |
| 市值快照 | 5580条，源日期全部为2026-11-10 |
| 指数 | 7/7覆盖目标日 |
| 实际完整扫描池 | 5857个代码 |
| 当日正成交K线 | 5573只，逐只核对OHLC及成交量 |
| 无成交例外 | 7只停牌，有当日名单及公司公告依据 |
| 历史代码 | 33个已生效退市、240个已换码、4个公司公告核实 |
| 普通可交易缺失 / 失败清单 | 0 / 空 |
| 完整门禁 | ok=true、selection_allowed=true |

股票输入保留于[当日独立输入](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/data/selection_inputs/20261110>)。
仅声明近期策略窗口已核验；更早保留行未进行完整历史回测审计。

## 当日选股

| 策略 | 候选数 |
| --- | --- |
| `zhixing_b2_key_k` | 0 |
| `bbi_short_long` | 0 |
| `bbi_kdj` | 0 |
| `bbi_kdj_line_lifecycle` | 0 |

生命周期策略的1个原始信号被当日0AMV bear市场过滤；其余三策略直接无候选。未调整策略或过滤配置。

## 逐股调研

没有需要逐股调研的最终候选，因此未委派研究子代理，未生成单股研究结论。
没有使用前一交易日的行情、选股结果或调研替代本日结果。

## 同步过程与限制

12只分层样本5.73秒；事前预估全池10至40分钟，单个4线程任务实际558.66秒。
活跃市值采用5、10、20、30分钟退避。19:29（UTC+10）仍只到11月9日，19:59:15首次观测到目标日，19:59:43取得本日数值；这不是精确发布时刻。
主目录和保留目录状态已一致，完整门禁通过后才运行一次当日选股。
腾讯代理中途4532次HTTP501、2次历史不足，已自动切换；最终由腾讯代理1039只、新浪4526只、腾讯原网关8只完成，全部目标日核验通过。
两腾讯网关19:47复测恢复，具体限流或防护触发原因未证实。新浪3次数据断言失败已无法复现、原触发字段未确认；689009空因子已由腾讯原网关补齐。
20项focused测试实际通过；本日脚本编译、200行上限、JSON/Markdown编码及链接检查通过。
未提交、推送、发布或修改生产源码、策略、AGENTS及原每日sync配置，保留原有改动。

## 产物

[同步、停牌逐只记录和来源诊断](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261110/run_report.md>)
[完整数据门禁](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261110/final_data_verification.json>)
[四策略及CSV/JSON一致性核验](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261110/selection_verification.json>)
[当日策略汇总JSON](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/selection/20261110/summary.json>)
[当日零候选CSV](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/selection/selection_result_20261110.csv>)
[执行错误与恢复记录](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261110/execution_notes.md>)
