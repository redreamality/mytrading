# 2026-11-11 选股与数据核验简报

编制时间：2026-11-11T21:53:08+10:00。

当日活跃市值0AMV收盘 **1515.741**，较2026-11-10的1491.578上涨 **1.6200%**。当前市场状态为bear、信号为hold。

四个启用策略全部完成，最终候选 **0只**。

## 数据核验

| 项目 | 结果 |
| --- | --- |
| 市值快照 | 5580条，源日期全部为2026-11-11 |
| 指数 | 7/7覆盖目标日 |
| 实际完整扫描池 | 5857个代码 |
| 当日正成交K线 | 5574只，逐只核对OHLC及成交量 |
| 无成交例外 | 6只停牌，有当日名单及公司公告依据 |
| 历史代码 | 33个已生效退市、240个已换码、4个公司公告核实 |
| 普通可交易缺失 / 失败清单 | 0 / 空 |
| 完整门禁 | ok=true、selection_allowed=true |

股票输入保留于[当日独立输入](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/data/selection_inputs/20261111>)。
仅声明近期策略窗口已核验；更早保留行未进行完整历史回测审计。

## 当日选股

| 策略 | 候选数 |
| --- | --- |
| `zhixing_b2_key_k` | 0 |
| `bbi_short_long` | 0 |
| `bbi_kdj` | 0 |
| `bbi_kdj_line_lifecycle` | 0 |

生命周期策略的6个原始信号被当日0AMV bear市场过滤；其余三策略直接无候选。未调整策略或过滤配置。

## 逐股调研

没有需要逐股调研的最终候选，因此未委派研究子代理，未生成单股研究结论。
没有使用前一交易日的行情、选股结果或调研替代本日结果。

## 同步过程与限制

10只分层样本2.83秒；事前预估全池10至40分钟，单个4线程任务实际389.80秒。
活跃市值采用单次查询并记录源端状态。19:44:58（UTC+10）首次观测到目标日，19:45:08取得本日数值；这不是精确发布时刻。
主目录和保留目录状态已一致，完整门禁通过后才运行一次当日选股。
腾讯代理中途3010次HTTP501、2次历史不足，已自动切换；最终由腾讯代理2562只、新浪3008只、腾讯原网关4只完成，全部目标日核验通过。
两腾讯网关复测均返回目标日，具体限流或防护触发原因未证实；689009空复权因子已由腾讯原网关补齐。
20项focused测试实际通过；本日脚本编译、200行上限、JSON/Markdown编码及链接检查通过。
未提交、推送、发布或修改生产源码、策略、AGENTS及原每日sync配置，保留原有改动。

## 产物

[同步、停牌逐只记录和来源诊断](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261111/run_report.md>)
[完整数据门禁](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261111/final_data_verification.json>)
[四策略及CSV/JSON一致性核验](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261111/selection_verification.json>)
[当日策略汇总JSON](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/selection/20261111/summary.json>)
[当日零候选CSV](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/selection/selection_result_20261111.csv>)
[执行错误与恢复记录](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261111/execution_notes.md>)
