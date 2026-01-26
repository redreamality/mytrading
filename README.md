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

一次性导入 `StockTradebyZ/data`（避免重复抓取）：
```powershell
uv run python -m mytrading data import-stocktradebyz --legacy-dir "C:\Users\Remy\sensedeal\code\projects\personal\【investment\StockTradebyZ\data"
```

拉取市值快照（用于股票池筛选）：
```powershell
uv run python -m mytrading data fetch-mktcap --skip-if-recent
```

按股票池抓取/增量更新日线 K 线（mootdx 优先，akshare 兜底；禁止 tushare）：
```powershell
uv run python -m mytrading data fetch-kline --start 2019-01-01 --end today --skip-mktcap-if-recent
```

常见问题：
- 个别股票抓取失败：失败代码会写入 `data/meta/failed_stocks.txt`，可用 `--retry-failed-only` 重试。
- 只想抓少量股票做 smoke test：使用 `--codes 000001,000002` 或 `--limit 20`。
