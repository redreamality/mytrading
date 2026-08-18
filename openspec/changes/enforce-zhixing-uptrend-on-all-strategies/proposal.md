# Change: enforce-zhixing-uptrend-on-all-strategies

## Why
当前只有部分知行策略在自身实现中检查“白线高于黄线且收盘高于黄线”。其他已启用策略仍能向统一选股结果输出不满足黄白线趋势的候选，导致同一份生产候选池存在两套入场前提。

`bbi_kdj_line_lifecycle` 还继承了只保留 80 根 K 线的历史窗口，而黄线需要 114 根数据；逐票选股因此可能把黄线算成空值，和使用完整历史的预计算/回测路径不一致。

## What Changes
- **BREAKING**：所有注册策略产生的买入候选统一增加知行趋势门槛：`ZXDQ 白线 > ZXDKX 黄线` 且 `收盘价 > ZXDKX 黄线`。
- 门槛覆盖逐票选股、单票判断、预计算/回测和日终候选使用的策略实例，不为研究策略保留运行时绕过开关。
- 数据不足以计算 114 日黄线时按不满足处理。
- 复用统一策略包装层执行门槛，不在每个策略类中复制判断。
- 修复 `bbi_kdj_line_lifecycle` 的历史截断，保证原始 OHLCV 输入下逐票与预计算结果一致。
- 在因子快照和命中项中保留黄白线门槛结果，便于候选复盘。

## Impact
- Affected specs: `zhixing-module`
- Depends on active change: `add-zhixing-module-strategy`
- Affected code:
  - `src/mytrading/strategies/`
  - `src/mytrading/config.py`
  - `src/mytrading/cli/`
  - `src/mytrading/backtest/`
  - `tests/`
  - `docs/strategies.md`
