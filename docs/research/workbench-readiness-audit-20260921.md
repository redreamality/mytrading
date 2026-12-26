# mytrading 工作台准备度审计

审计日期：2026-09-21<br>
审计范围：本地仓库源码、配置、OpenSpec、现有 `data/`、`artifacts/`、`research/` 产物，以及 `floatboatai/floatboat-workbench-template` 的 main 提交 `dd7257d`。

这份报告回答两个问题：这个仓库实际在做什么，以及工作台应该围绕哪些事实、流程和状态组织。它不把工作台当成新的交易引擎，也不把当前静态报告误认为连续运行系统。

## 1. 系统定位和边界

`mytrading` 是一个面向 A 股日频数据的个人交易研究与收盘决策系统。它维护本地行情与财报数据，运行选股策略和因子，使用事件回测验证假设，并在收盘后生成下一交易日的模型组合计划。

当前明确边界如下：

- 输出是研究结果、买入候选、模型组合和次日计划，不是券商委托。
- 不连接券商，不自动下单，不做盘中或分钟级交易。
- 市场数据以本地缓存为先，行情主源为 `mootdx`，`akshare` 等作为项目内回退，禁止 `tushare`。
- 生产事实以源码、策略注册表、`configs/strategies.json` 和机器产物为准；文档只解释事实。
- 新能力或架构调整要先走 OpenSpec；当前仓库还没有“工作台” capability。

因此，工作台的角色应是研究和日终决策 cockpit：发现数据问题，编排已经存在的 Python 流程，串起运行血缘，解释候选与动作，并浏览回测和研究证据。它不应复制一套策略计算或伪造实盘状态。

## 2. 仓库实际工作流

主流程可以压缩为下面的 DAG：

```mermaid
flowchart LR
    A[市值快照 / 股票池] --> B[日线、指数、0AMV、财报、板块同步]
    B --> C[数据质量与目标日验收]
    C -->|可运行| D[策略选股]
    D --> E[结构化交易候选]
    E --> F[收盘决策]
    F --> G[模型组合状态]
    G --> F
    D --> H[事件回测 / 信号研究]
    H --> I[策略证据]
    J[RQ1 / RQ2 / RQ3 研究] --> I
    C --> J
```

### 2.1 数据同步和验收

入口是 `uv run python -m mytrading data sync --daily|weekly|quarterly|all`，或 `scripts/ops/run_data_sync.py`。调度器分三阶段：

1. 先抓取市值快照，建立可复现股票池。
2. 并行同步个股日线、指数、0AMV、财务和板块数据。
3. 依赖日线后生成周线。

数据资产落在 `data/`，包括：

- `kline/cn-equity/day/{qfq,hfq,none}/` 和周线；
- `index/` 指数日线；
- `snapshots/cn-equity/mktcap/` 市值快照；
- `active_market_value/` 0AMV；
- `financial/`、`financial_quarterly/` 财报；
- `sector/` 行业和成分；
- `meta/provenance.json`、`meta/failed_stocks.txt`。

同步命令的退出码和 `SyncReport` 只说明任务层是否结束，并不能证明目标日期完整。真实验收还要核对：

- 市值快照日期和股票池数量；
- K 线目标日覆盖率、明确的停牌/无成交股票和无法解释的缺口；
- 7 个常用指数的首尾日期；
- 0AMV 是否覆盖目标日；
- 股票池内失败代码、重试和黑名单；
- provenance 中的 source、requested end、max date 和更新时间。

截至本次审计，`artifacts/automation/sync/20260921/final_data_verification.json` 给出的目标日验收为 `ok=true`：市值快照 5,565 行、股票池 3,293 只，K 线覆盖 3,286 只，另有 7 只被标记为已核验无成交；7 个指数均到 2026-09-21，0AMV 也到 2026-09-21，股票池内失败代码为 0，无法解释的缺口为 0。这说明目标日数据门通过，但不等于后续选股和决策已经运行。

当前实现的关键缺口是：同步报告没有统一 `run_id`，没有持久化为标准运行记录，也没有把覆盖率、失败列表、市场状态可用性和“选股是否可运行”拆成独立质量门。

### 2.2 选股

入口是 `uv run python -m mytrading select`。策略通过 `src/mytrading/strategies/registry.py` 注册，配置和启用状态在 `configs/strategies.json`。当前配置启用：

- `bbi_kdj`；
- `bbi_kdj_line_lifecycle`；
- `bbi_short_long`；
- `zhixing_b2_key_k`。

注册表中还有大量默认关闭、只用于研究或辅助确认的策略。选股既有逐票路径，也有 `precompute_signals` 批量路径；仓库已经用统一知行黄白线门槛约束两条路径：`ZXDQ > ZXDKX` 且收盘价高于黄线，历史不足时阻断。部分策略还可以叠加 0AMV 红层 gate。

默认产物是：

```text
artifacts/selection/YYYYMMDD/{strategy}.json
artifacts/selection/YYYYMMDD/summary.json
artifacts/selection/selection_result_YYYYMMDD.csv
```

这里的候选仍是研究/决策输入，不是成交。工作台要展示策略、日期、数据版本、股票池、分数、因子命中、止损锚点、盈亏比和过滤原因，尤其要把“形态命中但被市场 gate 阻断”和“形态根本未命中”区分开。

选股执行还有两个容易被文件目录掩盖的事实：实例化或 future 执行失败目前主要写日志，可能不会进入 `summary.json`；当没有 consolidated 候选时，`selection_result_YYYYMMDD.csv` 可能根本不生成。因此工作台不能用“目录里有文件”推断成功，必须为每个策略记录 `running`、`succeeded`、`no_signal`、`failed` 和异常信息。

### 2.3 收盘决策和模型组合

入口是 `uv run python -m mytrading decision --date today`。流程读取：

1. 当日行情，并按配置重新实例化策略生成候选；
2. 上一个决策日的模型组合状态；
3. 红层市场状态，可来自手工参数、JSON 输入或 0AMV。

决策引擎先评估现有持仓的止损、时间和黄色层生命周期，再排序候选，执行现金、最大持仓数、目标仓位和红层暴露约束，输出 `buy`、`sell`、`trim`、`hold`、`skip` 动作。

当前 `decision` CLI 并不天然读取 `artifacts/selection/` 的 CSV/JSON，而是重新计算候选。工作台的 lineage 必须把 `selection_run` 和 `decision_run` 的输入引用分开，并显示两者的策略配置、数据 as-of 和红层是否一致；不能把同一天的两个目录默认合并成一条流水线。

还要显示红层来源差异：`select` 只对配置启用 gate 的策略消费 0AMV 等输入，而 `decision` 默认使用 `neutral/manual`，除非显式传入 JSON 或 CLI 参数。相同交易日可能因此得到不同的新开仓许可，必须有一致性告警。

模型组合的日期语义也要保留：决策包的 `plan_for` 是下一交易日，但 `ModelPosition` 使用决策日和收盘参考价保存模型状态，`pricing_basis` 为 `close_reference`，没有真实 T+1 成交回报。工作台应分别标记 signal、plan、model position 和未来的 filled/execution，不能把模型组合卡片写成真实持仓。

候选容量截断需要可解释。当前候选通常按 `(-score, code, strategy_name)` 排序，legacy 策略的 score 可能都是 0；达到 `max_positions` 时，前几只可能只是代码字典序占位。工作台应显示 score 分布、`legacy_adapter` 标记和容量截断原因，并提示“容量选择不等于强信号排名”。

产物是：

```text
artifacts/decision/YYYYMMDD/decision.json
artifacts/decision/YYYYMMDD/review.md
artifacts/portfolio/model_state_latest.json
artifacts/portfolio/history/state_YYYY-MM-DD.json
```

决策包已经具备工作台所需的大部分解释字段：候选、动作理由、因子快照、初始止损、退出计划、市场状态、警告和结果状态。模型组合与真实券商账户隔离，工作台必须沿用这个边界。

当前连续性明显不足：`artifacts/selection/` 的按日期产物最新为 2026-09-16，而 `artifacts/decision/` 和 `model_state_latest.json` 的最新状态仍是 2026-04-09。工作台必须把这个缺口显示为“决策状态过期/链路断档”，不能只显示某次历史决策内容。

### 2.4 回测和策略实验

入口是 `uv run python -m mytrading backtest --strategy ...`。回测引擎是事件驱动的：T 日收盘计算信号，默认 T+1 开盘成交，保留滑点、佣金、涨跌停、停牌、现金、持仓容量和退出规则。

默认组合语义包括：初始资金 100,000、最多 5 个持仓、单票初始资金的 20%、默认持有 5 个交易日。`--research-signal-mode` 只用于判断信号和退出逻辑本身，放开现金和容量约束，不能与正式组合结果混为一谈。

一次回测产出 JSON 和 HTML，包含配置、交易、每日记录、权益曲线和指标。工作台应保存配置哈希、数据快照、执行语义、研究/正式模式、窗口类型（Dev/OOS/Holdout）、父实验和报告路径，否则不同矩阵结果无法可靠比较。

仓库的 `scripts/research/` 有大量参数矩阵、诊断、修复、等待和 dashboard 脚本。它们覆盖面很广，但多数是人工按日期运行，缺少统一实验登记、依赖 DAG、运行状态和失败恢复。

### 2.5 RQ1、RQ2、RQ3 研究

三个 RQ 是独立于生产选股的研究流水线，代码在 `src/rq1/`、`src/rq2/`、`src/rq3/`，输入缓存和输出在 `research/rq*/`。

| 研究 | 实际问题 | 关键方法 | 工作台判定重点 |
| --- | --- | --- | --- |
| RQ1 | 上证 MA 上行区间内申万一级行业相对强弱峰值顺序 | `MA(5)>MA(20)` 区间、行业超额峰值、Top-K 汇总 | 区间定义、行业覆盖、描述性研究，不自动晋级策略 |
| RQ2 | 涨价公告后的财报印证和事件收益 | 公告→行业/股票→4-8 季财报→估值→事件研究→严格 OOS | 披露可见性、公告/K 线 gap、严格 walk-forward、no-signal |
| RQ3 | 财报改善和股价拉伸的中长期相对收益 | 披露锚点、8 条信号、拉伸四分位、D+60~720 forward | 只引用 `clean_*.csv`，检查覆盖、年份/OOS 和过度拉伸 |

现有研究产物整体早于当前行情：RQ1 完整结果最近为 2026-01-25，RQ2/RQ3 主要结果为 2026-05-29。工作台应显示“产物日期”和“数据截止日”，不能把研究结论卡片当作当前市场扫描。

研究卡片还要以运行元数据和源码口径为准。RQ1 要显示每个上涨区间的有效行业数和前向填充比例；RQ2 要显示公告与首个可成交日覆盖；RQ3 只允许引用 `clean_*.csv`，并显示信号列表、schema 和生成版本。文档或旧 CSV 中的信号数量、参数和结论不能直接当作当前事实。

## 3. 仓库规模和工作区信号

本次只读统计包含缓存、生成文件和历史产物，数量用于说明工作台需要索引能力，而不是要求全部载入页面：

- `data/` 约 39,286 个文件、2.7 GB；
- `research/` 约 6,062 个文件、167 MB；
- `artifacts/` 约 5,015 个文件、1.1 GB；
- `scripts/research/` 约 258 个文件；
- `docs/research/` 约 102 个文件。

当前工作区还有大量未提交修改、临时 PDF/HTML、日期化脚本和 provenance 临时文件。工作台应提供工作区卫生视图，把“未提交变更”“临时文件”“最近产物”“过期产物”作为审计信息；它们不能被误认为生产结果。

## 4. 工作台必须建模的对象和状态

工作台不应只做文件浏览器。建议在 SQLite 中建立轻量索引和运行账本，市场事实仍由 `data/`、`artifacts/` 和 `research/` 保留。

### 4.1 核心对象

1. **Run**：命令、参数、开始/结束时间、状态、`run_id`、父运行、代码版本、工作区路径、输入引用、输出引用和日志。
2. **DataAsset**：数据集类型、路径、source、首尾日期、行数/文件数、频率、复权方式、provenance、freshness 和质量标记。
3. **QualityCheck**：schema、覆盖率、排序/唯一性、OHLC 关系、失败代码、无成交核验、0AMV 可用性和是否允许下游运行。
4. **UniverseSnapshot**：市值快照日期、过滤参数、股票数量、来源和覆盖率。
5. **StrategyDefinition**：注册名、别名、enabled、参数版本、因子/gate 依赖、生产/研究状态和最近证据。
6. **SelectionRun / SignalCandidate**：选股日期、策略、股票池和数据引用、因子快照、理由、止损/目标、评分，以及 `new/watch/selected/blocked/skipped/expired` 状态。
7. **MarketRegime**：来源、标签、分数、暴露上限、as-of 日期、是否允许新开仓，以及缺失/阻断原因。
8. **DecisionRun / DecisionBundle**：输入状态、候选、动作、警告、计划日期和结果组合状态。
9. **ModelPortfolioSnapshot / Position**：现金、权益、仓位、股数、成本、当前价、收益、入场上下文、生命周期、止损和状态。
10. **BacktestExperiment / Report**：策略配置、窗口、模式、成本/成交语义、数据快照、指标、交易、曲线、OOS 级别和状态。
11. **ResearchQuestion / ResearchRun / ResearchArtifact**：问题、假设、方法口径、可见性规则、样本、运行参数、clean 产物、结论和限制。
12. **ArtifactReference**：路径、类型、生成 run、更新时间、是否当前、是否可读、相关实体和链接。

### 4.2 状态不能压成一个布尔值

数据和工作流至少要分别表示：

- `task_success`：命令或任务是否正常结束；
- `data_coverage`：目标日期和股票池覆盖是否足够；
- `failed_codes`：是否存在未处理失败；
- `market_regime_available`：红层输入是否可用；
- `selection_runnable`：当前数据和门禁是否允许选股；
- `selection_completed`：选股是否真正产出；
- `decision_fresh`：决策是否基于当前候选和上一个连续状态；
- `portfolio_continuous`：模型组合状态是否可沿时间重放。

推荐的运行状态为 `queued → running → succeeded|failed|blocked|stale|cancelled`。`succeeded` 只表示该运行完成；质量不通过时应为 `blocked` 或带质量警告的 `succeeded`，不能让绿色状态掩盖事实。

## 5. 首版信息架构

### 5.1 总览

按目标交易日显示一条收盘工作流时间轴：数据同步、质量验收、选股、市场状态、决策、模型组合。首屏应直接回答：

- 最新可用交易日是什么；
- 数据是否足够运行；
- 有多少候选，多少被 gate 阻断；
- 决策是否为当前日，组合状态是否连续；
- 哪些研究/回测结果已经过期；
- 当前是否有需要人工处理的失败队列。

### 5.2 数据健康

按数据集展示首尾日期、来源、更新时间、覆盖率、失败数、provenance 和质量门。同步详情拆出阶段、任务、消息、耗时和重试记录；目标日验收同时展示市值、K 线、指数、0AMV、失败代码和无成交核验。

这页应优先读取 `artifacts/automation/sync/YYYYMMDD/` 的 JSON 证据，并在缺少持久化 SyncReport 时明确显示“只有控制台报告”。工作台不能只读取某个退出码。

### 5.3 收盘工作流

提供按日期的可重放视图：

```text
数据验收 → 选股运行 → 候选池 → 红层状态 → 持仓评估 → 动作分配 → 次日计划
```

候选详情要能追溯到策略、因子命中、入场上下文、初始止损、过滤原因和数据日期。动作详情要区分模型计划和真实成交。

### 5.4 候选与模型组合

候选页支持按日期、策略、股票、signal family、gate 状态和盈亏比筛选；组合页显示现金、权益、目标权重、持仓生命周期、止损/退出计划和状态历史。模型组合必须有“状态日期”和“来源决策 run”标签。

### 5.5 回测实验室

以实验而非孤立 HTML 文件为单位展示：策略、参数、数据快照、窗口、研究模式、交易语义、指标、交易明细、最差窗口和与基线的差异。研究信号模式和正式容量约束要有明显视觉区分。

### 5.6 研究中心

RQ1/RQ2/RQ3 每个研究问题显示假设、最近运行、数据截止、方法防穿越规则、样本覆盖、OOS/no-signal 证据、clean 产物和限制。只把可复现运行标成“证据”，把手工逐股调研和静态笔记标成“研究材料”。

### 5.7 产物和工作区卫生

提供全局产物目录、run lineage、过期检测、未提交变更和临时文件列表。文件路径应由仓库扫描得到，避免在 UI 中复制过期文档里的路径。

## 6. 与 Floatboat workbench template 的适配

模板 main `dd7257d` 的真实交付模型是：Node 22.16+、pnpm 10.22、React 页面、Node HTTP 服务、SQLite、本地预览和 `.fbworkbench` 源码包。starter 页面只有 `/api/app` 和空状态，业务流程必须在 `app/src/` 中实现。

模板约束适合做“控制面”，但不适合把现有 Python 市场数据整体搬进去：

- React 只能通过 `page.fetch('/api/...')` 访问业务 API；Node、SQL 和 Host SDK 留在服务端。
- SQLite 适合保存工作台的运行索引、状态、偏好和操作记录；不应复制 `data/` 市场事实。
- Node 服务可通过受控子进程调用 `uv run python -m mytrading ...`，但必须明确仓库路径、命令白名单、日志、超时、取消和失败状态。
- 模板导出的 `.fbworkbench` 不包含 Python 环境、`uv.lock`、现有 `data/` 和预览数据库。全量市场数据应作为外部资源/绑定，或先只提供本地 cockpit；不能把几 GB 数据偷偷打进包。
- `resources` 使用逻辑资源 ID 和相对路径；外部数据绑定缺失时必须显示 unconfigured/只读状态。
- 模板提供 `trackTask` 和 `_workbench_tasks`，但业务运行仍应在自己的表中保存稳定 operation ID；外部命令或 Host 写操作要按原 ID 做重试和重放。
- `workbench:check`、`pnpm test`、`pnpm dev` 和 `pnpm run package` 是工作台自身的验证链，不能代替 Python focused tests 或真实市场数据验收。

推荐的深模块 seam 是一个服务端 `ResearchCockpit` 模块：

- 接口只暴露“读取概览、读取数据健康、读取运行、读取候选/决策/组合、启动受控运行、读取日志”这些少量能力；
- Python CLI、JSON/CSV/HTML 产物扫描和 SQLite 适配器都藏在 implementation 中；
- React 只消费稳定的序列化契约；
- 未来若从本地子进程换成远程 runner，只替换 adapter，不改页面和业务语义。

这样可以让工作台接口保持较小而实现较深，避免把每个 Python 脚本的参数直接铺到页面上。

## 7. 分阶段实施建议

### Phase 0：只读目录和运行账本

先实现工作台自己的 SQLite schema、文件扫描和状态计算，不启动 Python 命令，不修改 `data/`。完成：

- 产物目录和路径索引；
- 数据集 freshness/coverage 读取；
- 选股、决策、组合和研究产物的日期识别；
- stale、缺口、未提交和临时文件告警；
- 总览、数据健康、收盘链路和研究中心只读页面。

这是风险最低、最能验证信息架构的一步。

### Phase 1：统一每日运行记录

为 `sync → select → decision` 增加工作台侧 run ledger 和父子关联。先通过包装器捕获命令、参数、输出、退出码和关键 JSON 产物；不要立即改写 Python 数据管线。把“任务完成”和“质量门通过”分开记录。

### Phase 2：受控编排

在明确命令白名单、数据根目录、超时、取消和重试语义后，允许工作台启动短流程：目标日验收、选股、决策。每次运行生成稳定 operation ID，展示实时日志和最终产物链接。模板 HTTP 请求约 120 秒超时，全市场同步或回测必须采用“启动 job → 返回 jobId → 轮询状态/日志/产物”的异步接口。市场数据同步应先保持手动/CI 入口，避免工作台成为第二个不受控调度器。

### Phase 3：回测和研究实验登记

把现有回测 CLI 和 RQ CLI 包装成实验运行，登记配置哈希、窗口、数据快照、OOS 标签、产物和质量检查。优先做“运行和比较”，暂不在页面里重写矩阵脚本。

### Phase 4：可选 Host 能力

只有在本地 cockpit 稳定后，再考虑 Agent、Workflow、日历、自动化或连接服务。它们属于模板的 Host 集成能力，不能替代本地 Python 事实，也不能在未授权时显示伪成功。

## 8. 首版验收标准

首版工作台应满足：

1. 打开总览即可看到目标交易日、数据验收、最新选股、最新决策和组合状态的独立状态。
2. 能解释一次“为什么没有选股”：数据缺口、0AMV 缺失、策略无信号、gate 阻断和命令未运行要分别显示。
3. 任一候选可追溯到策略、参数、因子快照、数据日期、止损和过滤原因。
4. 任一决策动作可追溯到候选、先前组合状态、市场状态和风险约束。
5. 任一研究结论显示产物日期、数据截止日、OOS/no-signal/覆盖限制，并拒绝把旧污染文件标成当前证据。
6. 工作台重启后运行账本和用户偏好仍存在；不会修改或重建 `data/`。
7. Python 命令失败、超时、取消和结果未知都能在页面上区分；不会把进程退出码直接当成质量通过。
8. 在 360/768/1280 像素宽度、中文长文本、加载/空/错/过期状态下可读；宽表只在自身区域滚动。

## 9. 当前不应直接做的事

- 不把 `.fbworkbench` 当成包含整个 Python 项目和市场数据的部署包。
- 不把现有 `artifacts/` 目录直接当数据库；先建立带 run、时间和来源的索引。
- 不把 `select` 候选显示成真实持仓或已成交。
- 不把单次回测高收益显示成策略已验证。
- 不在工作台内部重新实现 K 线、因子、回测或 RQ 统计。
- 不在没有 OpenSpec 提案和批准前改造仓库架构或新增正式业务能力。

下一步最合适的是为“只读工作台目录、运行账本和质量门”创建一个 OpenSpec change，先实现 Phase 0，再根据真实页面使用情况决定是否开放受控编排。

## 10. 主要来源

- `README.md`
- `AGENTS.md`
- `openspec/project.md`
- `src/mytrading/cli_main.py`
- `src/mytrading/cli/data_sync.py`
- `src/mytrading/cli/select.py`
- `src/mytrading/cli/decision.py`
- `src/mytrading/close_decision/`
- `src/mytrading/backtest/`
- `src/mytrading/market_data/`
- `configs/strategies.json`
- `docs/daily-ops.md`
- `research/rq1/README.md`
- `research/rq2/README.md`
- `research/rq3/README.md`
- `artifacts/automation/sync/20260921/final_data_verification.json`
- `artifacts/selection/`
- `artifacts/decision/`
- `artifacts/portfolio/`
- `floatboatai/floatboat-workbench-template` main `dd7257d`：`README.md`、`app/REQUIREMENTS.md`、`app/ENGINEERING.md`、`app/DESIGN.md`、`app/manifest.json`、`sdk/runtime.mts`、`docs/platform.md`、`.agents/skills/floatboat-workbench/SKILL.md`
