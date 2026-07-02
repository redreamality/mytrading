## 1. Contracts And Data
- [x] 1.1 Add a date-aware 0AMV red-layer gate interface that can rebuild regime states from `0amv_daily.csv`.
- [x] 1.2 Convert 0AMV regime states into existing `MarketRegimeInput` semantics where possible.
- [x] 1.3 Support configurable missing-data behavior, defaulting to existing behavior.

## 2. Strategy Integration
- [x] 2.1 Add an optional per-strategy red-layer gate setting without changing default strategy behavior.
- [x] 2.2 Apply the gate consistently to `select` and `precompute_signals` paths.
- [x] 2.3 Cover `bbi_kdj_line_lifecycle`, `zhixing_b2_key_k`, B2 family strategies, and `zhixing_brick_turn`.
- [x] 2.4 Preserve existing `*_active` research variants or mark them as research-only if superseded.

## 3. CLI And Reports
- [x] 3.1 Wire selection, backtest, and close-decision entry points to the same gate construction path.
- [x] 3.2 Record red-layer source, regime, rule, and filtered counts in output metadata.
- [x] 3.3 Update strategy docs to distinguish production 0AMV gate from research active-market factors.

## 4. Validation
- [x] 4.1 Unit test 0AMV daily K to historical regime gate reconstruction.
- [x] 4.2 Unit test that default strategy behavior is unchanged when the gate is disabled.
- [x] 4.3 Unit test that configured gate suppresses new entry signals on blocked dates for both precompute and direct select paths.
- [x] 4.4 Integration smoke test that selection/backtest/decision consume the same gate result.
- [x] 4.5 Run targeted strategy tests and a small `--limit` backtest smoke.
