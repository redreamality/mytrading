# Python API

## 策略 API

### 获取和使用策略

```python
from mytrading.strategies import get_strategy, list_strategies, BBIKDJStrategy

# 查看所有可用策略
print(list_strategies())

# 获取策略实例（使用注册名）
strategy = get_strategy("bbi_kdj", j_threshold=-10)

# 或直接实例化
strategy = BBIKDJStrategy(j_threshold=-10)
```

### 自定义策略

```python
from mytrading.strategies import register, StrategyBase

@register("my_custom")
class MyCustomStrategy(StrategyBase):
    name = "my_custom"
    description = "我的自定义策略"

    def _validate_params(self) -> None:
        pass

    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        return True
```

核心方法：

| 方法 | 说明 |
|------|------|
| `select(date, data)` | 批量选股，返回选中的股票代码列表 |
| `select_single(hist)` | 单支股票选股，返回 bool |
| `precompute_signals(data, trading_days)` | 预计算所有信号（可选优化） |

### 策略配置加载

```python
from mytrading.config import load_strategy_config

config = load_strategy_config()
strategy = get_strategy("bbi_kdj", **config["bbi_kdj"]["params"])
```

---

## 回测 API

### 运行回测

```python
from mytrading.backtest import BacktestEngine, BacktestConfig
from mytrading.strategies import get_strategy

strategy = get_strategy("bbi_kdj")
config = BacktestConfig(
    initial_capital=100000,
    max_positions=5,
    position_size=0.2,
    commission_rate=0.0003,
    slippage=0.001,
    holding_days=5,
    stop_loss=0.05,
    take_profit=0.10,
)

engine = BacktestEngine(config)
data = {"000001": df_000001, "000002": df_000002}
result = engine.run(strategy, data, "2024-01-01", "2024-06-30")

print(f"总收益率: {result.metrics.total_return:.2%}")
```

### 回测结果

```python
result.strategy_name   # 策略名称
result.trades          # 交易记录列表
result.equity_curve    # 权益曲线 [(date, value), ...]
result.metrics         # BacktestMetrics 对象
```

### 指标计算函数

```python
from mytrading.backtest import (
    calculate_total_return,
    calculate_annualized_return,
    calculate_win_rate,
    calculate_max_drawdown,
    calculate_sharpe_ratio,
    calculate_profit_factor,
    compute_metrics,
)
```

### 报告生成

```python
from mytrading.backtest import generate_json_report, generate_html_report

generate_json_report(metrics=result.metrics, strategy_name="bbi_kdj",
    start_date="2024-01-01", end_date="2024-06-30",
    trades=[t.to_dict() for t in result.trades], output_path="report.json")
```

### 信号预计算优化

策略可实现 `precompute_signals(data, trading_days)` 方法，一次性计算所有信号表，回测时查表替代逐日 `select()` 调用。`BBIKDJStrategy` 已实现此优化。

---

## 指标 API

```python
from mytrading.indicators import (
    compute_rsv,           # RSV: compute_rsv(df, n=9) → Series
    compute_kdj,           # KDJ: compute_kdj(df, n=9) → DataFrame (K, D, J)
    validate_kdj_oversold, # 超卖判断
    compute_bbi,           # BBI: compute_bbi(df) → Series
    bbi_deriv_uptrend,     # BBI 上升趋势判断
    compute_rsi,           # RSI: compute_rsi(df, n=14) → Series
    compute_dif,           # DIF: compute_dif(df) → Series
    compute_macd,          # MACD: compute_macd(df) → DataFrame (DIF, DEA, MACD)
    find_peaks_in_df,      # 峰值检测
    compute_zx_lines,      # 知行线: -> tuple[Series, Series] (ZXDQ, ZXDKX)
)
```

`compute_zx_lines(df)` 当前仓内口径：
- `ZXDQ`（白线）= `EMA(EMA(Close, 10), 10)`
- `ZXDKX`（黄线）= `(MA14 + MA28 + MA57 + MA114) / 4`

## 因子 API

```python
from mytrading.factors import (
    build_market_regime_input,
    build_zhixing_line_snapshot,
    build_b1_setup_snapshot,
    build_b2_confirmation_snapshot,
    build_b3_basic_snapshot,
    build_pull_ticket_snapshot,
    build_brick_turn_snapshot,
    evaluate_no_rise,
    evaluate_profit_turn_loss,
)
```

这些因子用于给后续策略组合、日终决策与回测复用知行模块的红/蓝/黄三层能力。

KDJ 实现说明：使用 `scipy.signal.lfilter` IIR 滤波器向量化 EMA 递推，初始值设为 150 使首项输出 50，避免 Python 循环。

---

## 运维脚本

- 历史文件迁移：`python scripts/backtest/migrate_backtest_results.py`
