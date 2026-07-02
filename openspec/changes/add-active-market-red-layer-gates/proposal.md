# Change: add-active-market-red-layer-gates

## Why
0AMV 活跃市值日 K 已经能同步到本地，并生成 `0amv_regime_state.json`。当前策略里的活跃市场过滤仍偏研究口径：只覆盖少数 B2 变体，且部分逻辑从全市场个股成交额临时聚合，不能作为统一的红色层择时入口。

如果继续为每个策略复制 `*_active` 变体，策略数量会膨胀，选股、回测与日终决策也容易出现不同口径。本变更把 0AMV 红色层做成可配置、可解释、可回测的通用新开仓限制。

## What Changes
- 新增 0AMV 红色层 gate：从 `data/active_market_value/0amv_regime_state.json` 读取最新 regime，并按交易日决定是否允许新信号。
- 为策略增加可选配置项来启用红色层限制，默认关闭以保持现有行为。
- 让选股、回测、日终决策在策略信号层复用同一套 gate，而不是各自实现过滤。
- 先覆盖当前主候选和知行蓝色层策略：`bbi_kdj_line_lifecycle`、`zhixing_b2_key_k`、`zhixing_b2`、`zhixing_b2_parallel`、`zhixing_b2_eager_move`、`zhixing_b2_eager_double30`、`zhixing_b2_quality_suite`、`zhixing_brick_turn`。
- 保留现有全市场成交额聚合因子作为研究对照，不把它继续作为生产红色层默认口径。
- 在候选、回测报告或策略结果元数据中记录 gate 来源和过滤原因。

## Scope
- A 股、日频、收盘后选股/回测/日终决策。
- 只限制新开仓信号；已有持仓仍交给黄色层生命周期、止损和日终决策仓位规则处理。
- 只消费已经落地的 0AMV regime，不在本变更中修改 0AMV 抓取协议。

## Out of Scope
- 自动推导板块主线/支线。
- 自动调整持仓仓位比例或强制清仓。
- 修改 0AMV 阈值公式本身；阈值调参作为后续研究任务。
- 默认打开所有策略的红色层 gate。

## Impact
- Affected specs:
  - `zhixing-module`
- Depends on active changes:
  - `add-zhixing-module-strategy`
  - `add-close-decision-foundation`
- Affected code:
  - `src/mytrading/market_data/active_market_regime.py`
  - `src/mytrading/factors/market_regime.py`
  - `src/mytrading/strategies/`
  - `src/mytrading/cli/select_runner.py`
  - `src/mytrading/cli/decision.py`
  - `src/mytrading/cli/backtest.py`
  - `src/mytrading/backtest/signal_cache.py`
  - `configs/strategies.json`
  - `tests/`
  - `docs/strategies.md`
