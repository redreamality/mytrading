# Change: refactor-peak-kdj-to-factor

## Why
`peak_kdj` 每日候选数量过多，表现更像宽筛信号池而不是可直接执行的买入策略。继续作为默认独立策略会稀释日终候选质量，并让排序依赖通用盈亏比而不是策略自身质量。

## What Changes
- 将 `peak_kdj` 默认从每日启用策略中移除，保留注册策略用于研究和辅助确认。
- 把填坑战法逻辑下沉为结构化 `fill_pit_retest` 因子，暴露命中状态、峰值、回踩深度、KDJ 与评分。
- 让 B1/少妇类策略在候选排序中获得小权重填坑加分，但不把填坑作为硬过滤。
- 更新策略文档与 focused 测试。

## Impact
- Affected specs: strategy-signals
- Affected code: `configs/strategies.json`, `src/mytrading/factors/`, `src/mytrading/strategies/`
- Affected tests: factor tests, strategy config tests
