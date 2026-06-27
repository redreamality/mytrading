# CLI 命令参考

mytrading 提供命令行接口用于数据获取、选股、日终决策和回测。

## 基本用法

```bash
uv run python -m mytrading <command> [options]
```

## 命令列表

| 命令 | 说明 |
|------|------|
| `data` | 市场数据工具 |
| `select` | 运行选股策略 |
| `decision` | 生成收盘后的次日交易计划 |
| `backtest` | 运行策略回测 |

---

## data - 市场数据

### 子命令

```bash
uv run python -m mytrading data <subcommand>
```

| 子命令 | 说明 |
|--------|------|
| `fetch-kline` | 获取日 K 线数据 |
| `fetch-weekly` | 获取周 K 线数据 |
| `fetch-index` | 获取指数数据 |
| `fetch-active-market` | 获取 0AMV 活跃市值日 K |
| `fetch-financial` | 获取财务数据 |
| `fetch-sector` | 获取板块数据 |
| `fetch-mktcap` | 获取市值快照 |
| `import-stocktradebyz` | 导入历史数据 |
| `sync` | 同步所有数据 |

### 数据目录结构

```
data/
├── kline/cn-equity/
│   ├── day/{qfq,hfq,none}/    # 日线 K 线
│   └── week/{qfq,hfq,none}/   # 周线 K 线
├── index/                      # 指数日线
├── active_market_value/        # 0AMV 活跃市值日 K
├── financial/                  # 季度财务数据
│   └── raw/                    # 原始下载文件
├── sector/                     # 板块数据
│   ├── industry_list.csv
│   ├── concept_list.csv
│   └── constituents/
├── snapshots/cn-equity/mktcap/ # 市值快照
└── meta/
    ├── provenance.json         # 数据来源追踪
    └── failed_stocks.txt       # 失败股票列表
```

### 示例

#### 一次性导入历史数据

```powershell
uv run python -m mytrading data import-stocktradebyz --legacy-dir "C:\path\to\StockTradebyZ\data"
```

#### 市值快照（用于股票池筛选）

```powershell
uv run python -m mytrading data fetch-mktcap --skip-if-recent
```

#### 日线 K 线（mootdx 优先，akshare 兜底）

```powershell
# 按市值筛选股票池抓取
uv run python -m mytrading data fetch-kline --start 2019-01-01 --end today --skip-mktcap-if-recent

# 指定股票代码
uv run python -m mytrading data fetch-kline --codes 000001,600519 --start 2020-01-01

# 重试失败的股票
uv run python -m mytrading data fetch-kline --retry-failed-only

# 强制更新（忽略增量检查）
uv run python -m mytrading data fetch-kline --codes 000001 --force-update

# 设置最小市值筛选（单位：亿）
uv run python -m mytrading data fetch-kline --min-mktcap 50 --start 2020-01-01

# 指定并行线程数
uv run python -m mytrading data fetch-kline --workers 8 --start 2020-01-01
```

#### 周线 K 线

```powershell
# 从 mootdx 获取周线，失败时从日线聚合
uv run python -m mytrading data fetch-weekly --codes 000001,600519 --start 2020-01-01

# 禁用日线聚合回退
uv run python -m mytrading data fetch-weekly --codes 000001 --no-daily-fallback
```

#### 指数数据

```powershell
# 获取单个指数
uv run python -m mytrading data fetch-index --code sh000001 --start 2020-01-01

# 获取所有常用指数（上证、深证、创业板等）
uv run python -m mytrading data fetch-index
```

#### 活跃市值数据（0AMV）

```powershell
# 获取服务端最新已落地日 K，并合并到 data/active_market_value/0amv_daily.csv
uv run python -m mytrading data fetch-active-market

# 重建完整历史
uv run python -m mytrading data fetch-active-market --full-history
```

如需覆盖 TCP 候选服务器或 auth 帧路径：

```powershell
uv run python -m mytrading data fetch-active-market --remote 43.144.170.115,43.144.170.164 --auth-frame <auth.connect8.bin>
```

#### 财务数据（季报）

```powershell
# 获取指定季度财报
uv run python -m mytrading data fetch-financial --report-date 20240930

# 获取最新可用财报
uv run python -m mytrading data fetch-financial --latest
```

#### 板块数据

```powershell
# 获取行业和概念板块列表
uv run python -m mytrading data fetch-sector

# 只获取行业板块
uv run python -m mytrading data fetch-sector --type industry

# 获取特定板块的成分股
uv run python -m mytrading data fetch-sector --type industry --name 银行
uv run python -m mytrading data fetch-sector --type concept --name 人工智能
```

#### 一键更新所有数据

```powershell
# 默认运行每日任务（mktcap, kline, index, active_market_value）
uv run python -m mytrading data sync

# 运行每日任务
uv run python -m mytrading data sync --daily

# 运行每周任务（weekly kline, sector lists）
uv run python -m mytrading data sync --weekly

# 运行季度任务（financial reports）
uv run python -m mytrading data sync --quarterly

# 运行所有任务
uv run python -m mytrading data sync --all

# 预览模式（不实际执行）
uv run python -m mytrading data sync --all --dry-run

# 强制刷新所有数据
uv run python -m mytrading data sync --all --force-refresh
```

补充说明：
- `data sync --daily` 面向交易日收盘后的例行同步；周末或法定休市日如果没有补数据需求，可以直接跳过。
- 非工作日执行 `data sync --daily`，通常也只会复用并停留在上一个交易日的数据状态，不会生成新的交易日数据。

### 数据更新频率建议

| 数据类型 | 更新频率 | 说明 |
|---------|---------|------|
| 日线 K 线 | 每日 | 收盘后更新 |
| 周线 K 线 | 每周 | 周五收盘后或从日线聚合 |
| 指数数据 | 每日 | 与日线同步 |
| 财务数据 | 季度 | 财报发布后（3/4/8/10月） |
| 板块成分 | 每周/每月 | 变动较少 |
| 市值快照 | 每日/每周 | 用于股票池筛选 |

### 常见问题

- **个别股票抓取失败**：失败代码会写入 `data/meta/failed_stocks.txt`，可用 `--retry-failed-only` 重试
- **只想抓少量股票做 smoke test**：使用 `--codes 000001,000002` 或 `--limit 20`
- **数据来源追踪**：查看 `data/meta/provenance.json` 了解每个数据文件的来源和更新时间

---

## select - 选股

运行选股策略，筛选符合条件的股票。

### 用法

```bash
uv run python -m mytrading select [options]
```

### 参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--strategy` | 策略名称（逗号分隔多个） | 所有启用的策略 |
| `--date` | 选股日期 | today |
| `--adjust` | 复权方式：qfq/hfq/none | qfq |
| `--output` | 输出目录 | artifacts/selection |
| `--workers` | 并行工作线程数 | 4 |
| `--limit` | 限制股票数量（调试用） | 0 (不限制) |
| `--data-root` | 数据根目录 | ./data |

### 可用策略

| 策略名 | 中文名 |
|--------|--------|
| `bbi_kdj` | 少妇战法 |
| `peak_kdj` | 填坑战法（辅助因子，默认关闭） |
| `bbi_short_long` | 补票战法 |
| `breakout_volume` | TePu战法 |
| `big_bullish` | 暴力K战法 |
| `inst_accumulation` | 中小机构建仓法（默认关闭） |
| `super_b1` | SuperB1战法 |
| `zhixing_b2` | 知行B2（默认关闭） |
| `zhixing_b3_basic` | 知行B3基础版（默认关闭） |
| `zhixing_pull_ticket` | 知行补票（默认关闭） |
| `zhixing_brick_turn` | 知行砖型图（默认关闭） |

### 示例

```bash
# 使用所有策略选股（今日）
uv run python -m mytrading select

# 使用指定策略
uv run python -m mytrading select --strategy bbi_kdj

# 使用多个策略（显式指定时仍可研究默认关闭策略）
uv run python -m mytrading select --strategy bbi_kdj,peak_kdj

# 指定日期
uv run python -m mytrading select --date 2024-06-15

# 指定输出目录
uv run python -m mytrading select --output ./results

# 限制股票数量（调试）
uv run python -m mytrading select --limit 100
```

### 输出

选股结果默认写入 `artifacts/selection/`，其中策略结果按交易日分目录保存，汇总 CSV 直接写在根目录：

```
artifacts/selection/
├── 20240615/
│   ├── bbi_kdj.json              # 各策略选中的股票
│   ├── peak_kdj.json
│   └── summary.json              # 当日汇总信息
└── selection_result_20240615.csv # 合并后的总表
```

---

## decision - 日终决策

基于当日收盘数据、策略候选和模型组合状态，生成次日交易计划。

### 用法

```bash
uv run python -m mytrading decision [options]
```

### 参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--strategy` | 策略名称（逗号分隔多个） | 所有启用的策略 |
| `--date` | 决策日期 | today |
| `--adjust` | 复权方式：qfq/hfq/none | qfq |
| `--output` | 决策输出目录 | artifacts/decision |
| `--portfolio-root` | 模型组合状态目录 | artifacts/portfolio |
| `--limit` | 限制股票数量（调试用） | 0 |
| `--initial-capital` | 初始模型资金 | 100000 |
| `--max-positions` | 最大持仓数 | 5 |
| `--position-size` | 默认单笔仓位 | 0.2 |
| `--data-root` | 数据根目录 | ./data |

### 示例

```bash
# 使用所有启用策略生成今日收盘后的次日计划
uv run python -m mytrading decision --date today

# 只跑指定策略
uv run python -m mytrading decision --strategy bbi_kdj

# 调试模式：限制股票数量并指定输出目录
uv run python -m mytrading decision --strategy bbi_kdj --limit 100 --output ./artifacts/debug-decision
```

### 输出

日终决策会同时写入决策包和模型组合状态：

```
artifacts/
├── decision/
│   └── 20240615/
│       ├── decision.json      # 机器可读决策包
│       └── review.md          # 人工复盘报告
└── portfolio/
    ├── model_state_latest.json
    └── history/
        └── state_2024-06-15.json
```

---

## backtest - 回测

运行策略回测，评估策略历史表现。

### 用法

```bash
uv run python -m mytrading backtest [options]
```

### 参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--strategy` | 策略名称（必需） | - |
| `--start` | 开始日期（必需） | - |
| `--end` | 结束日期（必需） | - |
| `--adjust` | 复权方式：qfq/hfq/none | qfq |
| `--output` | 输出目录 | artifacts/backtest |
| `--limit` | 限制股票数量（调试用） | 0 |
| `--initial-capital` | 初始资金 | 100000 |
| `--max-positions` | 最大持仓数 | 5 |
| `--position-size` | 仓位比例 | 0.2 |
| `--holding-days` | 持仓天数 | 5 |
| `--stop-loss` | 止损比例 | 0 (不止损) |
| `--take-profit` | 止盈比例 | 0 (不止盈) |
| `--research-signal-mode` | 信号研究模式：不限制持仓数，不因现金不足跳过信号 | 关闭 |
| `--confirm-signals` | 辅助确认策略，逗号分隔 | 空 |
| `--confirm-lookback-days` | 确认信号向前查找的交易日数 | 0 |
| `--data-root` | 数据根目录 | ./data |

### 示例

```bash
# 基本回测
uv run python -m mytrading backtest \
    --strategy bbi_kdj \
    --start 2024-01-01 \
    --end 2024-06-30

# 自定义资金和仓位
uv run python -m mytrading backtest \
    --strategy bbi_kdj \
    --start 2024-01-01 \
    --end 2024-06-30 \
    --initial-capital 200000 \
    --max-positions 10 \
    --position-size 0.1

# 设置止损止盈
uv run python -m mytrading backtest \
    --strategy peak_kdj \
    --start 2024-01-01 \
    --end 2024-06-30 \
    --stop-loss 0.05 \
    --take-profit 0.15

# 调试模式（限制股票数量）
uv run python -m mytrading backtest \
    --strategy bbi_kdj \
    --start 2024-01-01 \
    --end 2024-06-30 \
    --limit 50

# 信号研究模式（自动优化优先使用）
uv run python -m mytrading backtest \
    --strategy bbi_kdj \
    --start 2024-01-01 \
    --end 2024-06-30 \
    --research-signal-mode

# 主策略 + 辅助确认因子
uv run python -m mytrading backtest \
    --strategy zhixing_b2_key_k \
    --confirm-signals big_bullish \
    --confirm-lookback-days 3 \
    --start 2025-01-01 \
    --end 2025-06-30
```

### 输出

回测结果默认直接写入 `artifacts/backtest/`：

```
artifacts/backtest/
├── bbi_kdj_2024-01-01_2024-06-30.json
└── bbi_kdj_2024-01-01_2024-06-30.html
```

### 输出示例

```
Backtest complete: bbi_kdj
  Period: 2024-01-01 ~ 2024-06-30
  Total Return: 15.23%
  Annualized Return: 32.45%
  Win Rate: 62.22%
  Max Drawdown: 8.12%
  Sharpe Ratio: 1.35
  Total Trades: 45
data_root=data
```

---

## 环境变量

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `MYTRADING_DATA_ROOT` | 数据根目录 | ./data |

```bash
# 设置数据目录
export MYTRADING_DATA_ROOT=/path/to/data
uv run python -m mytrading select
```

---

## 帮助

```bash
# 查看主命令帮助
uv run python -m mytrading --help

# 查看子命令帮助
uv run python -m mytrading select --help
uv run python -m mytrading decision --help
uv run python -m mytrading backtest --help
uv run python -m mytrading data --help
```
