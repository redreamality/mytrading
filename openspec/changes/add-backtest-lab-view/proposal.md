# Change: Add the backtest laboratory view

## Why

mytrading 已经产出策略回测 JSON、HTML、实验矩阵和统一窗口 CSV，但这些证据仍需手工浏览文件目录，难以比较策略表现、识别产物是否早于当前目标交易日。

## What Changes

- 在现有只读研究 cockpit 中增加“回测实验室”导航页和稳定的回测 API。
- 扫描 `artifacts/backtest` 根目录的 JSON/HTML 配对报告、实验矩阵 `summary.json` 和统一窗口表。
- 展示收益、回撤、夏普、交易数、胜率、盈亏比、报告日期与 stale 状态，并提供受限的 HTML 报告入口。
- 保持读取边界：不启动回测、不修改市场数据、不把历史回测当作当前持仓或交易信号。

## Impact

- Affected specs: `backtest-lab-view`（新增）。
- Affected code: `workbench/app/src/server/`、`workbench/app/src/contracts/`、`workbench/app/src/ui/`、`workbench/app/tests/`。
- Existing Python strategies and generated research artifacts remain unchanged.
