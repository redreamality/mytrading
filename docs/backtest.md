# 回测系统

`mytrading.backtest` 模块提供策略回测功能，包括模拟交易、持仓管理、指标计算和报告生成。

## 快速开始

```python
from mytrading.backtest import BacktestEngine, BacktestConfig
from mytrading.strategies import get_strategy

# 1. 准备策略
strategy = get_strategy("bbi_kdj")

# 2. 配置回测参数
config = BacktestConfig(
    initial_capital=100000,
    max_positions=5,
    position_size=0.2,
)

# 3. 创建回测引擎
engine = BacktestEngine(config)

# 4. 准备数据 (dict[股票代码, K线DataFrame])
data = {
    "000001": df_000001,
    "000002": df_000002,
    # ...
}

# 5. 运行回测
result = engine.run(strategy, data, "2024-01-01", "2024-06-30")

# 6. 查看结果
print(f"总收益率: {result.metrics.total_return:.2%}")
print(f"胜率: {result.metrics.win_rate:.2%}")
print(f"最大回撤: {result.metrics.max_drawdown:.2%}")
```

---

## 回测配置

```python
from mytrading.backtest import BacktestConfig

config = BacktestConfig(
    initial_capital=100000.0,  # 初始资金
    max_positions=5,           # 最大持仓数
    position_size=0.2,         # 单只股票仓位比例 (20%)
    commission_rate=0.0003,    # 佣金费率 (万三)
    slippage=0.001,            # 滑点 (0.1%)
    holding_days=5,            # 默认持仓天数
    stop_loss=0.05,            # 止损比例 (5%)，None 表示不止损
    take_profit=0.10,          # 止盈比例 (10%)，None 表示不止盈
)
```

### 参数说明

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `initial_capital` | float | 100000 | 初始资金 |
| `max_positions` | int | 5 | 最大同时持仓数量 |
| `position_size` | float | 0.2 | 单只股票占总资金比例 |
| `commission_rate` | float | 0.0003 | 佣金费率 |
| `slippage` | float | 0.001 | 滑点比例 |
| `holding_days` | int | 5 | 默认持仓天数 |
| `stop_loss` | float | None | 止损比例，None 表示不止损 |
| `take_profit` | float | None | 止盈比例，None 表示不止盈 |

---

## 回测结果

```python
result = engine.run(strategy, data, start, end)

# 基本信息
print(result.strategy_name)  # 策略名称
print(result.start_date)     # 开始日期
print(result.end_date)       # 结束日期

# 交易记录
for trade in result.trades:
    print(f"{trade.code}: {trade.buy_date} -> {trade.sell_date}, 收益: {trade.return_pct:.2%}")

# 权益曲线
for date, value in result.equity_curve:
    print(f"{date}: {value:.2f}")

# 回测指标
metrics = result.metrics
```

### 回测指标 (BacktestMetrics)

| 指标 | 说明 |
|------|------|
| `total_return` | 总收益率 |
| `annualized_return` | 年化收益率 |
| `win_rate` | 胜率 |
| `max_drawdown` | 最大回撤 |
| `sharpe_ratio` | 夏普比率 |
| `profit_factor` | 盈亏比 |
| `total_trades` | 总交易次数 |
| `winning_trades` | 盈利交易次数 |
| `losing_trades` | 亏损交易次数 |
| `avg_return_per_trade` | 平均每笔收益率 |
| `avg_holding_days` | 平均持仓天数 |

---

## 指标计算函数

可以单独使用指标计算函数：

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

# 计算总收益率（累乘）
returns = [0.1, -0.05, 0.15]
total = calculate_total_return(returns)  # (1.1 * 0.95 * 1.15) - 1

# 计算年化收益率
annual = calculate_annualized_return(total_return=0.2, days=180)

# 计算胜率
win_rate = calculate_win_rate(returns)  # 2/3 = 0.667

# 计算最大回撤
equity = [100000, 110000, 95000, 105000]
mdd = calculate_max_drawdown(equity)  # (110000-95000)/110000

# 计算夏普比率
sharpe = calculate_sharpe_ratio(returns, risk_free_rate=0.03)

# 计算盈亏比
pf = calculate_profit_factor(returns)

# 计算完整指标
metrics = compute_metrics(
    trade_returns=returns,
    holding_days=[5, 3, 7],
    equity_curve=equity,
    total_days=60,
)
```

---

## 报告生成

### JSON 报告

```python
from mytrading.backtest import generate_json_report

generate_json_report(
    metrics=result.metrics,
    strategy_name="bbi_kdj",
    start_date="2024-01-01",
    end_date="2024-06-30",
    trades=[t.to_dict() for t in result.trades],
    output_path="output/report.json",
)
```

输出示例：
```json
{
  "result_id": "bbi_kdj_2024-01-01_2024-06-30",
  "strategy": "bbi_kdj",
  "start_date": "2024-01-01",
  "end_date": "2024-06-30",
  "period": {
    "start": "2024-01-01",
    "end": "2024-06-30"
  },
  "metrics": {
    "total_return": 0.15,
    "annualized_return": 0.32,
    "win_rate": 0.65,
    "max_drawdown": 0.08,
    "sharpe_ratio": 1.25,
    "profit_factor": 2.1,
    "total_trades": 20,
    "winning_trades": 13,
    "losing_trades": 7
  },
  "equity_curve": [
    ["2024-01-02", 100000.0],
    ["2024-01-03", 100150.0]
  ],
  "trades": [...]
}
```

### HTML 报告

```python
from mytrading.backtest import generate_html_report

generate_html_report(
    metrics=result.metrics,
    strategy_name="bbi_kdj",
    start_date="2024-01-01",
    end_date="2024-06-30",
    trades=[t.to_dict() for t in result.trades],
    equity_curve=result.equity_curve,
    output_path="output/report.html",
)
```

生成包含以下内容的 HTML 报告：
- 策略概览
- 关键指标表格
- 权益曲线图表
- 交易明细表

---

## CLI 命令

```bash
# 运行回测
python -m mytrading backtest \
    --strategy bbi_kdj \
    --start 2024-01-01 \
    --end 2024-06-30 \
    --output output/backtest

# 完整参数
python -m mytrading backtest \
    --strategy bbi_kdj \
    --start 2024-01-01 \
    --end 2024-06-30 \
    --initial-capital 200000 \
    --max-positions 10 \
    --position-size 0.1 \
    --holding-days 5 \
    --stop-loss 0.05 \
    --take-profit 0.15 \
    --output output/backtest \
    --data-root ./data
```

### 参数说明

| 参数 | 说明 |
|------|------|
| `--strategy` | 策略名称（必需） |
| `--start` | 开始日期（必需） |
| `--end` | 结束日期（必需） |
| `--initial-capital` | 初始资金 |
| `--max-positions` | 最大持仓数 |
| `--position-size` | 仓位比例 |
| `--holding-days` | 持仓天数 |
| `--stop-loss` | 止损比例 |
| `--take-profit` | 止盈比例 |
| `--output` | 输出目录 |
| `--data-root` | 数据根目录 |
| `--limit` | 限制股票数量（调试用） |

---

## 交易逻辑

### 买入条件
1. 当前持仓数 < 最大持仓数
2. 策略选中该股票
3. 资金足够买入至少 100 股

### 卖出条件（满足其一）
1. 持仓天数达到 `holding_days`
2. 亏损达到 `stop_loss`（如果设置）
3. 盈利达到 `take_profit`（如果设置）

### 交易成本
- 买入价格 = 收盘价 × (1 + 滑点)
- 卖出价格 = 收盘价 × (1 - 滑点)
- 佣金 = 交易金额 × 佣金费率

### 仓位管理
- 单只股票买入金额 = 当前资金 × `position_size`
- 买入股数 = 整手（100 股的整数倍）

---

## 性能优化：信号预计算

回测引擎支持策略级信号预计算（`precompute_signals`），可将逐日选股的时间复杂度大幅降低：

```python
class MyStrategy(StrategyBase):
    def precompute_signals(self, data, trading_days):
        """一次性预计算所有股票在所有交易日的信号。

        返回 dict[code, list[date]]，或 None 表示不支持预计算。
        """
        signals = {}
        for code, df in data.items():
            # 一次性计算指标...
            code_signals = [day for day in trading_days if condition(day)]
            if code_signals:
                signals[code] = code_signals
        return signals
```

当策略实现了 `precompute_signals` 方法时，回测引擎会自动使用快速路径：
1. 调用 `precompute_signals()` 一次性获取信号表
2. 将信号表转换为 `date -> list[code]` 索引
3. 逐日回测时直接查表，跳过 `select()` 调用

目前 `BBIKDJStrategy` 已实现预计算优化，利用 BBI 差分前缀和将窗口内统计从 O(w) 降到摊还 O(1)。

---

## 回测结果自动保存

回测完成后，结果会自动保存到 `output/backtest/` 目录：

- 文件名格式：`{strategy}_{start_date}_{end_date}.json`
- 例如：`bbi_kdj_2024-01-01_2024-06-30.json`

保存内容包括：
- `result_id`：结果标识（文件名，不含 .json）(#110)
- `strategy`：策略名称
- `start_date` / `end_date`：扁平化的回测日期范围 (#109)
- `period`：嵌套格式的日期范围（向后兼容旧代码）
- `params`：回测参数（初始资金、持仓数、仓位比例等）
- `strategy_params`：策略参数覆盖值（如果用户修改了默认参数）
- `generated_at`：生成时间
- `equity_curve`：权益曲线数据 `[[date, value], ...]` (#108)
- 完整的回测指标和交易记录

> **注**: 读取旧格式的回测结果文件时，后端会自动补全缺失的 `start_date`/`end_date`、`equity_curve`（空数组）和 `result_id` 字段，确保前端兼容。

---

## Web API

通过 Web 界面执行回测时，后端提供以下 API：

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/backtest/run` | POST | 提交回测任务，返回 task_id |
| `/api/backtest/status/{task_id}` | GET | SSE 实时推送任务状态 |
| `/api/backtest/history` | GET | 回测历史记录列表（支持筛选/排序） |
| `/api/backtest/{result_id}/result` | GET | 获取回测结果完整详情 |
| `/api/backtest/{result_id}` | DELETE | 删除回测记录 |
| `/api/backtest/compare` | POST | 多回测结果对比（权益曲线叠加+指标对比表） |
| `/api/strategies/{name}/schema` | GET | 获取策略参数 schema（用于高级参数面板） |

### 策略参数覆盖

Web 界面支持通过「高级参数」折叠面板临时覆盖策略默认参数：

1. 选择策略后，展开「高级参数」面板
2. 面板从 `/api/strategies/{name}/schema` 获取参数定义
3. 根据参数类型自动渲染控件（float→数字输入、int→整数输入、bool→开关）
4. 仅将用户修改过的参数（与默认值不同）作为 `strategy_params` 传给后端
5. 后端将覆盖参数传递给回测引擎，不修改 `configs/strategies.json`

---

## 回测结果详情页

路由: `/backtest/result/:id`

从回测历史列表中点击「详情」按钮，跳转到结果详情页，展示完整的回测分析：

### 绩效指标卡片 (#62, #68)

以 CSS Grid 网格布局展示 11 个绩效指标，正值绿色、负值红色：

- 总收益率、年化收益率、胜率、最大回撤、夏普比率
- 总交易次数、盈利交易数、亏损交易数
- 平均每笔收益、平均持仓天数、盈亏比

### 权益曲线图 (#63)

使用 ECharts 折线图展示，支持：
- `dataZoom` 滑动条和鼠标滚轮缩放
- hover 查看日期与净值

### 回撤曲线图 (#64)

基于权益曲线由前端实时计算回撤百分比，使用红色填充区域图展示，与权益曲线时间轴对齐。

### 月度收益热力图 (#65)

从交易记录中按卖出日期聚合月度收益，以年份 × 月份矩阵展示：
- 正收益：绿色背景（深浅表示大小）
- 负收益：红色背景（深浅表示大小）
- 无交易月份：灰色

### 交易明细表 (#66)

使用 Ant Design Table 展示交易记录，支持：
- 按收益率、买入/卖出日期、持仓天数排序
- 按盈利/亏损/全部筛选
- 收益率列正值绿色、负值红色

### 无交易提示 (#67)

当回测期间未产生任何交易时，显示空状态提示而非空图表

---

## 回测结果对比

路由: `/backtest/compare?ids=id1,id2,...`

从回测历史列表中勾选 2-4 个回测结果，点击「对比」按钮进入对比页面。

### 对比功能 (#69-#73, #103)

- **勾选与对比按钮** (#72): 勾选少于 2 个时对比按钮禁用，超过 4 个时弹出 Toast 提示
- **对比 API** (#69): `POST /api/backtest/compare` 接收 result_ids 列表，返回各结果的指标和权益曲线
- **权益曲线叠加图** (#70): 使用 ECharts 将多条权益曲线叠加在同一图表中，支持不同日期范围
- **指标对比表** (#71): 11 个指标逐行展示各结果的数值，最优值以绿色高亮
- **日期范围** (#73): 支持对比不同时间段的回测结果，X 轴自动适配各曲线的日期范围
- **返回按钮**: 点击返回回测历史列表页面

---

## 容错与错误处理

### 图表容错 (#111, #112)

权益曲线图和回撤曲线图在 `equity_curve` 缺失或为空数组时不会崩溃：
- 权益曲线：显示"暂无权益曲线数据"占位提示 (`data-testid="equity-curve-empty"`)
- 回撤曲线：显示"暂无回撤数据"占位提示 (`data-testid="drawdown-chart-empty"`)

### 日期格式兼容 (#113)

前端同时兼容新旧两种日期格式：
- 新格式：扁平化 `start_date` / `end_date` 字段
- 旧格式：嵌套 `period.start` / `period.end` 字段
- 通过 `extractDates()` 辅助函数自动回退

### 无交易数据预检查 (#128)

提交回测前，后端检查 `data/kline/cn-equity/day/qfq/` 目录下是否存在 CSV 数据文件。
如果没有可用数据，直接返回 HTTP 422 错误并附带中文提示"所选日期范围内无可用交易数据"。

### SSE 中文错误信息 (#129)

回测异步执行失败时，SSE 推送的 `error` 字段包含用户可读的中文描述，例如：
- `无可用 K 线数据，请先同步数据`
- `日期格式无效，请检查输入`
- `数据文件缺失，请检查数据目录`

### 任务状态 localStorage 持久化 (#130)

- 提交回测后，`task_id` 存入 `localStorage`（key: `backtest_task_id`）
- 页面刷新后自动恢复 SSE 连接，继续跟踪回测进度
- 回测完成或失败后自动清除 `localStorage` 中的 `task_id`

### 单笔交易月度热力图 (#132)

仅有 1 笔交易时，月度收益热力图只在该交易卖出月份显示收益数据，其他月份显示灰色 `-`

---

## 历史数据迁移

### 迁移脚本 (#114)

早期版本生成的回测结果 JSON 文件可能缺少部分字段（`result_id`、`start_date`/`end_date`、`equity_curve`）。
`scripts/migrate_backtest_results.py` 提供一键迁移功能：

```bash
# 迁移默认目录 output/backtest/
python scripts/migrate_backtest_results.py

# 指定目录
python scripts/migrate_backtest_results.py --dir /path/to/backtest/results
```

迁移逻辑：
- **`result_id`**：如缺失，从文件名（去掉 `.json` 后缀）推断
- **`start_date` / `end_date`**：如缺失，从 `period.start` / `period.end` 提取
- **`equity_curve`**：如缺失，补充为空数组 `[]`
- 已有完整字段的文件不会被修改
- 损坏的 JSON 文件会被跳过（不影响其他文件）

> **注意**: 后端服务在读取回测结果时也有防御性兼容逻辑（自动补全缺失字段），即使不执行迁移脚本也能正常工作。迁移脚本用于批量修复历史文件。
