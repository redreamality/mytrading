# mytrading 工作说明

这是一套面向 A 股、日频收盘后的个人交易研究与模型决策系统。它维护本地行情和财报数据，生成候选、回测和决策包；不连接券商、不自动下单。源码是行为事实，`README.md` 和 `docs/` 是使用与研究说明。

## 约束

- 使用中文沟通；Python 依赖、脚本和测试统一通过 `uv` 运行。
- 源码文件不超过 200 行，测试文件不超过 400 行；接近上限时按单一职责拆分。
- 注释只说明原因、外部约束或跨模块契约；不要写重复函数签名的 docstring 或分节横幅。
- 文件名要具体，不新增 `helpers`、`utils`、`common`、`misc`、`shared` 之类泛名文件。
- 市场数据只放 `data/`，非市场产物放 `artifacts/` 或对应 `research/<rq>/`；不要删除、清空或重建 `data/`。
- 不主动提交、推送、发布或修改远端状态，除非用户明确要求。

## 代码地图

- `src/mytrading/market_data/`：数据源、路径、缓存、校验、失败恢复和同步。
- `src/mytrading/indicators/`、`src/mytrading/factors/`：纯指标和可复用信号因子。
- `src/mytrading/strategies/`：`StrategyBase`、注册表、预计算和策略组合。
- `src/mytrading/backtest/`：T+1 撮合、成本、涨跌停、退出和报告。
- `src/mytrading/close_decision/`：候选契约、日终决策、模型组合和复盘。
- `src/rq1/`、`src/rq2/`、`src/rq3/`：三条独立研究流水线；运行工作区分别是 `research/rq1/`、`research/rq2/`、`research/rq3/`。
- `configs/strategies.json`：策略开关和参数；`src/mytrading/strategies/registry.py`：注册事实。

## 研究与正确性

- 研究任务先读对应 `research/rq*/README.md`、`HANDOFF.md` 和最新输出；结论必须能回到源码、配置或带日期产物。
- 任何回测或事件研究都要检查样本数、覆盖率、跨年份和 OOS；不得用未来财报、上市后价格或旧硬编码案例制造优势。
- RQ3 结论只引用 `research/rq3/output/*/clean_*.csv`；`MAX_ENTRY_GAP_DAYS=20` 是 look-ahead 防线。
- 策略逻辑改变时，保持 `precompute_signals` 与逐票路径等价并补 focused 测试；新策略默认在配置中关闭，先通过跨窗口验证。
- 需要反复调参、比较 Sharpe 或记录实验时，先读 `docs/autoresearch.md`，遵守 Dev1/Dev2/Holdout 和失败反思协议。
- 涉及新能力、破坏性变更或架构调整时，先读 `openspec/AGENTS.md` 并等待提案批准；文档、注释和现有行为修复可直接修改。

## 命令与环境

- 正确入口是 `uv run python -m mytrading ...`、`uv run python -m rq1 ...`、`uv run python -m rq2 ...` 或 `uv run python -m rq3.<module> ...`；不要用 `python -m mytrading.cli_main`。
- PowerShell 不使用 Bash heredoc；复杂临时脚本写入真实 `.py` 后执行。命令中 `python` 必须紧跟 `uv run`，避免被项目 hook 拒绝。
- 路径含 `【` 等字符时先用 `Resolve-Path -LiteralPath` 传给脚本；CSV 默认用 `utf-8-sig` 读取，JSON 不写 BOM。
- 全市场回测或抓取前先用 `--limit`/小窗口估算耗时；超时先检查输出更新时间和本轮 `uv/python` 进程，不要重复启动同一任务。
- 数据同步不能只看退出码：同时核对 Sync Report、`data/meta/failed_stocks.txt`、目标日覆盖率和文件首尾日期。

## 验证

```powershell
uv run pytest -q
uv run pytest -q --durations=20
```

新增或修改 Markdown 后至少检查链接目标、代码块命令和中文编码；修改源码后运行受影响的 focused 测试，再视风险运行全量测试。
