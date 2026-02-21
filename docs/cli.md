# CLI 命令参考

mytrading 提供命令行接口用于数据获取、选股和回测。

## 基本用法

```bash
uv run python -m mytrading <command> [options]
```

## 命令列表

| 命令 | 说明 |
|------|------|
| `web` | 启动 Web UI 服务器 |
| `data` | 市场数据工具 |
| `select` | 运行选股策略 |
| `backtest` | 运行策略回测 |

---

## web - Web UI 服务器

启动基于 FastAPI 的 Web 管理界面，提供仪表板、选股、回测、策略配置和数据管理等功能。

### 用法

```bash
uv run python -m mytrading web [options]
```

### 参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--port` | 监听端口 | 18066 |
| `--no-open` | 不自动打开浏览器 | 关闭（默认自动打开） |

### 特性

- **安全限制**：仅监听 `127.0.0.1`，不对外暴露（Feature #139）
- **自动打开浏览器**：启动后默认打开默认浏览器访问 Web UI（Feature #126）
- **端口占用检测**：启动前���查端口是否已被占用，若占用则提示更换端口（Feature #4）
- **优雅关闭**：支持 `Ctrl+C` 关闭服务器（Feature #5）

### 前置条件

Web 服务器依赖前端构建产物，首次启动前需先构建前端：

```bash
cd web/frontend && pnpm install && pnpm build
```

### 示例

```bash
# 默认启动（端口 18066，自动打开浏览器）
uv run python -m mytrading web

# 指定端口
uv run python -m mytrading web --port 8080

# 不自动打开浏览器
uv run python -m mytrading web --no-open
```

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
# 默认运行每日任务（mktcap, kline, index）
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
| `--output` | 输出目录 | output/selection |
| `--workers` | 并行工作线程数 | 4 |
| `--limit` | 限制股票数量（调试用） | 0 (不限制) |
| `--data-root` | 数据根目录 | ./data |

### 可用策略

| 策略名 | 中文名 |
|--------|--------|
| `bbi_kdj` | 少妇战法 |
| `peak_kdj` | 填坑战法 |
| `bbi_short_long` | 补票战法 |
| `breakout_volume` | TePu战法 |
| `big_bullish` | 暴力K战法 |
| `super_b1` | SuperB1战法 |

### 示例

```bash
# 使用所有策略选股（今日）
uv run python -m mytrading select

# 使用指定策略
uv run python -m mytrading select --strategy bbi_kdj

# 使用多个策略
uv run python -m mytrading select --strategy bbi_kdj,peak_kdj

# 指定日期
uv run python -m mytrading select --date 2024-06-15

# 指定输出目录
uv run python -m mytrading select --output ./results

# 限制股票数量（调试）
uv run python -m mytrading select --limit 100
```

### 输出

选股结果保存到 `output/selection/{date}/` 目录：

```
output/selection/2024-06-15/
├── bbi_kdj.json       # 各策略选中的股票
├── peak_kdj.json
├── summary.json       # 汇总信息
└── all_picks.csv      # 所有选中股票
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
| `--output` | 输出目录 | output/backtest |
| `--limit` | 限制股票数量（调试用） | 0 |
| `--initial-capital` | 初始资金 | 100000 |
| `--max-positions` | 最大持仓数 | 5 |
| `--position-size` | 仓位比例 | 0.2 |
| `--holding-days` | 持仓天数 | 5 |
| `--stop-loss` | 止损比例 | 0 (不止损) |
| `--take-profit` | 止盈比例 | 0 (不止盈) |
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
```

### 输出

回测结果保存到 `output/backtest/{strategy}_{start}_{end}/` 目录：

```
output/backtest/bbi_kdj_20240101_20240630/
├── report.json        # JSON 格式报告
├── report.html        # HTML 格式报告
├── trades.csv         # 交易明细
└── equity_curve.csv   # 权益曲线
```

### 输出示例

```
========================================
回测结果: bbi_kdj
========================================
回测区间: 2024-01-01 ~ 2024-06-30
初始资金: ¥100,000.00
最终资金: ¥115,230.50

【收益指标】
总收益率:     15.23%
年化收益率:   32.45%
最大回撤:     8.12%
夏普比率:     1.35

【交易统计】
总交易次数:   45
盈利次数:     28 (62.2%)
亏损次数:     17 (37.8%)
盈亏比:       1.85
平均收益:     0.34%
平均持仓:     4.8 天

报告已保存至: output/backtest/bbi_kdj_20240101_20240630/
========================================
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
uv run python -m mytrading backtest --help
uv run python -m mytrading data --help
```
