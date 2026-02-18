# 选股策略

`mytrading.strategies` 模块提供多种股票选股策略实现。

## 快速开始

```python
from mytrading.strategies import (
    get_strategy,
    list_strategies,
    BBIKDJStrategy,
)

# 查看所有可用策略
print(list_strategies())
# ['bbi_kdj', 'peak_kdj', 'bbi_short_long', 'breakout_volume', 'big_bullish', 'super_b1']

# 获取策略实例
strategy = get_strategy("bbi_kdj")

# 或直接实例化
strategy = BBIKDJStrategy(j_threshold=-10)
```

## 策略基类

所有策略继承自 `StrategyBase`：

```python
from mytrading.strategies import StrategyBase

class MyStrategy(StrategyBase):
    name = "my_strategy"
    description = "我的自定义策略"

    def _validate_params(self) -> None:
        # 验证参数
        pass

    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        # 选股逻辑
        return True
```

### 核心方法

| 方法 | 说明 |
|------|------|
| `select(date, data)` | 批量选股，返回选中的股票代码列表 |
| `select_single(hist)` | 单支股票选股，返回 bool |
| `precompute_signals(data, trading_days)` | 预计算所有信号（可选优化），返回 `dict[code, list[date]]` 或 `None` |

---

## 策略详解

### 1. BBI-KDJ 策略 (少妇战法)

**策略名：** `bbi_kdj`

**核心逻辑：**
- BBI 导数上升（整体趋势向上）
- KDJ 超卖（J 值低于阈值或分位数）
- DIF > 0（MACD 多头）

```python
strategy = get_strategy("bbi_kdj",
    j_threshold=-5,
    bbi_min_window=20,
    max_window=60,
    price_range_pct=0.5,
    bbi_q_threshold=0.1,
    j_q_threshold=0.10,
)
```

**参数说明：**
| 参数 | 默认值 | 说明 |
|------|--------|------|
| `j_threshold` | -5 | J 值绝对阈值 |
| `bbi_min_window` | 20 | BBI 上升检测最小窗口 |
| `max_window` | 60 | 历史数据窗口 |
| `price_range_pct` | 0.5 | 价格波动范围限制 (50%) |
| `bbi_q_threshold` | 0.1 | BBI 差分分位数阈值 |
| `j_q_threshold` | 0.10 | J 值分位数阈值 |

---

### 2. Peak-KDJ 策略 (填坑战法)

**策略名：** `peak_kdj`

**核心逻辑：**
- 检测历史价格峰值
- 当前价格回归到峰值附近（填坑）
- KDJ 超卖

```python
strategy = get_strategy("peak_kdj",
    j_threshold=-5,
    max_window=90,
    fluc_threshold=0.03,
    gap_threshold=0.02,
    j_q_threshold=0.10,
)
```

**参数说明：**
| 参数 | 默认值 | 说明 |
|------|--------|------|
| `j_threshold` | -5 | J 值绝对阈值 |
| `max_window` | 90 | 历史数据窗口 |
| `fluc_threshold` | 0.03 | 波动阈值 |
| `gap_threshold` | 0.02 | 价格回归间隙阈值 |
| `j_q_threshold` | 0.10 | J 值分位数阈值 |

---

### 3. BBI-Short-Long 策略 (补票战法)

**策略名：** `bbi_short_long`

**核心逻辑：**
- BBI 上升趋势
- 短期 RSV 和长期 RSV 满足特定条件
- DIF > 0

```python
strategy = get_strategy("bbi_short_long",
    n_short=3,
    n_long=21,
    m=3,
    bbi_min_window=90,
    max_window=150,
    bbi_q_threshold=0.05,
    rsv_long_start_end_threshold=90.0,
    rsv_short_start_end_threshold=90.0,
    rsv_short_low_threshold=25.0,
    rsv_long_min_threshold=70.0,
)
```

**参数说明：**
| 参数 | 默认值 | 说明 |
|------|--------|------|
| `n_short` | 3 | 短期 RSV 周期 |
| `n_long` | 21 | 长期 RSV 周期 |
| `m` | 3 | RSV 检测窗口 |
| `bbi_min_window` | 90 | BBI 上升检测最小窗口 |
| `max_window` | 150 | 历史数据窗口 |

---

### 4. Breakout-Volume 策略 (TePu战法)

**策略名：** `breakout_volume`

**核心逻辑：**
- 放量突破（成交量显著放大）
- 价格突破近期高点
- KDJ 条件
- DIF > 0

```python
strategy = get_strategy("breakout_volume",
    j_threshold=0.0,
    up_threshold=3.0,
    volume_threshold=0.667,
    offset=15,
    max_window=120,
    price_range_pct=10.0,
    j_q_threshold=0.10,
)
```

**参数说明：**
| 参数 | 默认值 | 说明 |
|------|--------|------|
| `j_threshold` | 0.0 | J 值阈值 |
| `up_threshold` | 3.0 | 涨幅阈值 (%) |
| `volume_threshold` | 0.667 | 成交量放大倍数 |
| `offset` | 15 | 突破检测偏移天数 |
| `max_window` | 120 | 历史数据窗口 |
| `price_range_pct` | 10.0 | 价格波动范围限制 (%) |

---

### 5. Big-Bullish 策略 (暴力K战法)

**策略名：** `big_bullish`

**核心逻辑：**
- 出现长阳线（涨幅超过阈值）
- 成交量放大
- 上影线较短
- 收盘价低于知行短期线

```python
strategy = get_strategy("big_bullish",
    up_pct_threshold=0.04,
    upper_wick_pct_max=0.5,
    vol_lookback_n=20,
    vol_multiple=1.5,
    require_bullish_close=True,
    ignore_zero_volume=True,
    close_lt_zxdq_mult=1.0,
)
```

**参数说明：**
| 参数 | 默认值 | 说明 |
|------|--------|------|
| `up_pct_threshold` | 0.04 | 涨幅阈值 (4%) |
| `upper_wick_pct_max` | 0.5 | 上影线最大比例 |
| `vol_lookback_n` | 20 | 成交量对比周期 |
| `vol_multiple` | 1.5 | 成交量放大倍数 |
| `require_bullish_close` | True | 要求阳线收盘 |
| `close_lt_zxdq_mult` | 1.0 | 收盘价与知行线比值 |

---

### 6. Super-B1 策略 (SuperB1战法)

**策略名：** `super_b1`

**核心逻辑：**
- 盘整突破形态
- 结合 BBI-KDJ 策略条件
- 价格在一定范围内波动后突破

```python
strategy = get_strategy("super_b1",
    lookback_n=60,
    close_vol_pct=0.05,
    price_drop_pct=0.03,
    j_threshold=-5,
    j_q_threshold=0.10,
    B1_params={
        "j_threshold": -5,
        "bbi_min_window": 90,
        "max_window": 90,
        "price_range_pct": 100.0,
        "bbi_q_threshold": 0.05,
        "j_q_threshold": 0.10,
    },
)
```

**注意：** `B1_params` 是必需参数，包含内部 BBI-KDJ 策略的配置。

---

## 策略注册

自定义策略可以通过装饰器注册：

```python
from mytrading.strategies import register, StrategyBase

@register("my_custom")
class MyCustomStrategy(StrategyBase):
    name = "my_custom"
    description = "我的自定义策略"

    def _validate_params(self) -> None:
        pass

    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        # 实现选股逻辑
        return True

# 使用
strategy = get_strategy("my_custom")
```

---

## 配置文件

策略参数可以通过 `configs/strategies.json` 配置：

```json
{
  "bbi_kdj": {
    "enabled": true,
    "description": "少妇战法",
    "params": {
      "j_threshold": -5,
      "bbi_min_window": 20,
      "max_window": 60,
      "price_range_pct": 0.5,
      "bbi_q_threshold": 0.1,
      "j_q_threshold": 0.1
    }
  }
}
```

加载配置：

```python
from mytrading.config import load_strategy_config

config = load_strategy_config()
strategy = get_strategy("bbi_kdj", **config["bbi_kdj"]["params"])
```

---

## Web 策略配置页面

Web 界面提供策略配置页面（`/strategy-config`），以卡片形式展示所有策略：

- 每张卡片显示策略名称、描述、启用/禁用状态和参数预览
- 启用/禁用开关可操作，通过 `PUT /api/strategies/{name}` 保存状态
- 展开编辑面板后，根据策略 schema 动态渲染参数表单控件（int→数字输入、float→数字输入、bool→开关）
- 修改参数后点击保存，通过 `PUT /api/strategies/{name}` 合并更新 `configs/strategies.json`（仅覆盖传入的 key，保留未修改参数）
- 嵌套 dict 类型参数（如 `super_b1` 的 `B1_params`）不在预览和编辑中展示

---

## 策略参数 Schema API

`GET /api/strategies/{name}/schema` 返回策略参数的 schema 定义，用于前端动态渲染参数控件。

参数类型从 `configs/strategies.json` 中的实际值自动推断：
- `int` 值 → `type="int"`, `step=1`
- `float` 值 → `type="float"`, `step=0.01`（小值）或 `0.1`（大值）
- `bool` 值 → `type="bool"`
- `dict` 等复杂类型 → 跳过（不在 schema 中返回）

示例响应：
```json
{
  "name": "bbi_kdj",
  "description": "少妇战法：BBI导数上升 + KDJ超卖 + DIF>0",
  "params": [
    {"name": "j_threshold", "type": "float", "default": -5, "step": 0.1},
    {"name": "bbi_min_window", "type": "int", "default": 20, "step": 1},
    {"name": "max_window", "type": "int", "default": 60, "step": 1},
    {"name": "price_range_pct", "type": "float", "default": 0.5, "step": 0.1},
    {"name": "bbi_q_threshold", "type": "float", "default": 0.1, "step": 0.01},
    {"name": "j_q_threshold", "type": "float", "default": 0.1, "step": 0.01}
  ]
}
```
