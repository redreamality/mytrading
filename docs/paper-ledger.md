# 日终模拟账户

选股完成后，使用同一天的冻结行情运行。按本地上证指数交易日逐日推进，首日从空仓开始。以下示例用独立目录回放两天：

```powershell
uv run python -m mytrading decision --paper --date 2026-12-17 --data-root data/selection_inputs/20261217 --limit 12 --portfolio-root artifacts/paper-check-1219/account --output artifacts/paper-check-1219/output
uv run python -m mytrading decision --paper --date 2026-12-18 --data-root data/selection_inputs/20261218 --limit 12 --portfolio-root artifacts/paper-check-1219/account --output artifacts/paper-check-1219/output
```

正式跟踪时去掉 `--limit`，使用新的账户和报告目录。标准冻结路径下，默认账本在 `artifacts/portfolio/paper/YYYY-MM-DD.json`，计划和复盘在 `artifacts/decision/paper/YYYYMMDD/`。不加 `--paper` 仍使用原有目标组合。

- `settled` 是当日结算后的持仓、现金和收盘权益。`plan.resulting_state` 是下一交易日的目标，不代表成交。
- `executions` 先记录卖出和减仓，再记录买入。开盘涨跌停按板块阈值近似判断，零成交量按停牌处理。卖不出去不释放资金和席位；买入资金不足按百股缩量。复盘列出成交数量、价格、费用和拒单原因。
- 同日重跑直接从账本恢复报告，不重新计算信号。账户参数变更、账本校验失败、交易日中断或必要行情缺失时停止。先核查原始记录和行情，按顺序补齐缺日；对比不同配置时分别指定新的 `--portfolio-root` 和 `--output`。

该命令独立运行，从冻结行情重新计算候选，未接入每日飞书任务。组合市场状态默认 `neutral`，需要外部状态时传入当日 `--market-regime-file`。短窗口抽样只检查流程，不能用于评价策略收益。
