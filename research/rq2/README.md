# RQ2：涨价品种 × 财报印证漏斗

RQ2 检验一个直觉：商品或服务涨价后，相关上市公司的毛利率、营收、扣非净利和经营现金流是否同步改善，并能否转化为可重复的超额收益。

## 当前状态与结论

2026-05-29 已完成公告线索、行业映射、财报印证、估值标签、事件研究和严格 5-fold walk-forward。严格 OOS 的结论是：**涨价公告 + 高财报分数不是已验证的买入规则**。

`research/rq2/output/2026-05-29/strict_walkforward.md` 的 ALL_OOS 结果为 `N=191`、D+60 超额收益中位数 `-5.09%`、胜率 `39.27%`、t-stat `-0.73`；`score=4` 中位数 `-7.83%`。早期 N=50/N=298 的 in-sample 正结果主要受已知案例、行业 beta 和市场周期影响，不能继续当作策略证据。

同目录的 `actionable_candidates.csv` 只有 6 行，标签为 `alpha_consumed=5`、`pass=1`，没有 `strong_buy`；PE-TTM 和三年历史分位仍为空，不能把该表当作估值决策结果。

当前最有价值的产出是研究方法论：公告语言并不稳定、样本容易产生存活者偏差、财报“越好”不代表预期差越大，涨价周期的起点与末端必须分开处理。完整移交记录见 `HANDOFF.md`。

## 流程

1. **信号线索**：从巨潮公告搜索产品/服务价格调整的监管表述；关键词和校准笔记在 `cache/announcements/`。
2. **关联公司与行业**：把品种、公告标的映射为 A 股代码和行业，缓存于 `cache/sector_index.json`。
3. **财报印证**：读取最近 4-8 个季度，分别检查毛利率、营收、扣非净利和经营现金流，形成 `confirmation_score`（0-4）。
4. **估值标签**：补充 PE TTM 和历史分位；`--smoke` 可跳过慢的估值查询。
5. **事件研究**：以公告日为锚点计算 D+5/20/60/120/240 的个股收益、相对沪深 300 超额和 120 日最大回撤。
6. **actionable 决策**：根据行业 tier、财报分数、距离公告天数、已实现超额和估值给出 `strong_buy`/`watch`/`pass`/`alpha_consumed` 标签；该标签是研究排序，不是自动下单。

严格 walk-forward 会按测试年份重新计算行业 tier，并只使用公告日前可见的财报，测试年份为 2020-2024。

实现口径以源码为准：经营现金流健康项实际使用 `ocf_to_net_profit_ratio > 0.8`，与早期 SOP 的 `>=0.5` 不同。`run --start/--end` 会按 `run_date - announcement_lookback_days` 到 `run_date` 重建公告窗口，不是固定历史窗口；`--symbols` 目前只写入配置，漏斗步骤没有真正过滤。事件研究也没有 RQ3 的 20 天首个可成交日 gap guard；历史 298 条公告中有 83 条公告日早于本地 K 线首日超过 20 天，聚合结果需单独检查覆盖。

## 运行方式

```powershell
# 安装依赖
uv sync

# 完整漏斗（默认公告回看 540 天）
uv run python -m rq2 run --start 2024-01-01 --end today

# 只抓公告或财报
uv run python -m rq2 fetch-announcements --start 2016-01-01 --end today
uv run python -m rq2 fetch-financials --codes 000792,600160 --lookback 6

# 历史信号与两种 walk-forward
uv run python -m rq2 validate-signal
uv run python -m rq2 walkforward-validate
uv run python -m rq2 strict-walkforward

# 小样本 smoke
./scripts/research/smoke_rq2.ps1
```

可用参数、缓存和输出目录由 `src/rq2/cli.py` 与 `src/rq2/paths.py` 定义；默认工作区为 `research/rq2/cache` 和 `research/rq2/output`。外部数据源不可用时，优先复用本地财报和 K 线缓存，不要把单次网络失败解读为研究结论。

## 数据与产物

```text
data/
├── announcements/cn-equity/price_hike/all.csv  公告大表
├── financial_quarterly/cn-equity/{code}.csv     全市场单季财报（可被 RQ3 复用）
├── kline/cn-equity/day/qfq/{code}.csv           个股日线
└── index/sh000300.csv                            沪深 300 基准

research/rq2/
├── cache/                                        可续跑输入缓存
├── output/YYYY-MM-DD/
│   ├── candidates.csv                            漏斗主表
│   ├── actionable_candidates.csv                 研究排序结果
│   ├── funnel_stats.json                         各步骤计数与耗时
│   ├── report.md                                  本轮报告
│   ├── walkforward_validation.md                 旧的 in-sample 倒推
│   ├── strict_walkforward.md                     严格 OOS（优先引用）
│   └── *_replay.csv                               OOS 明细
└── HANDOFF.md                                    当前状态与 lessons
```

`data/financial_quarterly` 是长期数据资产，不应因某轮 RQ2 失败而删除或重建。运行后检查公告行数、财报覆盖、K 线首尾日期和 OOS 有效样本数。

## 方法限制与后续

- 公告标题常使用“调整产品价格”等中性措辞，单一“涨价”关键词会漏样本；扩词又会引入债券票面利率等噪音。
- N=298 公告记录只有约 78 个独立公司，重复公告不能当成独立横截面样本。
- 行业 tier 若使用全样本会产生 look-ahead；正式比较只能采用严格 OOS 版本。
- 事件研究以收盘价和指数超额为主，不等同于考虑成交容量、涨跌停和组合约束的交易回测。
- 下一步应把商品价格/PPI 等领先变量和涨价周期 timing 纳入验证，不能靠继续调高财报分数追逐漂亮结果。

免责声明：RQ2 仅用于学习和技术研究，不构成投资建议。
