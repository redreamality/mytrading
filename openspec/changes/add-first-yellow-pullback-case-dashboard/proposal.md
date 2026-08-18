# Change: add-first-yellow-pullback-case-dashboard

## Why
现有 `trade_dashboard` 能展示单份回测的买卖点，但不能把黄线首回踩最终候选在全部研究窗口中的案例合并，也没有显式标记弱势锚点、首次触黄线、收回信号、止损生效、白线止盈武装和退出判断等关键动作。

## What Changes
- 新增黄线首回踩专用全案例仪表盘，将最终固定候选的 Dev、探索期验证、历史审计和 post-selection 报告合并到一个离线 HTML。
- 复用 `trade_dashboard` 的持仓周期分组和 K 线窗口语义，补充 ZXDQ 白线、ZXDKX 黄线、初始止损线与关键动作标记。
- 提供窗口、退出原因、盈亏和代码/日期筛选；选择任一案例时同步更新 K 线与动作时间线。
- 增加 HTML 行为测试和 Playwright/Edge e2e，验证筛选与案例切换确实更新可视化。

## Approval
用户于 2026-07-15 直接要求实现“所有案例单 HTML，并标记每个关键动作”，视为本变更的实现授权。

## Impact
- Affected specs: `zhixing-module`
- Affected code:
  - `src/mytrading/backtest/`
  - `scripts/research/`
  - `tests/`
  - `artifacts/backtest/`
