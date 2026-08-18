# 选股策略

可用策略：`bbi_kdj`, `bbi_kdj_line_lifecycle`, `bbi_short_long`, `inst_accumulation`, `super_b1`

`peak_kdj`、`breakout_volume` 已降级为辅助确认/排序因子。`big_bullish` 仍默认关闭，但当前证据更支持把它当独立研究入口评估；past-lookback / watchlist confirmation 叠到主策略上的样本过少，不作为推荐用法。

另有一组默认关闭的知行蓝色层因子驱动策略：`zhixing_b2`, `zhixing_b2_parallel`, `zhixing_b2_eager_move`, `zhixing_b2_eager_double30`, `zhixing_b2_eager_active_market`, `zhixing_b2_eager_double30_active`, `zhixing_b2_quality_suite`, `zhixing_b3_basic`, `zhixing_pull_ticket`, `zhixing_first_yellow_pullback`, `zhixing_brick_turn`。

生产红色层择时使用 `data/active_market_value/0amv_daily.csv` 重建的 0AMV regime gate。`bbi_kdj_line_lifecycle` 默认开启该 gate，其他策略仍可通过顶层 `red_layer_gate` 开启新开仓限制。`zhixing_b2_eager_active_market` 等旧 active 变体仍保留为全市场成交额聚合的研究对照，不作为生产红色层口径。

所有通过策略注册表或配置工厂运行的买入候选，都统一要求信号日 `ZXDQ` 白线高于 `ZXDKX` 黄线，且收盘价高于黄线。该门槛覆盖逐票选股、预计算回测和日终候选；默认关闭的研究策略被显式运行时也不能绕过。历史不足 114 根、无法形成黄线时按不满足处理。该个股趋势门槛与 0AMV 市场红色层相互独立：先过滤个股黄白线，再由已配置的 0AMV gate 决定是否允许新开仓。

## 策略一览

### 1. BBI-KDJ (少妇战法)

稳定版少妇战法在全局黄白线门槛之上，只做 BBI 平/向上的 B1 回踩，`KDJ.J <= 13` 是硬门槛，价格必须贴近 BBI 且到前高的盈亏比达标。`DIF > 0` 不再决定入场，只作为评分和解释参考。线生命周期版用于当前选股：保留当日 B1 形态、KDJ 与贴近 BBI，不再用 60 日价格范围、长窗口 BBI 上行或 60 日前高盈亏比限制入场，并使用白线/黄线生命周期防线管理持仓。

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `j_threshold` | 13 | J 值硬门槛 |
| `bbi_min_window` | 20 | BBI 上升检测最小窗口 |
| `max_window` | 60 | 历史数据窗口 |
| `price_range_pct` | 0.5 | 价格波动范围限制 (50%) |
| `bbi_q_threshold` | 0.1 | BBI 差分分位数阈值 |
| `j_q_threshold` | 0.10 | J 值历史分位，仅作辅助解释 |
| `bbi_near_pct` | 0.03 | 收盘价距离 BBI 的最大偏离 |
| `stop_buffer_pct` | 0.015 | 历史兼容参数；稳定版实际硬止损用买入执行日低点下方约 4-5 个价位 |
| `min_reward_risk` | 3.0 | 到前高空间 / 止损风险的最低比值 |
| `bbi_flat_tolerance_pct` | 0.003 | 判定 BBI 走平的单日容忍幅度 |
| `profit_bbi_distance_pct` | 0.05 | 触发高位减仓的 BBI 乖离 |
| `profit_j_threshold` | 80.0 | 触发高位减仓的 J 值阈值 |
| `s1_lookback_days` | 5 | 选股日前 N 个交易日内出现 S1 则过滤 |

`bbi_kdj_line_lifecycle` 与稳定版共享大部分参数，但 `max_window`、`price_range_pct`、`min_reward_risk`、`target_lookback` 在该线生命周期版中只保留为诊断与排序参考，不再决定是否入选。

### 1.1 黄线首回踩（研究候选，默认关闭）

`zhixing_first_yellow_pullback` 只使用黄白线定义个股入场：最近 120 日存在白线不高于黄线的弱势锚点，随后白线连续高于黄线至少 20 日，股价第一次触碰黄线并重新收回。60 日价格区间、贴近 BBI、BBI 平/上和 BBI 前高盈亏比均不参与过滤。

该策略默认关闭。研究候选只在 0AMV 单日上涨超过 5.5% 后进入 bull 状态，并在单日下跌超过 1.5% 后切 bear 阻断新开仓。退出先检查实际买入 K 线低点下方 0.05 元的“只输一根”收盘止损；若未触发，首次收盘跌破黄线只观察，连续第二根收盘仍低于黄线则止损；不启用放飞减仓；持仓曾盈利至少 3% 且站上白线后，首次收盘跌破白线全退。

加入黄线二次收盘止损后的 9 窗口复测中，Dev Sharpe 为 `0.28/2.15`；2020 牛市从 `0.19` 改善到 `0.80`，但 2022 熊市从 `0.03` 降到 `-3.21`，2026YTD 从 `0.07` 降到 `-0.16`。窗口 Sharpe 中位数为 `0.00`、最差为 `-3.21`，且现有窗口均已查看，不再存在未使用的独立留出集。因此策略仍未达到启用门槛，也不应描述为稳健 sleeve。完整实验、逐笔交易和复现命令见 `openspec/changes/add-zhixing-first-yellow-pullback/research.md`。

全部 106 个持仓周期可在 `artifacts/backtest/first_yellow_pullback_all_cases/dashboard.html` 中集中复盘；每个案例标记弱势锚点、首次触黄线、收回信号、买入与止损生效、收盘跌破黄线观察、白线止盈武装、退出判断和卖出。

### 2. Peak-KDJ (填坑战法，辅助因子)

检测历史价格峰值，当前价格回归到旧峰附近（填坑），同时 KDJ 超卖。该信号默认不再单独进入每日候选池，而是以 `fill_pit_retest` 因子形式保留，用于辅助确认、解释和 B1 类策略的轻量排序加分。

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `j_threshold` | -5 | J 值绝对阈值 |
| `max_window` | 90 | 历史数据窗口 |
| `fluc_threshold` | 0.03 | 波动阈值 |
| `gap_threshold` | 0.02 | 价格回归间隙阈值 |
| `j_q_threshold` | 0.10 | J 值分位数阈值 |

### 3. BBI-Short-Long (补票战法)

BBI 上升趋势 + 短期/长期 RSV 满足特定条件 + DIF > 0。

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `n_short` | 3 | 短期 RSV 周期 |
| `n_long` | 21 | 长期 RSV 周期 |
| `m` | 3 | RSV 检测窗口 |
| `bbi_min_window` | 90 | BBI 上升检测最小窗口 |
| `max_window` | 150 | 历史数据窗口 |

### 4. Breakout-Volume (TePu战法，辅助确认)

放量突破（成交量显著放大）+ 价格突破近期高点 + KDJ + DIF > 0。

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `j_threshold` | 0.0 | J 值阈值 |
| `up_threshold` | 3.0 | 涨幅阈值 (%) |
| `volume_threshold` | 0.667 | 成交量放大倍数 |
| `offset` | 15 | 突破检测偏移天数 |
| `max_window` | 120 | 历史数据窗口 |
| `price_range_pct` | 10.0 | 价格波动范围限制 (%) |

### 5. Big-Bullish (暴力K战法，研究策略)

出现底部长阳线（涨幅超阈值）+ 成交量放大 + 上影线较短 + BBI/白线附近 + B1 预条件。配置默认使用 `signal_close`：暴力K信号日作为可买入信号，并搭配默认止损/黄色层退出。`hold_low_2d` 仍保留为研究变体：信号后等待 2 个交易日，期间低点不跌破信号日低点的 98%，更适合配较长持有窗口验证右尾。

当前回测结论：`signal_close + all_default` 是稳健默认口径，2020-2024 五年全正，平均年收益 `4.23%`、最大回撤 `7.14%`。右尾研究口径是 `hold_low_2d + time_60d + cap3_size20 + amount50m_turnover1pct`，五年全正、平均年收益 `11.98%`，但最大回撤仍有 `23.81%`，不适合作为默认启用策略。防守折中口径是 `hold_low_2d + lifecycle_60d + cap3_size20 + avg_amount_50m`，平均年收益 `5.35%`、最大回撤 `7.59%`。

资金配比研究口径：`stable50_right50` 平均年收益 `8.11%`、最大回撤 `13.94%`；`stable50_right30_def20` 平均年收益 `6.78%`、最大回撤 `8.79%`。这是研究层袖珍组合净值叠加，不等同于正式多策略同账户撮合。

统一证据入口：`artifacts/backtest/big_bullish_combined_summary/README.md`。

组合确认回测示例：

```bash
uv run python -m mytrading backtest \
    --strategy zhixing_b2_key_k \
    --confirm-signals big_bullish \
    --confirm-lookback-days 3 \
    --start 2025-01-01 \
    --end 2025-06-30
```

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `quality_profile` | audit | 质量档位，默认使用审计后的 B1/B2 条件 |
| `up_pct_threshold` | 0.05 | 涨幅阈值 (5%) |
| `upper_wick_pct_max` | 0.03 | 上影线最大比例 |
| `vol_lookback_n` | 20 | 成交量对比周期 |
| `vol_multiple` | 5.0 | 成交量放大倍数 |
| `require_bullish_close` | True | 要求阳线收盘 |
| `close_lt_zxdq_mult` | 1.1 | 收盘价与 BBI/白线比值 |
| `max_kdj_j` | 55.0 | 信号日 J 值上限 |
| `prev_j_max` | 13.0 | 前置 B1 区域 J 值上限 |
| `max_price_position` | 0.8 | 120 日价格位置上限 |
| `entry_confirm_days` | 0 | 暴力K后等待确认的交易日数；0 表示信号日直接确认 |
| `entry_low_buffer` | 0.98 | 确认期最低价不得跌破信号日低点的比例 |

### 6. Super-B1 (SuperB1战法)

盘整突破形态，结合 BBI-KDJ 策略条件，价格在一定范围内波动后突破。

`B1_params` 为必需参数，包含内部 BBI-KDJ 策略的配置。

### 7. Inst-Accumulation（中小机构建仓法）

周线过滤 + 日线 B1 触发 + 分级止损与放飞止盈。该策略当前默认关闭，适合单独指定策略名做回测或日终决策验证。

### 8. Zhixing Blue Factors（实验）

这组策略不是新的“单一知行模块策略”，而是基于因子库拼装出来的蓝色层入口，默认关闭：

- `zhixing_b2`：B2 确认阳线
- `zhixing_b2_parallel`：B2 平行重炮（研究候选；当前多窗口回测未通过，默认关闭）
- `zhixing_b2_eager_move`：横盘平台 + 红肥绿瘦 + B2 确认，用于验证“跃跃欲试”图形。
- `zhixing_b2_eager_double30`：在跃跃欲试上叠加双30建仓波质量筛，优先验证“健康建仓波才值得追 B2 确认”的假设。
- `zhixing_b2_eager_active_market`：在跃跃欲试上叠加全市场成交额聚合状态，用于研究对照，不等同于生产 0AMV gate。
- `zhixing_b2_eager_double30_active`：双30与全市场成交额聚合状态组合，偏防守研究候选。
- `zhixing_b2_quality_suite`：B2 确认后接受“跃跃欲试 + 双30”或“灾后重建”，用于验证多类 B2 教学图形的组合覆盖。
- `zhixing_b3_basic`：B3 基础版
- `zhixing_pull_ticket`：补票 / 单针下30
- `zhixing_first_yellow_pullback`：过去 120 个交易日内存在白线不高于黄线的弱势锚点，之后白线至少连续 20 日高于黄线；首次黄线回踩事件中，第一次收盘重新站上黄线时触发一次。同一段多头区间不重复触发。
- `zhixing_brick_turn`：砖型图四块绿后绿转红，要求强红砖、非锤子、量比不过热、距黄线不超过 10%，并由白黄线过滤；持仓按两日不涨、翻绿即走、四块红砖减仓和 6 日上限处理。

黄线首回踩的“金叉”不要求发生在前一日。生益科技 `600183` 的前复权日线在 2026-04-22 最后一次出现白线不高于黄线，之后连续 55 个交易日白线高于黄线；2026-07-13 首次触及并收在黄线下，2026-07-14 收回黄线，因此只在 7 月 14 日命中一次。该策略默认关闭，退出研究独立比较买入 K 线/信号 K 线止损锚点、一次放飞减仓和盈利后白线止盈，不启用其他黄色层规则。

Dev 退出矩阵已完成 8 个配置 × 2 个开发窗口。全部配置均为负 Sharpe、负收益；最佳 `buy_low_fly8_5_white1` 的 Sharpe 中位数为 `-0.67`、最差值为 `-0.80`、收益中位数为 `-1.92%`。因此没有配置进入 holdout/历史牛熊审计，策略继续保持默认关闭。完整开发结果位于 `artifacts/backtest/first_yellow_pullback_exit_research_v1/dev/research/`。

砖型图当前按日频可复现口径实现：红/绿砖使用相邻收盘价方向，绿转红当日必须为实体占全 K 线 2/3 以上的强阳，且下影线占比不得超过 25%。高开 4% 且量比 25 倍以上、缩量涨停、白线不在黄线上方、收盘价离黄线过远的信号会被过滤。

## 策略配置

策略参数和默认启用状态通过 `configs/strategies.json` 调整。

Python API 和自定义策略开发见 [开发文档](dev/api.md)。
