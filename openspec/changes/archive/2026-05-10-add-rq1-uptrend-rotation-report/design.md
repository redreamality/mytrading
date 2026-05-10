# Design: RQ1 上涨区间 × 申万一级行业轮动

## 1. Goal
在给定基准指数（sh000001）上涨区间内，计算申万一级行业的相对表现，并给出“轮动顺序”的**可复现定义**与**可视化报告**。

## 2. Data Plan（先用已有数据，不够再抓取）

### 2.1 必需数据（最小集合）
1) **上证指数（sh000001）日线**
   - 字段：`date, open, high, low, close, volume`（最少 `date, close`）
   - 用途：上涨区间切分、基准收益计算、相对强弱基准

2) **申万一级行业列表 + 行业日线**
   - 字段：行业标识（`sw1_id` 或稳定名称）、`date, close`（最少 `date, close`）
   - 用途：行业累计收益曲线、行业相对强弱曲线

3) **交易日历**
   - 字段：交易日列表（用于对齐指数/行业日期、缺失处理）

### 2.2 可选增强数据（用于更可信/更解释性）
- **行业成分映射（股票 → sw1）**（按日期更佳）
- **成分股日线（已有 CSV 优先）**：用于行业收益“等权/市值加权”聚合
- **市值/流通市值**：用于加权聚合（若走加权口径）

### 2.3 数据来源优先级（符合仓库硬约束）
1) 本地缓存（本仓库或 `StockTradebyZ` 既有落盘数据）
2) mootdx
3) akshare（兜底）
4) 禁止 tushare

## 3. Uptrend Segments（上涨区间定义）

### 3.1 MVP 默认算法：MA 交叉趋势段
- 定义：`MA(5) > MA(20)` 视为“上涨趋势中”
- 上涨区间：满足条件的**连续交易日**区间
- 过滤：
  - `min_segment_days`：过滤过短区间
  - `merge_gap_days`：允许在短暂回落（条件短期失效）时合并为同一段（可配置，默认 0）

### 3.2 可扩展算法（非 MVP）
- ZigZag：按最小涨幅/最大回撤识别波段
- 突破：N 日新高/均线突破等

## 4. Industry Performance & Rotation Order（轮动顺序）

### 4.1 行业收益与相对强弱
对每个上涨区间 `segment = [start_date, end_date]`：
- 行业累计收益：`ret_industry(t) = close(t)/close(start)-1`
- 指数累计收益：`ret_index(t) = close_idx(t)/close_idx(start)-1`
- 相对强弱（超额）：`excess(t) = ret_industry(t) - ret_index(t)`

### 4.2 轮动顺序（MVP 默认定义）
对每个行业，计算：
- `peak_excess_date`：`excess(t)` 在区间内达到最大值的日期
- `peak_excess_value`：对应最大超额值

轮动顺序：按 `peak_excess_date` 从早到晚排序；并提供 tie-break：
1) `peak_excess_value` 更大者靠前
2) 仍相同则按行业名称排序保证稳定性

### 4.3 跨区间汇总（MVP）
输出两类汇总：
- 行业在所有上涨区间内的 `peak_excess_position`（归一化到 0..1）均值/中位数
- 行业在区间内进入 TopK（按 `peak_excess_value`）的频次

> 说明：这类“顺序”并非因果，只是对历史统计的结构化表达；报告必须强调这一点。

## 5. Outputs（落盘与报告）

### 5.1 中间数据（可复用）
- `uptrend_segments.json`：区间列表 + 参数 + 数据覆盖范围
- `industry_timeseries.parquet/csv`：行业 close/return/excess 序列（按日期对齐）
- `segment_rotation.json`：每段的行业轮动顺序 + 指标表
- `rotation_summary.json`：跨区间汇总统计

### 5.2 可视化报告（静态）
MVP 报告应包含：
- 概览：参数、数据范围、区间数量
- 每个区间：
  - 上证指数曲线 + 区间标注
  - TopN 行业累计收益/超额曲线（折线）
  - 轮动顺序表（行业、peak_date、peak_excess、segment_return）
- 跨区间汇总：
  - 行业“平均峰值位置”排行表
  - （可选）热力图：行业×区间的峰值位置

## 6. Validation Strategy
- 单元测试：上涨区间切分边界、缺失日期处理、轮动排序稳定性
- 小样本回归：用固定的短日期窗口 + 固定输入数据，生成稳定输出（快照对比）
- 生成报告 smoke test：确保能输出 HTML/数据文件且无异常

