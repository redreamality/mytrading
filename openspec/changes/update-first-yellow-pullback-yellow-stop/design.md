# Design: First Yellow Pullback Yellow-Line Stop

## Context
回测引擎先评估策略级 `StopLossCondition`，再评估普通策略卖出信号。黄线连续失守属于风险退出，应进入前者，才能保持风险层优先级和结构化退出分类。

## Decisions
- 新增独立 `YellowLineConfirmStopLoss`，只读取买入日起的持仓 K 线与统一 ZXDQ/ZXDKX 指标。
- 触发条件是最近 N 根持仓 K 线均满足 `close < yellow`；默认 `N=2`，因此第一根只观察，第二根仍未收回才退出。
- `CompositeStopLoss` 中先检查只输一根价格止损，再检查黄线确认止损；同日同时满足时保留更具体的初始价格止损原因。
- 全案例动作重放按持仓期扫描每段连续跌破的第一根，显示黄线观察动作；实际退出仍以报告中的判断日和成交日为准。

## Risks / Trade-offs
- 黄线规则会更早截断部分后续反弹，也可能降低左尾；必须用完整多窗口结果比较，不能仅凭单案例判断。
- 历史末端缺行情时只重放已存在 K 线上的观察动作，不推测缺失日期的黄线数值。
