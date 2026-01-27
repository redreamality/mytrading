# mytrading

个人交易研究与静态报告生成仓库（当前已落地 RQ1 的研究流水线）。

## 运行方式（统一使用 uv）
- 安装依赖：`uv sync`
- 运行 RQ1：`uv run python -m rq1 run`

详细说明见：`RQ1/README.md`

## 数据层（A股行情缓存，默认不入库）
- `data/` 默认被 `.gitignore` 忽略（全量行情数据可再生且体积大）。
- 可通过环境变量或参数指定数据根目录：
  - 环境变量：`MYTRADING_DATA_ROOT`
  - CLI 参数：`--data-root`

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

### CLI 命令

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
# 使用调度器按推荐频率更新所有数据
uv run python -m mytrading data sync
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
- 个别股票抓取失败：失败代码会写入 `data/meta/failed_stocks.txt`，可用 `--retry-failed-only` 重试。
- 只想抓少量股票做 smoke test：使用 `--codes 000001,000002` 或 `--limit 20`。
- 数据来源追踪：查看 `data/meta/provenance.json` 了解每个数据文件的来源和更新时间。
