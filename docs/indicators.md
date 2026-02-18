# 技术指标库

`mytrading.indicators` 模块提供股票技术分析所需的各类指标计算函数。

## 快速开始

```python
from mytrading.indicators import (
    compute_kdj,
    compute_bbi,
    compute_macd,
    compute_rsv,
    find_peaks_in_df,
    compute_zx_lines,
)
```

## 指标列表

### RSV (未成熟随机值)

```python
from mytrading.indicators import compute_rsv

rsv = compute_rsv(df, n=9)
```

**参数：**
- `df`: 包含 `high`, `low`, `close` 列的 DataFrame
- `n`: 计算周期，默认 9

**返回：** RSV 序列 (0-100)

**公式：**
```
RSV = (Close - Low_n) / (High_n - Low_n) × 100
```

---

### KDJ (随机指标)

```python
from mytrading.indicators import compute_kdj, validate_kdj_oversold

# 计算 KDJ
result = compute_kdj(df, n=9)
# result 包含 K, D, J 三列

# 验证超卖条件
is_oversold = validate_kdj_oversold(
    kdj=result,
    j_threshold=-5,      # J 值绝对阈值
    j_q_threshold=0.10,  # J 值分位数阈值
    max_window=90,       # 历史窗口
)
```

**参数：**
- `df`: 包含 `high`, `low`, `close` 列的 DataFrame
- `n`: RSV 计算周期，默认 9

**返回：** 原始 DataFrame 加上 K, D, J 三列

**公式：**
```
K(t) = 2/3 × K(t-1) + 1/3 × RSV(t)，K(0) = 50
D(t) = 2/3 × D(t-1) + 1/3 × K(t)，D(0) = 50
J(t) = 3K - 2D
```

**实现说明：** 使用 `scipy.signal.lfilter` IIR 滤波器向量化实现 EMA 递推，
将初始值 x[0] 设为 150 使得首项输出 (1/3)×150 = 50，避免 Python for 循环，性能显著提升。

---

### BBI (多空指标)

```python
from mytrading.indicators import compute_bbi, bbi_deriv_uptrend

# 计算 BBI
bbi = compute_bbi(df)

# 判断 BBI 上升趋势
is_uptrend = bbi_deriv_uptrend(
    bbi,
    min_window=90,      # 最小检测窗口
    max_window=120,     # 最大检测窗口
    q_threshold=0.05,   # 允许下降的比例
)
```

**参数：**
- `df`: 包含 `close` 列的 DataFrame

**返回：** BBI 序列

**公式：**
```
BBI = (MA3 + MA6 + MA12 + MA24) / 4
```

**上升趋势判断：**
- 在指定窗口内，BBI 归一化后的一阶差分的 q_threshold 分位数 >= 0

---

### MACD (趋势指标)

```python
from mytrading.indicators import compute_dif, compute_macd

# 仅计算 DIF
dif = compute_dif(df)

# 计算完整 MACD
macd_df = compute_macd(df)
# macd_df 包含 DIF, DEA, MACD 三列
```

**参数：**
- `df`: 包含 `close` 列的 DataFrame
- `short`: 短期 EMA 周期，默认 12
- `long`: 长期 EMA 周期，默认 26
- `signal`: 信号线周期，默认 9

**公式：**
```
DIF = EMA(12) - EMA(26)
DEA = EMA(DIF, 9)
MACD = 2 × (DIF - DEA)
```

---

### 峰值检测

```python
from mytrading.indicators import find_peaks_in_df

peaks = find_peaks_in_df(
    df,
    column="close",
    distance=5,      # 峰值最小间距
    prominence=0.02, # 峰值突出度
)
```

**参数：**
- `df`: DataFrame
- `column`: 检测峰值的列名
- `distance`: 峰值之间的最小距离
- `prominence`: 峰值的最小突出度

**返回：** 峰值位置的索引数组

---

### 知行线

```python
from mytrading.indicators import (
    compute_zx_lines,
    last_valid_ma_cross_up,
    zx_condition_at_positions,
)

# 计算知行线
zx_df = compute_zx_lines(df)
# 包含 ZXDQ (知行短期), ZXCQ (知行长期) 两列

# 检查 MA 金叉
cross_idx = last_valid_ma_cross_up(zx_df, lookback=20)

# 检查知行条件
passes = zx_condition_at_positions(zx_df, positions=[10, 20, 30])
```

**公式：**
```
ZXDQ = (MA5 + MA10) / 2   # 知行短期
ZXCQ = (MA20 + MA60) / 2  # 知行长期
```

---

## 日约束过滤

```python
from mytrading.indicators import passes_day_constraints_today

# 检查当日是否满足约束条件
passes = passes_day_constraints_today(
    df,
    max_window=90,
    price_range_pct=100.0,
)
```

用于过滤价格波动过大或数据不足的股票。
