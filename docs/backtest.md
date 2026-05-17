# 回测系统

## 运行回测

```bash
uv run python -m mytrading backtest \
    --strategy bbi_kdj \
    --start 2024-01-01 \
    --end 2024-06-30
```

### 参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--strategy` | 策略名称（必需） | — |
| `--start` | 开始日期（必需） | — |
| `--end` | 结束日期（必需） | — |
| `--initial-capital` | 初始资金 | 100000 |
| `--max-positions` | 最大同时持仓数 | 5 |
| `--position-size` | 单只股票仓位比例 | 0.2 |
| `--holding-days` | 默认持仓天数 | 5 |
| `--stop-loss` | 止损比例，如 0.05 表示 5% | 不止损 |
| `--take-profit` | 止盈比例，如 0.10 表示 10% | 不止盈 |
| `--research-signal-mode` | 信号研究模式：不限制持仓数，不因现金不足跳过信号 | 关闭 |
| `--confirm-signals` | 辅助确认策略，逗号分隔，如 `big_bullish,breakout_volume` | 空 |
| `--confirm-lookback-days` | 确认信号向前查找的交易日数，0 表示同日确认 | 0 |
| `--output` | 输出目录 | artifacts/backtest |
| `--limit` | 限制股票数量（调试用） | 不限 |

## 辅助确认信号

`breakout_volume` 与 `big_bullish` 不作为默认独立策略使用；需要验证它们对主策略的过滤效果时，通过正式回测入口叠加：

```bash
uv run python -m mytrading backtest \
    --strategy zhixing_b2_key_k \
    --confirm-signals big_bullish \
    --confirm-lookback-days 3 \
    --start 2025-01-01 \
    --end 2025-06-30
```

报告会使用组合策略名，例如 `zhixing_b2_key_k_with_big_bullish`。

## 信号研究模式

自动优化策略参数时，优先使用：

```bash
uv run python -m mytrading backtest \
    --strategy bbi_kdj \
    --start 2024-01-01 \
    --end 2024-06-30 \
    --research-signal-mode
```

该模式会保留涨跌停、T+1 开盘成交、滑点、费用和退出逻辑，但放开组合容量约束：所有未持仓且可成交的信号都会买入，现金不足不会跳过。它用于研究“信号本身 + 持仓/退出逻辑”是否有效；正式组合表现仍应回到默认持仓数与资金约束下验证。

## 回测报告

运行完成后自动生成：

- **JSON 报告**：`artifacts/backtest/{strategy}_{start}_{end}.json`
- **HTML 报告**：`artifacts/backtest/{strategy}_{start}_{end}.html`，包含权益曲线图、交易明细表

## 回测指标

| 指标 | 说明 |
|------|------|
| 总收益率 | 回测期间的累计收益 |
| 年化收益率 | 按 252 交易日折算 |
| 胜率 | 盈利交易占比 |
| 最大回撤 | 权益曲线的最大回撤幅度 |
| 夏普比率 | 风险调整后收益 |
| 盈亏比 | 总盈利 / 总亏损 |
| 总交易次数 | 回测期间的交易笔数 |
| 平均持仓天数 | 每笔交易的平均持仓时间 |

## 交易规则

- **买入**：T 日策略选中，T+1 日持仓数未满、资金足够、非涨停时，以开盘价 + 滑点成交
- **卖出**：T 日触发止损/止盈/策略信号/持仓天数到期，T+1 日非跌停时，以开盘价 - 滑点成交
- **仓位**：单只股票买入金额 = 初始资金 × position_size
- **费用**：佣金（默认万三）+ 滑点（默认 0.1%）

Python API 和技术实现见 [开发文档](dev/api.md)。
