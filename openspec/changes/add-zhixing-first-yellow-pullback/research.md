# Research: Zhixing First Yellow Pullback

## 结论

`zhixing_first_yellow_pullback` 未达到启用标准。保留实现与研究产物、默认关闭；既不晋级主策略，也不应描述为已验证可用的低频 sleeve。

固定候选配置：

- 个股入场只使用黄白线：120 日弱势锚点、白线上黄线至少 20 日、首次触碰黄线并收回
- 不要求 60 日价格区间、贴近 BBI、BBI 平/上、BBI 前高盈亏比
- 0AMV 红层：单日上涨超过 5.5% 才切 bull，单日下跌超过 1.5% 切 bear；bear 阻断新开仓
- 初始止损：下一交易日实际买入 K 线低点下方 0.05 元，收盘确认
- 放飞：关闭；实验显示部分减仓削弱精选强市信号右尾
- 白线止盈：持仓曾盈利至少 3% 且站上白线后，首次收盘跌破白线全退
- 候选排序：保留 duration profile；其他黄白线质量排序未改善最终候选

## 评估口径

- 信号日收盘确认，下一交易日开盘买入；退出决策下一交易日开盘成交
- 保留滑点、费用、涨跌停限制和固定仓位口径
- 退出初筛使用全信号低名义仓位、零无风险利率日 Sharpe
- 正式验证使用 80,000 初始资金、5 仓、每仓 20%，引擎原生 3% 无风险利率 Sharpe
- 每个窗口输出完整参数、净值、逐笔交易、退出原因和指标
- 2025H2 曾在早期 regime 探索中被提前查看，已降级为探索期验证；最终参数固定后只对此前未使用的 2019 窗口做一次 post-selection 审计，之后不再调参

## 退出消融

无 gate、全信号 Dev1/Dev2 结果表明：

| 退出 | Sharpe 中位 | Sharpe 最差 | 收益中位 | 最大回撤 |
| --- | ---: | ---: | ---: | ---: |
| 只输一根，无白线/放飞 | -1.34 | -1.91 | -7.21% | 21.74% |
| 白线止盈，无放飞 | -0.79 | -0.93 | -2.77% | 11.30% |
| 收盘止损 + 5%/3% 放飞 + 白线 | -0.69 | -0.79 | -2.15% | 9.38% |
| 盘中止损 + 8%/5% 放飞 + 白线 | -0.67 | -0.80 | -1.92% | 7.64% |

正式 5 仓且加严格红层后，白线-only 比放飞更稳：

- 白线-only Dev1/Dev2 Sharpe `-0.30 / 1.89`
- 5%/3% 放飞 Dev1/Dev2 Sharpe `-0.65 / 2.17`
- 8%/5% 放飞 Dev1/Dev2 Sharpe `-0.95 / 2.09`

## 黄白线质量消融

以下硬过滤均未形成跨窗口稳健提升：

- 首次触碰后 1 日内收回
- 跌破黄线不超过 3%
- 黄线 5 日不下降
- 白线上黄线成熟期提高到 40 日

40 日成熟组合 Dev1/Dev2 Sharpe `-1.31 / -1.72`，证明“持续越久越好”不能作为硬门槛。

候选排序比较中，reclaim/balanced 只把 bull5 Dev1 从 `-0.30` 改到 `-0.22`，仍未转正；在最终 bull5.5 信号子集上，duration 保留了更高 Dev2 Sharpe。

## 红层与最终候选

默认 0AMV `+4%/-2.3%` gate 将 Dev1/Dev2 Sharpe从 `-1.30/1.98` 改为 `-0.50/2.27`，证明市场状态是主要杠杆。

最终 `+5.5%/-1.5%` 候选的正式窗口结果：

| 窗口 | 市场 | Sharpe | 收益 | 最大回撤 | 交易数 |
| --- | --- | ---: | ---: | ---: | ---: |
| Dev1 2024-01~08 | 震荡修复 | 0.62 | 5.76% | 8.37% | 14 |
| Dev2 2024-09~2025-04 | 快速牛市与震荡 | 2.18 | 44.22% | 12.69% | 15 |
| Validation 2025H2 | 探索期验证（非独立） | 0.00 | 0.00% | 0.00% | 0 |
| Audit 2020-04~2021-02 | 牛市 | 0.19 | 4.12% | 8.91% | 20 |
| Audit 2021-03~2022-04 | 熊市 | 1.21 | 13.24% | 3.88% | 10 |
| Audit 2022-05~10 | 熊市与反弹 | 0.03 | 1.48% | 2.40% | 2 |
| Audit 2023 | 震荡偏弱 | 0.00 | 0.00% | 0.00% | 0 |
| Audit 2026YTD | 近期样本 | 0.07 | 1.50% | 8.79% | 24 |
| Post-selection 2019 | 未用于调参的反弹与震荡 | -0.03 | 2.26% | 11.45% | 13 |

审阅发现 `regime_threshold_v1` 曾在 Dev 候选仍为负时运行 validation，因此 2025H2 不再被称为独立 holdout。固定参数后，2019 post-selection 一次性审计共 13 笔，胜率 69.23%、盈亏比 1.38、收益为正，但 Sharpe `-0.03` 且回撤 11.45%。合并既有窗口共 98 笔后，证据仍不满足“整体效果好、Sharpe 高”的启用门槛，因此停止继续调参并保持默认关闭。

## 透明产物

- 退出全信号矩阵：`artifacts/backtest/first_yellow_pullback_exit_research_v1/dev/research/`
- 退出正式容量矩阵：`artifacts/backtest/first_yellow_pullback_exit_research_v1/dev/portfolio/`
- 黄白线质量矩阵：`artifacts/backtest/first_yellow_pullback_entry_research_v1/dev/portfolio/`
- 红层阈值矩阵：`artifacts/backtest/first_yellow_pullback_regime_threshold_v1/`
- gated 退出矩阵：`artifacts/backtest/first_yellow_pullback_gated_exit_v1/`
- 白线武装矩阵：`artifacts/backtest/first_yellow_pullback_white_activation_v1/`
- 止损缓冲矩阵：`artifacts/backtest/first_yellow_pullback_stop_buffer_v1/`
- 最终 bull 阈值 Dev/Validation：`artifacts/backtest/first_yellow_pullback_bull_interpolation_v1/`
- 旧 validation 独立性更正：`artifacts/backtest/first_yellow_pullback_bull_interpolation_v1/AUDIT_NOTE.md`
- 固定参数 post-selection 2019：`artifacts/backtest/first_yellow_pullback_postselection_v1/`
- 98 个持仓周期关键动作单页复盘：`artifacts/backtest/first_yellow_pullback_all_cases/dashboard.html`

## 复现命令

```powershell
uv run python scripts/research/run_first_yellow_pullback_exit_matrix.py --stage dev
uv run python scripts/research/run_first_yellow_pullback_entry_matrix.py --stage dev --mode portfolio
uv run python scripts/research/run_first_yellow_pullback_regime_matrix.py --stage dev --profiles bull550_bear15_white1
uv run python scripts/research/run_first_yellow_pullback_regime_matrix.py --stage validation --profiles bull550_bear15_white1
uv run python scripts/research/run_first_yellow_pullback_regime_matrix.py --stage postselection --profiles bull550_bear15_white1 --output artifacts/backtest/first_yellow_pullback_postselection_v1
uv run python scripts/research/render_first_yellow_pullback_all_cases_dashboard.py
```
