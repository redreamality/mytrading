# RQ3：财报双击与股价拉伸研究

RQ3 研究“财报改善是否带来中长期相对收益”，并检查信号发生时股价是否已经过度上涨。它是独立于 `mytrading` 交易策略的研究流水线，默认不改写 `configs/strategies.json`。

## 当前结论

最新 clean 全市场产物为 `output/2026-05-29/`。主表约 189,006 行、5,641 只股票；D+240 有效 forward 约 116,325 行（约 61.5%），D+720 约 73,148 行，近端锚点的长周期覆盖天然更低。旧的 `signal_alpha_analysis.csv`、`strategy_comparison.csv` 等早期文件可能包含污染或旧口径，结论以 `clean_*.csv` 为准。

这些 clean 产物的最新锚点为 2026-05-30，而本地个股 K 线和沪深 300 已到 2026-08-28；它们是截至 5 月底的历史研究，不是 2026-09-01 的当前市场扫描。

结论不是“财报信号可以直接买入”，而是：

1. `pnl_quantity_price_dual`（营收增长、毛利率同比扩张、扣非净利增速高于营收增速）短窗优势很弱：D+60 超额收益中位数约 `+0.13%`，D+240 约 `+2.60%`。
2. 价格拉伸是更稳定的区分变量。该信号的 `Q4_overstretched` 在 D+240/D+720 的中位数约为 `-2.14%`/`-4.66%`；`Q1_fresh + Q2_moderate` 约为 `+4.62%`/`+16.01%`。
3. D+240 结果明显依赖市场环境，2020、2023 等年份偏弱，2021、2024 偏强。任何使用都需要 regime 过滤和人工复核。
4. 合同负债、库存周期、扩产等领先字段在全市场补齐后没有稳定超越基础 P&L 信号的增量 alpha；早期小样本高收益结论不再采用。

因此，RQ3 当前的可操作形态是“财报改善候选池 + 排除过度拉伸 + 中长周期观察 + 市场状态开关”，不是独立的自动交易策略。

## 研究口径

### 数据与时间可见性

- 单季财报来自 `data/financial_quarterly/cn-equity/{code}.csv`；领先字段缓存位于 `cache/extended/{code}.csv`。
- `financial_panel.py` 将 `report_period + 60 天` 作为保守披露锚点，只把锚点前已经可见的最近季度交给信号函数。
- 现金流和营业成本等年初至今累计字段先差分为单季；缺少连续上一季时保留缺失值，避免错误同比。
- 个股日线默认读取 `data/kline/cn-equity/day/qfq/`，沪深 300 基准读取 `data/index/sh000300.csv`；行业映射优先复用 `research/rq2/cache/sector_index.json`，缺失时标为“未知”。

### 8 条信号

定义在 `src/rq3/davis_signals.py`：

| 类别 | 信号 |
| --- | --- |
| P&L | `pnl_quantity_price_dual`、`single_q_gm_inflection`、`single_q_dnrnp_acceleration`、`operating_leverage_proxy`、`ocf_quality_gate` |
| 领先字段 | `contract_liabilities_surge`、`inventory_cycle_inflection`、`capex_capacity_expansion` |

所有信号缺字段或出现非有限值时优雅降级为未命中；信号命中不等于可成交。

### 拉伸指标与 forward

`src/rq3/stretch_covariate.py` 在锚点前计算：60/120/250 日累计收益均值、250 日均线偏离、52 周高点回撤、相对沪深 300 的 6/12 个月强弱。四项在同一锚点年份内做横截面分位，合成 `stretch_index` 并分成：

`Q1_fresh`、`Q2_moderate`、`Q3_extended`、`Q4_overstretched`。

`src/rq3/forward_returns.py` 评估 D+60、D+120、D+240、D+480、D+720 的个股收益和相对沪深 300 超额收益。`MAX_ENTRY_GAP_DAYS=20` 要求锚点后首个可成交日不能相隔过久；否则不产生 forward 值，以排除 IPO 前或长期停牌造成的 look-ahead。

## 运行方式

先确认 `data/financial_quarterly`、qfq 日线和 `data/index/sh000300.csv` 存在。全市场构建耗时较长，先用小样本：

```powershell
# 冒烟：只跑前 100 只股票
uv run python -m rq3.master_table --limit 100 --out research/rq3/output-smoke/master_table.csv

# 指定股票
uv run python -m rq3.master_table --codes 000001 600519 --out research/rq3/output-smoke/master_table.csv

# 正式主表（默认输出到 2026-05-29 目录；正式重跑建议显式指定 --out）
uv run python -m rq3.master_table `
  --out research/rq3/output/YYYY-MM-DD/master_table.csv

# 从主表生成四张 clean 结论表
uv run python -m rq3.clean_alpha_report `
  --table research/rq3/output/YYYY-MM-DD/master_table.csv
```

领先字段的批量拉取由 `src/rq3/extended_fields_fetch.py` 提供，支持 `--num-shards`、`--shard` 和 `--skip-existing`；外部 THS 源容易限流，建议低并发分片并核对缓存数量后再建表。

## 产物说明

```text
research/rq3/
├── cache/extended/             领先字段缓存（输入）
├── output/YYYY-MM-DD/
│   ├── master_table.csv        每个股票-报告期一行的主表
│   ├── clean_signal_alpha.csv  各信号 × 各 horizon
│   ├── clean_stretch_decay.csv 拉伸四分位衰减
│   ├── clean_oos_by_year.csv   主信号按锚点年份的 OOS 分解
│   ├── clean_actionable_combo.csv  fresh/moderate 与 overstretched 对照
│   └── *.log                   拉取/重建日志
└── HANDOFF.md                  2026-05-29 的研究移交记录
```

主表关键字段包括：`stock_code`、`report_period`、`anchor_date`、`anchor_year`、`industry`、`sig_*`、拉伸原始值/分位/桶、`ret_*d` 与 `excess_*d`。`clean_alpha_report.py` 只统计有对应 forward 值的行。

## 复核清单

- 先看 `run_metadata`、主表行数、股票数和 `excess_240d` 覆盖率。
- 只引用 `clean_*.csv`，并保留 `n`、中位数、胜率、t-stat 和按年分解。
- 检查 `MAX_ENTRY_GAP_DAYS` 及首个可成交日，不能用上市后价格替代信号期。
- 对领先信号同时看 no-signal 对照和行业/年份分层，避免把小样本行业 beta 当成 alpha。
- 任何参数或数据源变化后都要重新生成主表和四张 clean 表，不能复用旧的典型案例列表。

## 后续研究

当前优先级是加入独立的 regime filter、按锚点年份对齐 fresh/overstretched cohort，并对信号与 no-signal 做规模中性/行业中性对照。领先字段若继续保留，应验证其作为拐点择时或 P&L 确认层的价值，而不是假设它是独立 alpha 源。

免责声明：RQ3 仅用于研究和方法验证，不构成投资建议。
