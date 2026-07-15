# Change: update-first-yellow-pullback-yellow-stop

## Why
黄线首回踩持仓当前只有“只输一根”初始价格止损和盈利后的白线止盈。价格首次收盘跌破黄线后若第二根仍未收回，趋势防线已经连续失守，需要在第二根收盘确认风险退出，而不是继续等待白线条件。

## What Changes
- 为 `zhixing_first_yellow_pullback` 增加可配置的黄线收盘确认止损，默认确认天数为 2。
- 首次收盘跌破黄线只进入观察；下一根收盘仍低于当日黄线时确认全仓止损，若站回黄线则本次连续计数重置。
- “只输一根”价格止损保持更高优先级；黄线确认止损在回测中仍记录为策略风险止损，并于次日开盘成交。
- 全案例复盘标出首次收盘跌破黄线的观察动作，并区分黄线确认止损与只输一根止损。
- 使用固定入场和最终市场门控参数，重新运行包含多段牛熊、震荡和 post-selection 的全部窗口；策略继续默认关闭，研究结果如实披露。

## Impact
- Affected specs: `zhixing-module`
- Depends on active change: `add-zhixing-first-yellow-pullback`
- Affected code:
  - `src/mytrading/stoploss/`
  - `src/mytrading/strategies/`
  - `src/mytrading/backtest/first_yellow_pullback_dashboard_*`
  - `configs/strategies.json`
  - `scripts/research/`
  - `tests/`
