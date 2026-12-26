# RQ1：上证 MA 趋势区间内的申万一级行业轮动顺序

## 当前状态

完整输出位于 `research/rq1/output/`，最近一次完整运行元信息为 2026-01-25（`run_metadata.json` 的 `end_date=2026-01-25`）；源指数行情实际到 2026-01-23，共生成 56 个趋势区间，其中 6 个区间的指数原始收益为负。`output-smoke/` 是 2026-04-13 的小样本验证。若用于当前市场判断，必须重新运行并检查指数、行业列表和行业日线覆盖；申万行业的历史起始日并不一致。

RQ1 是描述性轮动统计，不是经过交易成本、容量和 OOS 检验的预测策略。这里的“趋势区间”由 `MA(short) > MA(long)` 定义，不保证指数区间收益为正；`peak_excess_date` 表示区间内相对强弱峰值出现时间，不表示可在该日无摩擦买入。

## 研究口径（MVP）
- 大盘：`sh000001`（上证指数）
- 板块：申万一级行业（31 个行业指数）
- 趋势区间：`MA(short) > MA(long)` 的连续区间（默认 `MA(5) > MA(20)`），并支持：
  - `min_segment_days`：过滤过短区间
  - `merge_gap_days`：允许短暂回落合并区间
- 行业收益口径：行业指数**收盘价收益**
- 轮动顺序定义：在每个趋势区间内，按行业“超额收益（行业累计收益 - 指数累计收益）”达到峰值的日期从早到晚排序（同日用峰值大小做 tie-break）

## 运行方式（统一使用 uv）
1) 安装依赖
```powershell
uv sync
```

2) 运行 RQ1（默认：2003-01-01 → today）
```powershell
uv run python -m rq1 run
```

3) 查看输出
- 报告：`research/rq1/output/report.html`
- 图表：`research/rq1/output/charts/`
- 可复用数据：`research/rq1/output/data/`
- 运行元信息：`research/rq1/output/run_metadata.json`、`research/rq1/cache/provenance.json`

## 数据来源与优先级
- `sh000001` 日线：缓存优先，其次 `mootdx`，再兜底 `akshare`
- 申万一级行业：
  - 行业列表：`akshare.sw_index_first_info()`
  - 行业日线：`akshare.index_hist_sw(symbol=..., period="day")`

> 说明：本仓库遵循“mootdx 优先，akshare 兜底；禁止 tushare”的约束。对申万行业指数历史数据，当前实现采用 akshare（申万宏源研究公开接口）作为来源。

行业收盘会按上证指数交易日对齐并前向填充缺口；解读结果时要同时查看 `data/industry_close_wide.csv`、`coverage` 和每段的有效行业数，避免把缺失行情当成轮动领先。

## 常用参数
```powershell
uv run python -m rq1 run `
  --start 2003-01-01 `
  --end today `
  --ma-short 5 `
  --ma-long 20 `
  --min-segment-days 20 `
  --merge-gap-days 0 `
  --top-n 10
```

只跑部分行业（用于快速 smoke test）：
```powershell
uv run python -m rq1 run --industries 801010,801030,801080 --start 2020-01-01 --end 2020-06-30
```

或直接使用脚本一键 smoke test：
```powershell
./scripts/research/smoke_rq1.ps1
```

## 免责声明
本研究仅用于学习与技术研究，不构成任何投资建议。
