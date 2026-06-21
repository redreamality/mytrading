# Change: add-keyk-congestion-guard

## Why
2020-2026 rolling 回测显示，`zhixing_b2_key_k` 的低赔率窗口主要出现在同日 key_k 信号拥挤状态。研究矩阵表明，跳过同日 key_k 信号数大于 3 的交易日，可将组合窗口级 profit factor 从 1.58 提升到 2.02，同时平均收益从 0.76% 提升到 1.04%。

## What Changes
- 为 `zhixing_b2_key_k` 增加可选的同日信号拥挤过滤参数，默认关闭以保持现有行为。
- 过滤仅作用于预计算信号索引，按日期统计原始 key_k 命中数，超过阈值的交易日不产生新开仓信号。
- 回测和日终候选应记录该过滤口径，避免把拥挤日过滤误解释为个股形态失败。
- 以盈亏比指标验证，不以绝对胜率作为主排序依据。

## Impact
- Affected specs: `zhixing-module`
- Depends on active change: `add-zhixing-module-strategy`
- Affected code:
  - `src/mytrading/strategies/zhixing_key_k.py`
  - `src/mytrading/strategies/zhixing_key_k_precompute.py`
  - `configs/strategies.json`
  - `tests/test_key_k_breakout.py`
  - `scripts/research/run_keyk_big_bullish_feature_matrix.py`
- Evidence:
  - `artifacts/backtest/keyk_quality_congestion_matrix_2020_2026_selected/recommendation.md`
