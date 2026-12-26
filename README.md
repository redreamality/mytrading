# mytrading

面向 A 股的个人交易研究与日终决策系统。项目维护本地市场数据，运行可复现的技术指标和选股策略，用事件回测与研究流水线检验假设，并在收盘后生成下一交易日的模型组合计划。

项目的输出是研究结果和模型决策，不是券商委托：当前不连接券商、不执行自动下单，也不覆盖盘中/分钟级交易。

> 本 README 按仓库当前源码、配置和已落盘产物整理，状态快照日期为 **2026-09-01**。研究数字均标注了产物日期；它们是历史样本上的证据，不是未来收益承诺。

## 当前状态

| 能力 | 当前事实 | 权威来源 |
| --- | --- | --- |
| A 股日线数据 | 本地缓存优先，支持 qfq/hfq/none；可增量同步、记录来源和失败列表 | `src/mytrading/market_data/`、`data/` |
| 选股 | 注册表共 23 个策略；配置中默认启用 `bbi_kdj`、`bbi_kdj_line_lifecycle`、`bbi_short_long`、`zhixing_b2_key_k` | `src/mytrading/strategies/registry.py`、`configs/strategies.json` |
| 日终决策 | 读取候选、上一日模型组合和红层市场状态，输出买入/卖出/减仓/持有/跳过动作 | `src/mytrading/close_decision/` |
| 回测 | T 日产生信号，默认 T+1 开盘成交；包含成本、涨跌停、容量和权益曲线 | `src/mytrading/backtest/` |
| RQ1 | `sh000001` 的 MA 趋势区间内申万一级行业轮动顺序；完整产物最近一次生成于 2026-01-25 | `src/rq1/`、`research/rq1/output/` |
| RQ2 | “涨价 + 财报印证”漏斗；严格 OOS 结果为负，适合作为方法论反例和研究素材 | `src/rq2/`、`research/rq2/output/2026-05-29/` |
| RQ3 | 财报双击信号全市场扫描；look-ahead 已修复，拉伸分桶是目前最稳健的发现 | `src/rq3/`、`research/rq3/output/2026-05-29/` |
| 人工研究 | `docs/research/` 中包含 RQ 说明、策略实验和逐股调研；最新逐股材料到 2026-08-28 | `docs/research/` |

## 快速开始

环境要求：Python `>=3.10,<4.0`，建议 Python 3.12；使用 `uv` 管理依赖。Windows PowerShell 和 CI 都使用同一组模块入口。

```powershell
# 安装/同步依赖
uv sync

# 交易日收盘后同步市值、日线、指数和 0AMV
uv run python -m mytrading data sync --daily

# 运行配置中启用的策略，结果写入 artifacts/selection/
uv run python -m mytrading select --date today

# 根据候选和上一日模型状态生成下一交易日计划
uv run python -m mytrading decision --date today

# 回测一个策略（示例区间）
uv run python -m mytrading backtest `
  --strategy bbi_kdj `
  --start 2024-01-01 `
  --end 2024-06-30
```

常用帮助：

```powershell
uv run python -m mytrading --help
uv run python -m mytrading data --help
uv run python -m mytrading select --help
uv run python -m mytrading decision --help
uv run python -m mytrading backtest --help
```

## 目录地图

```text
.
├── src/mytrading/             主交易系统：数据、指标、策略、回测、决策、组合
├── src/rq1/                   RQ1 行业轮动流水线
├── src/rq2/                   RQ2 涨价/财报漏斗和 OOS 验证
├── src/rq3/                   RQ3 财报双击、拉伸和领先指标研究
├── scripts/ops/               数据导入、同步、完整性检查
├── scripts/backtest/          回测批处理和结果迁移
├── scripts/research/          研究矩阵、诊断、报告和 dashboard 脚本
├── configs/                   策略开关与参数（当前为 strategies.json）
├── docs/                      用户、开发、领域和研究文档
├── research/                  RQ 运行工作区：cache、output、handoff、日志
├── data/                      市场数据缓存；不要删除、清空或重建
├── artifacts/                 选股、决策、组合、回测和研究产物
├── tests/                     pytest 测试（默认跳过 integration）
├── openspec/                  规格、提案及变更流程
└── .github/workflows/         测试和工作日收盘后的 Daily Run
```

源码按职责拆分：

- `market_data`：路径、数据源、K 线/指数/财务/板块/市值抓取、复权、校验、失败恢复和同步调度。
- `indicators`：RSV、KDJ、BBI、MACD/DIF、RSI、峰值、知行双线等纯指标。
- `factors`：B1/B2/B3、关键 K、暴力 K、双 30、黄线首回踩、红层市场状态等可复用因子。
- `strategies`：实现 `StrategyBase` 的选股策略，支持逐票扫描和部分策略的预计算信号。
- `backtest`：事件驱动撮合、成本、涨跌停、退出规则、权益曲线、JSON/HTML 报告。
- `close_decision`：`TradeCandidate`、候选构建、持仓评估、风险分配、决策包和人工复盘。
- `portfolio`、`position`、`stoploss`：模型组合、仓位计算和止损/放飞生命周期。

## 数据管线

### 存储约定

市场数据根目录默认是 `data/`，可用环境变量 `MYTRADING_DATA_ROOT` 或所有相关 CLI 的 `--data-root` 改写。非市场数据统一写入 `artifacts/` 或对应 `research/<rq>/` 工作区。

```text
data/
├── kline/cn-equity/day/{qfq,hfq,none}/{code}.csv
├── kline/cn-equity/week/{qfq,hfq,none}/{code}.csv
├── kline/cn-equity/adjustment_factors/{code}.csv
├── corporate_actions/cn-equity/xdxr/{code}.csv
├── index/{sh000001,sh000300,...}.csv
├── snapshots/cn-equity/mktcap/mktcap_YYYYMMDD.csv
├── active_market_value/0amv_daily.csv
├── financial/gpcwYYYYMMDD.csv
├── financial_quarterly/cn-equity/{code}.csv
├── sector/{industry_list,concept_list}.csv
├── sector/constituents/{industry,concept}/
└── meta/{provenance.json,failed_stocks.txt}
```

`data/` 是可复用的市场数据资产，任何重建、删除或大规模替换都必须先确认范围。缺失/失败数据不能只看进程退出码，要同时检查 `Sync Report`、`data/meta/failed_stocks.txt`、文件首尾日期和目标股票池覆盖率。

### 数据源与同步顺序

| 数据 | 主源 | 回退/补齐 | 备注 |
| --- | --- | --- | --- |
| 市值快照 | Eastmoney datacenter | akshare spot | 先建立股票 universe |
| 个股日线 | mootdx | akshare、Sina 等项目内回退 | 默认 qfq |
| 指数 | mootdx | akshare/腾讯等回退 | 常用指数写入 `data/index/` |
| 0AMV | 私有 TCP replay | 候选服务器探活 | 供红层市场状态使用 |
| 财报 | mootdx Affair / 财报接口 | 本地季度缓存 | RQ2/RQ3 另有单季面板 |
| 板块 | akshare | 本地缓存 | 行业/概念列表和成分 |
| 周线 | mootdx | 日线聚合 | 可避免重复访问外部源 |

同步编排分三阶段：先完成市值快照，再并行抓取日线/指数/0AMV/财务/板块，最后生成周线。按频率运行：

```powershell
uv run python -m mytrading data sync --daily       # mktcap + kline + index + 0AMV
uv run python -m mytrading data sync --weekly      # weekly + sector list
uv run python -m mytrading data sync --quarterly   # financial
uv run python -m mytrading data sync --all         # 全部任务
uv run python -m mytrading data sync --all --dry-run
```

单项抓取、导入和补字段用法见 [CLI 参考](docs/cli.md)，数据源、锁、provenance 和故障处理见 [数据管线](docs/dev/data-pipeline.md)。

## 选股与策略

策略通过注册表加载，参数和 `enabled` 开关在 `configs/strategies.json`。显式传入 `--strategy` 时可运行默认关闭的研究策略；未传入时只运行配置启用项。

### 当前启用

| 名称 | 定位 |
| --- | --- |
| `bbi_kdj` | 稳定版 B1 回踩：BBI 趋势/贴近、KDJ J 值、目标位和盈亏比 |
| `bbi_kdj_line_lifecycle` | BBI-KDJ 加知行黄白线生命周期和 0AMV 红层门控 |
| `bbi_short_long` | BBI 上升、短/长 RSV 和 DIF 条件的补票策略 |
| `zhixing_b2_key_k` | 知行 B2 确认 + 关键 K 放量突破管理区间 |

### 可研究但默认关闭

- BBI/传统：`peak_kdj`、`breakout_volume`、`big_bullish`、`super_b1`、`inst_accumulation`。
- 知行 B2 结构：`zhixing_b2`、`zhixing_b2_parallel`、`zhixing_b2_disaster_rebuild`、`zhixing_b2_eager_move`。
- 知行 B2 质量/市场：`zhixing_b2_eager_double30`、`zhixing_b2_eager_active_market`、`zhixing_b2_eager_double30_active`、`zhixing_b2_quality_suite`、`zhixing_b2_three_quarter_exit`。
- 其他知行入口：`zhixing_b3_basic`、`zhixing_pull_ticket`、`zhixing_first_yellow_pullback`、`zhixing_brick_turn`、`zhixing_key_k_breakout`。

策略是否值得进入默认配置，必须同时看跨窗口结果、交易数、最大回撤、关键案例覆盖和数据可得性；单个样本或单个窗口的高 Sharpe 不足以晋级。实现事实以注册表和配置为准，旧文档中的别名不具有配置意义。

```powershell
# 单策略
uv run python -m mytrading select --strategy bbi_kdj --date 2026-08-28

# 多策略（逗号分隔）
uv run python -m mytrading select --strategy bbi_kdj,zhixing_b2_key_k
```

选股结果默认写入 `artifacts/selection/`，典型结构为：

```text
artifacts/selection/
├── YYYYMMDD/{strategy}.json
├── YYYYMMDD/summary.json
└── selection_result_YYYYMMDD.csv
```

CSV 中的候选是研究/决策输入，不等于已经成交。

## 日终决策与模型组合

`decision` 读取选股策略生成的候选和上一决策日模型状态，补充市场红层输入后完成：已有持仓评估、退出动作、候选排序、风险检查、仓位分配和新状态保存。

```powershell
# 默认使用配置启用的策略，红层按 neutral 处理
uv run python -m mytrading decision --date today

# 手工提供红层状态
uv run python -m mytrading decision `
  --date 2026-08-28 `
  --market-regime-label bull `
  --market-regime-source manual `
  --market-max-exposure 0.8
```

输出：

```text
artifacts/
├── decision/YYYYMMDD/decision.json   # 机器可读决策包
├── decision/YYYYMMDD/review.md       # 人工复盘
└── portfolio/
    ├── model_state_latest.json
    └── history/state_YYYY-MM-DD.json
```

模型组合与真实券商账户隔离；`buy`/`sell`/`trim`/`hold`/`skip` 是计划动作，不是已发送的委托。

## 回测

```powershell
uv run python -m mytrading backtest `
  --strategy bbi_kdj `
  --start 2024-01-01 `
  --end 2024-12-31 `
  --initial-capital 100000 `
  --max-positions 5 `
  --position-size 0.2
```

默认行为：

- T 日收盘后计算信号，买入/卖出推迟到 T+1 开盘；滑点和佣金计入成交。
- 涨停日不买入，跌停日不卖出；连续约 30 个交易日无 K 线的持仓按长期停牌处理。
- 单票默认使用 `initial_capital * position_size` 的固定名义金额，组合容量由 `max_positions` 控制。
- 默认持仓到期 `holding_days=5`；策略自身止损、止盈、黄线/白线生命周期优先参与退出。
- `--research-signal-mode` 放开现金和持仓容量，用于判断信号 + 退出逻辑本身；正式组合仍必须回到容量约束复测。
- `--confirm-signals` 和 `--confirm-lookback-days` 用于研究辅助信号叠加，不会把确认策略变成独立默认入口。

报告写入 `artifacts/backtest/`：同一运行同时有 JSON（含 trades、daily records、equity curve、metrics）和 HTML（含曲线与交易明细）。指标包括总/年化收益、胜率、最大回撤、Sharpe、盈亏比、交易数和平均持仓天数。

完整参数和语义见 [回测文档](docs/backtest.md)，策略实验协议见 [autoresearch](docs/autoresearch.md)。

## 研究总览

研究代码与运行产物分开：`src/rq*` 是可复用流水线，`research/rq*/cache` 是输入缓存，`research/rq*/output` 是带日期的结果；`docs/research` 是结论、SOP、逐股材料和实验记录。研究结论不自动改变生产策略开关。

### RQ1：MA 趋势区间内的行业轮动

问题：上证指数处于 MA 趋势向上区间时，申万一级行业的相对强势峰值按什么顺序出现？

方法：

1. 读取 `sh000001` 和申万一级行业日线收盘价。
2. 用 `MA(short) > MA(long)` 识别连续 MA 趋势区间，默认 `MA(5)>MA(20)`、最短 20 个交易日，可配置合并短缺口；这不是“指数收益为正”的定义。
3. 对每个区间计算行业累计收益减指数累计收益，取超额收益峰值日期排序；同日按峰值大小处理并统计 Top-K 频次。
4. 生成 HTML 图表以及 `uptrend_segments.json`、`segment_rotation.json`、`rotation_summary.json`。

```powershell
uv run python -m rq1 run `
  --start 2003-01-01 `
  --end today `
  --ma-short 5 `
  --ma-long 20 `
  --min-segment-days 20 `
  --output-dir research/rq1/output

# 快速验证
./scripts/research/smoke_rq1.ps1
```

当前判断：RQ1 是描述性轮动研究，不能直接解释为可交易 alpha。最近完整产物的元数据 `end_date` 为 2026-01-25（源行情实际到 2026-01-23），共 56 个 MA 趋势区间，其中 6 个区间的上证指数原始收益为负；申万行业历史覆盖也并不齐整。更新前必须重新抓取并核对指数、行业列表和每段有效行业数。

详见 [RQ1 工作区](research/rq1/README.md)。

### RQ2：涨价品种与财报印证

问题：正在涨价的品种，上市公司是否在毛利率、营收、扣非净利和经营现金流上同步改善？

流水线：公告关键词/同义词线索 → 股票和行业映射 → 最近 4-8 季财报印证（0-4 分）→ 估值标签 → D+5/20/60/120/240 事件研究 → actionable 决策树。当前代码的经营现金流健康项使用 `ocf_to_net_profit_ratio > 0.8`；实现提供 `run`、`fetch-announcements`、`fetch-financials`、`validate-signal`、`walkforward-validate` 和 `strict-walkforward`。

```powershell
uv run python -m rq2 run --start 2024-01-01 --end today
uv run python -m rq2 strict-walkforward
./scripts/research/smoke_rq2.ps1
```

2026-05-29 严格 5-fold OOS（训练期早于测试年，财报按观察日可见）结果：ALL `N=191`，D+60 超额收益中位数 `-5.09%`、胜率 `39.3%`、t-stat `-0.73`；`score=4` 中位数 `-7.83%`。因此“涨价 + 高财报分数”不能作为已验证的买入规则，当前价值在于揭示公告口径、存活者偏差、行业 beta 和 timing 的风险。

实现注意：`run --start/--end` 当前会按 `run_date - announcement_lookback_days` 到 `run_date` 重建公告窗口，并不会把参数直觉地当作固定历史窗口；`--symbols` 目前只写入配置，未在漏斗中实现过滤。事件研究也没有 RQ3 的 20 天首个可成交日 gap guard；历史 298 条公告记录中有 83 条公告日早于本地 K 线首日超过 20 天，重跑聚合统计时必须单独检查这类覆盖问题。

详见 [RQ2 工作区](research/rq2/README.md)、[严格 OOS 产物](research/rq2/output/2026-05-29/strict_walkforward.md) 和 [研究方法审计](docs/research/project-research-audit.md)。

### RQ3：财报双击与股价拉伸

问题：财报中的量价齐升/利润改善及合同负债、库存、扩产等领先字段，能否预测相对沪深 300 的中长期收益？

实现包含 8 条信号，其中 3 条是领先信号；报告期加约 60 天披露滞后形成锚点，只使用锚点时可见的季度数据。锚点前计算 60/120/250 日收益、250 日均线偏离、52 周回撤和相对强度，按锚点年份横截面分位得到 `Q1_fresh` 到 `Q4_overstretched`；锚点后评估 D+60/120/240/480/720 超额收益。`MAX_ENTRY_GAP_DAYS=20` 会剔除锚点后首个可成交日相隔过远的股票，修复原先的 look-ahead 污染。

2026-05-29 clean 全市场主表约 189,006 行、5,641 只股票。D+240 有效 forward 约 116,325 行（约 61.5%），D+720 约 73,148 行；长周期覆盖会随锚点日期变近而下降，不能把各年份当作等权样本。核心发现：

- `pnl_quantity_price_dual` 单独的 D+60 中位数仅 `+0.13%`，D+240 `+2.60%`，不是短线公告后立即上涨规则。
- `Q4_overstretched` 在该信号下为负：D+240 中位数 `-2.14%`、D+720 `-4.66%`；`fresh+moderate` 分别为 `+4.62%`、`+16.01%`。
- D+240 按锚点年强烈依赖市场环境，2020/2023 为负，2021/2024 为正；不能脱离 regime filter 宣称稳定 alpha。
- 合同负债、库存和扩产领先信号在全市场补齐后没有显示出超越基础量价齐升的增量 alpha；旧小样本结论不再采用。

推荐先读 [RQ3 工作区说明](research/rq3/README.md)，再查看 `research/rq3/output/2026-05-29/clean_*.csv`。这些 clean 产物停在 2026-05-29，而本地行情已更新到 2026-08-28，因此它们是截至 5 月底的历史研究，不是当前市场扫描。旧的 `signal_alpha_analysis.csv` 等未 clean 产物不要用于结论。

### 策略与个股研究

- `docs/autoresearch.md` 规定 Dev1/Dev2/Holdout、容忍带、实验记录和失败反思；它是策略优化协议，不代表某个策略已经通过验证。
- `scripts/research/` 中约 99 个脚本覆盖窗口矩阵、止损、关键 K、暴力 K、黄线首回踩、组合配比和 dashboard；应优先复用已有脚本与对应 `artifacts/` 产物。
- `docs/research/` 中同时存在 RQ 主题、策略研究、指数调入研究和逐股调研。逐股文档是公开资料核验备忘录，不能替代回测或财报数据库。
- 逐股选股研究按日期保存，例如 `selection-20260828-300797.md`；最新材料需结合当日 `artifacts/selection/selection_result_YYYYMMDD.csv` 复核。

研究质量底线：不使用未来可见数据；报告期财报要按披露可见性切片；事件研究要检查首个可成交日和样本覆盖；比较信号时同时提供 no-signal/基准、跨年份和 OOS；均值、胜率和 Sharpe 不能脱离样本数与回撤单独解读。

## 测试与持续集成

```powershell
# 默认测试（跳过 integration）
uv run pytest -q

# 查看慢测
uv run pytest -q --durations=20

# 只跑研究回归
uv run pytest -q tests/test_rq3_signals.py tests/test_rotation.py tests/test_segments.py
```

`.github/workflows/test.yml` 在推送和 Pull Request 上执行 Python 3.12 的 `uv run pytest -q`。`.github/workflows/daily-run.yml` 在工作日 UTC 10:00（北京时间 18:00）同步日线、选股、日终决策，并运行指数调入研究触发器，结果上传为 Actions artifact。

## 文档导航

- 用户入口：[文档索引](docs/index.md)、[CLI](docs/cli.md)、[每日运维](docs/daily-ops.md)。
- 核心能力：[策略](docs/strategies.md)、[指标](docs/indicators.md)、[回测](docs/backtest.md)。
- 开发：[架构](docs/dev/architecture.md)、[数据管线](docs/dev/data-pipeline.md)、[API](docs/dev/api.md)。
- 领域：[交易策略](docs/domain/交易策略.md)、[系统规划](docs/domain/交易系统规划.md)、[战法笔记](docs/domain/战法笔记/)。
- 研究：[研究目录](docs/research/README.md)、[RQ1](research/rq1/README.md)、[RQ2](research/rq2/README.md)、[RQ3](research/rq3/README.md)、[研究问题](docs/research/研究问题.txt)。
- 规格：涉及新能力、破坏性变更或架构调整时先读 `openspec/AGENTS.md`，再检查 `openspec/changes/` 和 `openspec/specs/`。

## 边界与免责声明

这是个人研究与模型决策仓库，不构成投资建议。数据源可能限流、延迟或缺失；回测存在样本、交易成本、停牌和涨跌停建模误差；研究产物中的历史统计不保证未来有效。任何实盘决策都必须独立核验最新公告、流动性、公司基本面、交易规则和风险承受能力。
