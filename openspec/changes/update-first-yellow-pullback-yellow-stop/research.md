# Research: First Yellow Pullback Yellow-Line Stop

## Fixed Rule
- First close below the yellow line: observe only.
- Second consecutive close below the current yellow line: confirm a full risk exit.
- Backtest execution: next tradable open.
- The one-bar price stop keeps priority when both conditions trigger together.

## Result
The fixed final profile was rerun over all nine existing windows without parameter tuning. There is no unused independent holdout left because every window had already been inspected before this rule was requested.

| Window | Old Sharpe | New Sharpe | New Return | New Drawdown | Trades |
| --- | ---: | ---: | ---: | ---: | ---: |
| dev1_2024h1 | 0.62 | 0.28 | 3.53% | 7.55% | 17 |
| dev2_2024h2_2025h1 | 2.18 | 2.15 | 44.50% | 12.66% | 16 |
| holdout_2025h2 | 0.00 | 0.00 | 0.00% | 0.00% | 0 |
| audit_bull_2020 | 0.19 | 0.80 | 12.85% | 8.42% | 24 |
| audit_bear_2021_2022 | 1.21 | 1.21 | 13.24% | 3.88% | 10 |
| audit_bear_2022 | 0.03 | -3.21 | -1.04% | 1.04% | 2 |
| audit_mixed_2023 | 0.00 | 0.00 | 0.00% | 0.00% | 0 |
| audit_2026ytd | 0.07 | -0.16 | -0.19% | 8.83% | 24 |
| postselect_2019 | -0.03 | -0.02 | 2.30% | 11.42% | 13 |

Across all windows, median Sharpe is `0.00`, minimum Sharpe is `-3.21`, and only 4/9 windows have positive Sharpe. The rule remains implemented as requested, but the strategy stays disabled because the overall evidence is not strong.

Artifacts:
- `artifacts/backtest/first_yellow_pullback_yellow2_v1/all/portfolio/summary.json`
- `artifacts/backtest/first_yellow_pullback_yellow2_v1/all/portfolio/yellow-stop-window-comparison.csv`
- `artifacts/backtest/first_yellow_pullback_all_cases/dashboard.html`

Reproduce the comparison with:

```powershell
uv run python scripts/research/compare_first_yellow_pullback_yellow_stop.py
```
