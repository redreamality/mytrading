# 项目研究事实审计

审计日期：2026-09-01。本文只记录当前仓库中可以由源码、研究工作区、运行元数据和实际产物复核的事实。历史 README、HANDOFF 和结论文档作为线索使用；当它们与代码或产物冲突时，以代码和产物为准。

## 结论速览

| 主题 | 当前事实 | 状态判断 |
|---|---|---|
| RQ1 | 以上证指数 `sh000001` 的 `MA(5)>MA(20)` 定义区间，分析 31 个申万一级行业的相对收益峰值顺序；最后一次已保存运行在 2026-01-25，产出 56 个区间。 | 算法和产物可复现，但数据只到 2026-01-23，需重跑后才能代表当前市场。 |
| RQ2 | 巨潮涨价公告 → 行业映射 → 4 项财报印证 → 估值标注 → 事件研究 → actionable 决策树；严格 OOS 5-fold（2020–2024，N=191）D+60 超额中位数为 -5.09%，胜率 39.3%，t=-0.73。 | 研究闭环已完成，结论应归档为不稳定、强周期依赖；不能当作自动买入信号。 |
| RQ3 | 全市场单季财报扫描 8 条信号，使用披露滞后锚点、无穿越季报切片、D+60/120/240/480/720 超额和股价拉伸分桶；clean 主表 189,006 行、50 列、5,641 只股票。 | look-ahead 源头 guard 已实现；最稳发现是剔除 `Q4_overstretched`，信号本身不是稳定短线 alpha。产物停在 2026-05-29。 |
| 选股逐股研究 | `docs/research/selection-*.md` 共 33 个文件，覆盖 2026-08-12 至 2026-08-28；对应 49 个选股 CSV 共 412 行。 | 是候选解释和一手资料核验，不是统一统计检验；需要与每日数据验收一起阅读。 |

## 研究问题与范围

原始研究问题文件只列出 RQ1 和 RQ2（`docs/research/研究问题.txt` L1-L2）；RQ3 后来以独立 SOP 形成（`docs/research/rq3-财报量价齐升.md` L1-L14）。因此当前项目的研究主线是：

1. 在大盘上涨区间内观察行业轮动顺序（RQ1）。
2. 验证产品涨价公告是否被财报经营指标印证（RQ2）。
3. 绕过公告门，直接从全市场财报寻找量价齐升/戴维斯双击候选，并检验股价拉伸和市场状态（RQ3）。
4. 对生产选股策略的当日候选做公司业务、涨价性质、供需、客户和估值的人工核验（selection research）。

## RQ1：上证 MA 趋势区间与行业轮动

### 实现口径

- CLI 入口是 `python -m rq1 run`，默认起止日为 2003-01-01 至 today，默认 `ma_short=5`、`ma_long=20`、最短区间 20 个交易日（`src/rq1/cli.py` L9-L25）。
- 流程依次抓取上证指数、申万一级行业清单和行业日线，写入宽表，再计算区间、行业轮动和报告（`src/rq1/pipeline.py` L48-L104、L106-L168）。
- 区间只由 `MA(short)>MA(long)` 的连续交易日决定，之后按 `min_segment_days` 过滤；`merge_gap_days` 按交易日索引合并短回落（`src/rq1/segments.py` L17-L65）。这不是“指数收益为正”的定义。
- 行业排序按区间内“行业累计收益 - 上证累计收益”的峰值日期，日期相同再按峰值大小排序（`src/rq1/rotation.py` L23-L71）；行业收益使用收盘价。

### 数据来源与真实运行

- 上证指数缓存优先，随后尝试 mootdx，最后使用 akshare；申万一级清单和日线由 akshare 接口提供（`src/rq1/data_sources.py` L81-L120、L156-L199）。
- `research/rq1/output/run_metadata.json` 字段显示：`generated_at_utc=2026-01-25T07:11:01+00:00`、`start_date=2003-01-01`、`end_date=2026-01-25`、`index=sh000001`、`industry_universe=sw1`、`index_source=mootdx`、`sw1_list_source=cache`、MA(5,20)、`min_segment_days=20`、`merge_gap_days=0`。
- `research/rq1/cache/provenance.json` 显示上证缓存 6,400 行、有效日期至 2026-01-23；申万清单 31 行。行业日线的历史覆盖并不一致：多数从 1999-12-30 开始，801710–801890 等从 2014-02-21 开始，801950 从 2014-02-21 开始，801960/801970/801980 仅从 2021-12-13 开始（对应 provenance 中各 `min_date` 字段）。
- `research/rq1/output/data/uptrend_segments.json` 实际包含 56 个区间，日期覆盖 2003-01-29 至 2026-01-23；其中 6 个区间的 `index_return` 为负。换言之，MA 规则产生的是趋势状态区间，不能直接称为“上涨收益区间”。
- `research/rq1/output/data/industry_close_wide.csv` 为 5,600 行 × 32 列（日期 + 31 个行业）；`rotation_summary.json` 的行业 `segments_covered` 在 11、35、56 之间变化，反映了行业历史长度差异。
- 在当前摘要的均值峰值位置排序中，最早的五个行业是煤炭、银行、公用事业、非银金融、家用电器（`rotation_summary.json` 的 `industries` 数组）；由于各行业 `segments_covered` 不同，这只是本次口径下的描述性排序，不是稳定的跨周期预测。

### 解释边界

1. 2003–2013 的轮动排名不能视为全行业可比：后加入或历史较短的申万行业没有早期数据。
2. `pipeline.py` 对行业序列使用 `reindex(index_dates).ffill()`（`src/rq1/pipeline.py` L35-L45），缺失交易日会沿用上一值；解释单日峰值时应检查原始行业数据是否真的有成交。
3. 当前产物比仓库行情数据落后约 7 个月（本地 `data/index/sh000300.csv` 和股票 K 线已到 2026-08-28），不能用于回答 2026-09-01 的最新轮动。

## RQ2：涨价公告与财报印证

### 实际流水线

`src/rq2/pipeline.py` 的 `run_rq2` 实际执行 6 个阶段：

1. `step1_signal_pool`：按关键词查询巨潮公告，并按股票只保留最新公告（`src/rq2/funnel.py` L17-L40）。
2. `step2_industry_map`：读取本地行业成分缓存，缺失时调用 akshare 个股行业信息；同一行业至少 2 家才标 `industry_confirmed=True`（`src/rq2/funnel.py` L43-L58、`src/rq2/sector_index.py` L15-L51）。
3. `step3_earnings_confirmation`：对每只股票拉取同花顺单季财报，按 4 个布尔指标计分并按阈值过滤（`src/rq2/funnel.py` L61-L85）。
4. `step4_valuation_tag`：获取最新收盘价和 PE-TTM；代码当前把 `pe_3y_percentile` 留为空而未计算历史分位（`src/rq2/funnel.py` L87-L109）。
5. `step5_event_study`：以公告日之后第一个可用交易日收盘价为基准，计算 D+5/20/60/120/240 个交易日个股收益、沪深 300 超额和 120 日最大回撤（`src/rq2/event_study.py` L12-L46）。
6. `step6_actionable`：在 `write_outputs` 后生成 actionable CSV（`src/rq2/pipeline.py` L95-L123）。

公告关键词和金融工具标题黑名单是硬编码的，例如“产品涨价”“提价”“调整产品价格”“精矿交易价格”，并过滤转股价、回购价、债券、评级等标题（`src/rq2/sources/juchao.py` L17-L58）。这解释了为什么 RQ2 不能覆盖没有公告、或公告未使用这些措辞的真实提价。

### 真实产物与 OOS 结论

- `data/announcements/cn-equity/price_hike/all.csv` 当前为 317 条、8 列（包含 `announcement_id` 主键和 `ingest_date`），与旧 HANDOFF 所写“318 条”不一致。
- 2026-05-28 非 smoke 运行的 `research/rq2/output/2026-05-28/funnel_stats.json`：step1 7 → step2 7 → step3 6 → step4 6 → step5 6；`metadata.min_confirmation_score=2`，公告窗口为 2024-12-04 至 2026-05-28。该阈值不是 CLI 默认值 3（`src/rq2/cli.py` L42-L55）。
- 2026-05-29 的 `actionable_candidates.csv` 共 6 行，`recommendation` 分布为 `alpha_consumed=5`、`pass=1`，没有 `strong_buy`。PE-TTM、PE 三年分位仍为空，不能据此做估值决策。
- `research/rq2/output/2026-05-29/strict_walkforward.md` 记录严格 5-fold：用 2017 至测试年前的样本训练行业 tier，测试年为 2020、2021、2022、2023、2024；财报分数按公告日前 60 天切片。`ALL_OOS` N=191、均值 -1.09%、中位数 -5.09%、胜率 39.27%、t=-0.73；`score=4` N=21、中位数 -7.83%、胜率 19.05%、t=-2.96；2023 年 N=32、中位数 -6.71%、胜率 25%、t=-2.57。
- 同一目录的 `walkforward_validation.md` 是全样本倒推，明确承认行业 tier 使用全样本计算，存在 look-ahead；其中 `medium × score=2` 的正结果不应覆盖严格 OOS 的负结果。

### 已确认的不一致和限制

1. SOP 写的 OCF 健康阈值为 `OCF/净利 ≥0.5`（`docs/research/rq2-涨价财报印证.md` L60-L68），当前代码实际使用 `ocf_to_net_profit_ratio > 0.8`（`src/rq2/sources/akshare_financials.py` L89-L108）。重写 README 时必须以代码为准并明确迁移影响。
2. CLI 接受 `--start`、`--end`，但 `run_rq2` 用 `run_date - announcement_lookback_days` 到 `run_date` 重建窗口（`src/rq2/pipeline.py` L59-L69）；因此 `run --start ... --end ...` 不会像用户直觉那样固定公告窗口。CLI 的 `--symbols` 也只被写入 `RQ2Config`，在 `run_rq2`/`step1_signal_pool` 中没有过滤实现（`src/rq2/cli.py` L23-L27、L100-L119；`src/rq2/pipeline.py` L71-L79）。
3. `compute_event_returns` 没有 RQ3 那样的上市/停牌 gap guard（`src/rq2/event_study.py` L24-L38）。当前 298 条历史样本中，有 83 条公告日早于本地股票 K 线首日超过 20 天；这些早期 aggregate D+60 统计不能当作完全 clean。严格 OOS 的 191 条 2020–2024 样本在当前 K 线文件中没有该问题，但重跑时仍应显式检查。
4. 当前 RQ2 工作区 README 已按实际输出改写；运行结果按日期目录保存，主要文件是 `candidates.csv`、`actionable_candidates.csv`、`funnel_stats.json`、`report.md` 和 walk-forward 文件。若新脚本产生其他文件，应以 `src/rq2/report.py` 和实际目录为准。
5. HANDOFF 已明确 OOS 结论推翻 in-sample 的“score=2 sweet spot”（`research/rq2/HANDOFF.md` L9-L14、L107-L115）；不要在新 README 中继续宣传旧 N=50 的 +17.9% 均值或 score=2 可直接买入。

## RQ3：财报量价齐升与戴维斯双击

### 实现口径

- P&L 面板默认来自 `data/financial_quarterly/cn-equity`，领先字段来自 `research/rq3/cache/extended`（`src/rq3/financial_panel.py` L14-L16）。每个报告期用 `report_period + 60` 个自然日构造 `disclose_date/anchor_date`；`visible_quarters` 只保留 `disclose_date <= as_of` 的最近 8 个季度（`src/rq3/financial_panel.py` L32-L45、L98-L110）。
- 现金流和营业成本在 THS “按报告期”接口中是累计 YTD，先差分成单季；资产负债表字段是时点存量（`src/rq3/financial_panel.py` L23-L29、L60-L75）。
- 当前实现实际有 8 条信号（不是旧文本中偶尔出现的“9 条”）：P&L 量价齐升、毛利率拐点、扣非加速、经营杠杆、合同负债、库存周期、扩产、OCF 质量闸门（`src/rq3/davis_signals.py` L13-L27、L55-L141）。
- forward 以 `date >= anchor_date` 的首个可交易日为基准，计算 D+60/120/240/480/720 个交易日收益和沪深 300 超额；若首个可交易日距锚点超过 20 天则全部返回空值（`src/rq3/forward_returns.py` L11-L16、L18-L47）。这是修复 look-ahead 的关键 guard。
- `build_master_table` 遍历每只财报面板股票，写入信号、拉伸原始度量和 forward 收益，再做年度内横截面分位（`src/rq3/master_table.py` L35-L70、L74-L103）。
- `stretch_index` 等权组合累计收益、250 日均线偏离、52 周回撤（取反）和 12 个月相对强弱；按锚点年度横截面切成 `Q1_fresh`、`Q2_moderate`、`Q3_extended`、`Q4_overstretched`（`src/rq3/stretch_covariate.py` L1-L5、L85-L121）。

### 真实 clean 产物

- `research/rq3/output/2026-05-29/master_table.csv` 为 189,006 行 × 50 列、5,641 个股票代码；报告期为 2006-03-31 至 2026-03-31，锚点为 2006-05-30 至 2026-05-30。`data/financial_quarterly/cn-equity` 有 5,642 个 CSV，其中 `_failures.csv` 不是股票；最终扫描日志记录 `_failures FAIL KeyError: 'report_period'`，对应源码 `list_market_codes()` 直接 glob 全部 CSV（`src/rq3/master_table.py` L31-L32、L88-L99）。
- 当前主表 forward 非空覆盖：D+60 129,933 行、D+120 124,348 行、D+240 116,325 行、D+480 94,536 行、D+720 73,148 行。长窗覆盖随时间显著下降，2024–2026 锚点不能拿来与早期年度等权比较。
- `clean_signal_alpha.csv` 的主信号 `pnl_quantity_price_dual`：D+60 中位数 0.133%、胜率 50.28%；D+240 中位数 2.602%、胜率 53.36%；D+720 中位数 8.844%、胜率 57.98%。`any_signal` 与 `no_signal_control` 的长窗差异很小，D+720 no-signal 中位数反而为 12.276%。
- `clean_actionable_combo.csv` 是最重要的可操作对照：量价齐升 + fresh/moderate 在 D+240 中位数 4.620%、胜率 55.24%、N=8,539，D+720 中位数 16.012%、胜率 63.30%、N=5,262；`Q4_overstretched` 对照分别为 -2.141%（47.34%）和 -4.662%（45.50%）。
- `clean_stretch_decay.csv` 显示这种拉伸衰减从 D+60 到 D+720 一直存在：Q1 fresh 的中位数为 3.244%、5.599%、21.801%，Q4 overstretched 为 -3.182%、-2.141%、-4.662%（分别对应 60/240/720 日）。
- `clean_oos_by_year.csv` 的 pnl_dual D+240 按锚点年具有强 regime：2020 中位数 -8.781%（N=2,922）、2021 +13.552%（N=3,871）、2023 -10.698%（N=4,154）、2024 +12.326%（N=4,067）；2026 尚无完整 D+240 样本。

### 解释边界

1. 结论是“拉伸过滤比裸信号稳定”，不是“财报信号可以独立实盘”。RQ3 HANDOFF 也明确把它定为候选池、需要 regime filter 和人工兜底（`research/rq3/HANDOFF.md` L18-L27）。
2. `Q1_fresh` 的 720 日样本只有 1,105，且近年锚点天然没有完整长窗，跨年度比较存在 recency/survivor bias；先使用 D+60–240 做保守验证。
3. 领先三信号依赖 THS 额外三表，当前 extended 目录有 5,640 个文件，但早期 SOP 仍写“仅约 26 票”（`docs/research/rq3-财报量价齐升.md` L24-L37），该段已过时。全市场扩展字段抓取日志仍可见 RemoteDisconnected/SSLError 失败和重试，不能把“有文件”理解为每一字段完整。
4. RQ3 主表的最新锚点是 2026-05-30，而本地 K 线和沪深 300 已到 2026-08-28；清洁统计是截至 5 月底的历史回测，不是当前扫描。

## 选股逐股研究（selection research）

- `docs/research/selection-*.md` 当前共 33 个文件：2026-08-12（4）、08-13（1）、08-14（5）、08-17（5）、08-18（1）、08-19（1）、08-20（4）、08-21（1）、08-25（4）、08-26（3）、08-27（3）、08-28（1）。
- 对应 `artifacts/selection/selection_result_*.csv` 共 49 个文件、412 行候选，日期覆盖 2026-04-03 至 2026-08-28。按 `选择器` 汇总：填坑战法 162、少妇战法稳定版 155、补票战法 51、知行 B2 4、少妇战法线生命周期版及组合 34、中小机构建仓法 2、暴力 K 战法 2、TePu 战法 2。
- 这些文档通常逐股记录主营和收入结构、公司产品直接涨价、上游成本、供需/库存/产能、客户集中度、估值和资料链接，并明确把“未查到直接涨价证据”与收入增长区分开（例如 `docs/research/selection-20260812-group-a.md` L1-L6、`docs/research/selection-20260825-605339.md` L1-L8）。它们是定性尽调，不应被误读为 RQ2/RQ3 的统计样本。
- 多数 full-company 报告带有当日数据验收：市值快照、7 个指数、0AMV regime、目标日 K 线覆盖和停牌例外（例如 `docs/research/selection-20260814-full-company-research.md` 开头数据验收段）。因此阅读候选结论时，应同时检查对应 `artifacts/automation/sync/<date>/` 验收文件。
- 最新一份已保存报告为 2026-08-28（`docs/research/selection-20260828-300797.md`）；它不代表 2026-09-01 已重新选股。

## 统一数据与复现入口

| 任务 | 推荐入口 | 主要输入 | 主要输出 |
|---|---|---|---|
| RQ1 | `uv run python -m rq1 run` 或 `scripts/research/run_rq1.ps1` | `research/rq1/cache` | `research/rq1/output/{report.html,run_metadata.json,data/*}` |
| RQ2 当前候选 | `uv run python -m rq2 run` | `data/announcements/.../price_hike/all.csv`、财报与 K 线 | `research/rq2/output/<run_date>/candidates.csv`、`actionable_candidates.csv` |
| RQ2 验证 | `uv run python -m rq2 validate-signal`、`strict-walkforward` | 298 条公告样本、财报历史、沪深 300 | `signal_validation*`、`walkforward*`、`strict_walkforward*` |
| RQ3 领先字段 | `uv run python -m rq3.extended_fields_fetch --skip-existing --num-shards 4 --shard k` | THS 三张表 | `research/rq3/cache/extended/*.csv` |
| RQ3 主表/统计 | `uv run python -m rq3.master_table`；随后 `uv run python -m rq3.clean_alpha_report` | 单季财报、extended、qfq K 线、沪深 300 | `master_table.csv`、`clean_*.csv` |
| 生产选股尽调 | `uv run python -m mytrading select --date <YYYY-MM-DD>` 后人工核验 | `data/` 市值、指数、0AMV、K 线、策略配置 | `artifacts/selection/` 与 `docs/research/selection-*.md` |

数据根目录约定仍是 `data/`，研究和非市场产物分别放在 `research/`、`artifacts/`；不要把 `data/` 当作可清空缓存。当前 2026-08-28 之后没有发现 RQ1/RQ2/RQ3 的新完整运行元数据，因此本审计把所有研究结论都标记为“截至其产物日期”。

## 重写 README 时必须保留的警告

1. 先写清每个研究的“产物日期”和数据尾日，再写结论；不要把 2026-01/05 的回测结果写成实时能力。
2. RQ2 以严格 OOS 负 alpha 为主结论；旧 in-sample N=50/N=298 正结果只能作为方法演进记录。
3. RQ2 的 OCF 阈值、公告窗口参数和输出文件名以当前源码为准；README 中不要继续宣称未生成的 `financial_evidence.csv` 或 PE 三年分位。
4. RQ3 以 `clean_*.csv` 为准，明确 20 天 gap guard、D+240 覆盖率和 720 日 recency bias；旧 `signal_alpha_analysis.csv` 等未清洁文件不得引用。
5. RQ1 把 MA 区间称为趋势区间而非保证上涨区间，给出行业历史覆盖不齐的限制。
6. 选股逐股调研是人工、定性、按日归档的候选解释，不等价于回测验证，也不应被合并进 RQ2/RQ3 的 alpha 数字。
