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
    compute_dif,           # DIF: compute_dif(df) → Series
    compute_macd,          # MACD: compute_macd(df) → DataFrame (DIF, DEA, MACD)
    find_peaks_in_df,      # 峰值检测
    compute_zx_lines,      # 知行线: → DataFrame (ZXDQ, ZXCQ)
)
```

KDJ 实现说明：使用 `scipy.signal.lfilter` IIR 滤波器向量化 EMA 递推，初始值设为 150 使首项输出 50，避免 Python 循环。

---

## Web API

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/backtest/run` | POST | 提交回测任务，返回 task_id |
| `/api/backtest/status/{task_id}` | GET | SSE 实时推送任务状态 |
| `/api/backtest/history` | GET | 回测历史记录列表 |
| `/api/backtest/{result_id}/result` | GET | 回测结果详情 |
| `/api/backtest/{result_id}` | DELETE | 删除回测记录 |
| `/api/backtest/compare` | POST | 多结果对比 |
| `/api/strategies/{name}/schema` | GET | 策略参数 schema |
| `PUT /api/strategies/{name}` | PUT | 更新策略配置 |

### 策略参数 Schema

`GET /api/strategies/{name}/schema` 返回参数定义，类型从 `configs/strategies.json` 自动推断：

```json
{
  "name": "bbi_kdj",
  "params": [
    {"name": "j_threshold", "type": "float", "default": -5, "step": 0.1},
    {"name": "max_window", "type": "int", "default": 60, "step": 1}
  ]
}
```

### 容错

- 权益曲线/回撤图在数据缺失时显示占位提示
- 日期格式兼容新旧两种：`start_date`/`end_date` 和 `period.start`/`period.end`
- 回测前检查数据目录，无数据返回 HTTP 422
- SSE 推送中文错误信息
- task_id 持久化到 localStorage，页面刷新后恢复
- 历史文件迁移：`python scripts/migrate_backtest_results.py`
