# 仓库协作说明

## 必须遵守
- 使用中文沟通，Python 依赖与命令统一走 `uv`
- 设计原则遵循 SOLID、GRASP、YAGNI
- 源码文件硬上限 200 行，测试文件硬上限 400 行；接近上限时先按单一职责拆分
- 注释只解释“为什么”，不要解释“代码在做什么”；不要写分节横幅，不要写重复函数签名的 docstring
- 文件名必须具体明确，禁止使用 `helpers`、`utils`、`common`、`misc`、`shared`
- 涉及新能力、破坏性变更、架构调整或提案时，先阅读 `openspec/AGENTS.md`；提案未批准前不要直接实现
- 市场数据默认根目录是 `data/`
- 非市场数据输出统一放在 `artifacts/`
- RQ1 运行工作区固定为 `research/rq1/`；`src/rq1/` 仅表示源码包
- 当前仓库不包含 `web/` 实现；不要在文档、配置、测试或 CLI 中继续引用 `web/`

## 仓库索引
- `src/mytrading/`：主交易系统源码
- `src/mytrading/cli/`：数据、选股、回测命令
- `src/mytrading/market_data/`：数据路径、抓取、同步、调度
- `src/mytrading/strategies/`：选股策略实现
- `src/mytrading/backtest/`：回测引擎与报告生成
- `src/mytrading/indicators/`：技术指标
- `src/mytrading/portfolio/`、`src/mytrading/position/`、`src/mytrading/stoploss/`：仓位与风控相关模块
- `src/rq1/`：RQ1 研究流水线源码
- `scripts/ops/`：数据导入、同步、检查脚本
- `scripts/backtest/`：回测辅助脚本
- `scripts/research/`：RQ1 研究脚本
- `docs/domain/`：交易原则与战法笔记
- `docs/dev/`：架构、API、开发文档
- `docs/research/`：研究主题说明
- `research/rq1/`：RQ1 README、cache、output、output-smoke
- `configs/`：策略与运行配置
- `tests/`：自动化测试
- `openspec/`：规格、提案、变更流程
- `data/`：市场数据缓存
- `artifacts/`：选股、回测、组合与研究产物
- `.github/workflows/`：CI 与定时任务

## 常用入口
- CLI 主入口：`src/mytrading/cli_main.py`
- RQ1 CLI：`src/rq1/cli.py`
- 文档入口：`docs/index.md`

## 已知命令避坑
- 全量 pytest 若发生命令超时，先用 `uv run pytest -q --durations=20` 定位慢测；不要在没有断言失败输出时直接判定为测试失败。
- 运行临时 Python 片段若要复用 `tests/conftest.py` 中的工厂函数，先设置 `PYTHONPATH=tests`，否则 `from conftest import ...` 会因 stdin 执行路径不含 `tests/` 而失败。
- OpenSpec 全量校验必须显式使用 `openspec validate --all --strict`；单独执行 `openspec validate --strict` 在非交互终端会报 “Nothing to validate”。
- pandas `DataFrame` 不能用于 `or`/`and` 等布尔判断；选择默认 DataFrame 时用显式 key 判断或 `is None` 判断，避免 `ValueError: The truth value of a DataFrame is ambiguous`。
- 用日终决策引擎追踪 `bbi_kdj` 生命周期时，不要假设一定会在本地数据截止日前闭合；当前决策引擎不强制回测里的 `holding_days` 退出，若要批量生成已闭合案例，优先从 backtest JSON trades 渲染轨迹或显式扩大追踪窗口。
- 读取不确定的源码文件前先用 `rg --files` 或 `rg -n` 定位真实路径；不要凭模块名猜路径，例如白线/黄线退出因子实际在 `src/mytrading/factors/yellow_layer.py`。
- 当前 shell 是 PowerShell 时，不要使用 Bash heredoc（如 `python - <<'PY'`）；改用 PowerShell here-string：`@' ... '@ | uv run python -`，或用简单的 `uv run python -c "..."`。
- Windows 路径包含 `【` 等特殊字符时，不要把路径硬编码进通过管道传给 Python 的脚本；先用 PowerShell `Resolve-Path -LiteralPath ...` 写入环境变量，再在 Python 中读取，避免路径被转成 `?`。
- 不要在 `C:\Users\Remy` 下递归搜索大型目录来找数据缓存；优先用 `git worktree list` 定位主工作树，或定向检查 `C:\Users\Remy\sensedeal\code\projects\personal\【investment\mytrading\data`。
- 全市场回测新策略前先确认策略实现了 `precompute_signals` 或先用小样本估算耗时；未预计算的知行形态策略可能 30 分钟仍跑不完，并可能留下 `uv run python -` 子进程，需要用 `Get-CimInstance Win32_Process` 定位后清理。
- 在 PowerShell 里写 `uv run python -c "..."` 时避免嵌套 f-string 和复杂引号转义；复杂脚本优先用 here-string 管道，命令参数和路径用环境变量传递。
- PowerShell here-string 管道到 Python 时不要把中文标的名/标题硬编码在脚本里，可能被转成 `?`；应让 Python 直接读取 UTF-8 源文件，脚本里只写 ASCII 控制逻辑。
- 解析 wiki/Markdown 表格时先处理转义竖线 `\|`，否则 `split("|")` 会把 `[[标的-名称\|名称]]` 拆坏，导致列索引和日期提取错误。
- 全市场多变体回测不要一次性跑过大的矩阵（例如 6 变体 × 6 窗口会超过 1 小时并可能无输出）；先缩到关键 Dev/Holdout 窗口，脚本中每轮写 partial JSON，确认有效后再扩展。
- 多 worktree 仓库执行 `gh pr merge --delete-branch` 可能已完成远端合并，但本地因 `main` 被其他 worktree 占用而报 `fatal: 'main' is already used by worktree ...`；遇到此类失败先用 `gh pr view <id> --json state,mergedAt,statusCheckRollup` 确认 PR 状态，再按需单独删除远端分支。
- worktree 可能没有本地 `data/` 或 `artifacts/` 目录；列目录前先 `Test-Path -LiteralPath ...`，全市场回测用 `Resolve-Path -LiteralPath <主工作树data>` 写入 `MYTRADING_DATA_ROOT`，输出目录显式传 `--output artifacts/backtest`。
- 因子快照 dataclass 边界不要暴露 `numpy.bool_` / `numpy.float64` 等标量；返回前统一转成 Python `bool` / `float`，否则 `is True` 类断言和 JSON 报告可能失败。
- 不要假设 `origin/HEAD` 一定存在；若 `git symbolic-ref refs/remotes/origin/HEAD` 报不是 symbolic ref，直接用 `git branch -a --list` 或显式检查 `origin/main`。
- rebase 含 `AGENTS.md` 避坑区变更的分支时，常见冲突是主分支也追加了避坑规则；解决时保留两边新增条目，不要用整块覆盖。
- `DIF` 指标实现在 `src/mytrading/indicators/macd.py`，日终候选构建在 `src/mytrading/close_decision/candidate_builder.py`；读取前先定位，避免猜成 `dif.py` 或 `strategy_candidates.py`。
- 全市场 A 股月度回测会加载 5000+ 只股票，可能超过 5 分钟；需要完整结果时把命令超时设到 15 分钟左右，快速验证时显式加 `--limit`。
- 测试 `use_release_profit_lifecycle=False` 时只断言不会触发 `release_profit_trim`；其他黄色层规则（如黄线观察）仍可能合法触发，不应把返回值必须为 `None` 当作断言。
- 在 PowerShell here-string 里给 Python stdin 传中文字符串可能被替换成 `?`；生成中文说明文件时优先使用已有 UTF-8 文件、Unicode 转义或直接在 Python 内从 JSON 数据拼接，生成后用 `Select-String '?'` 检查乱码。
- Python dict 字面量里不要写未加括号的海象表达式作为 value（如 `'k': x := {...}`），这会触发 `SyntaxError`；需要时先单独赋值或写成 `'k': (x := {...})`。
- 策略逻辑改动后不要复用旧回测里的硬编码典型案例列表；应先重新按最新 backtest JSON 聚合 `code + buy_date + buy_price`，再挑样本，否则会因旧 case 不再存在而失败。
- 读取研究脚本或回测报告模块前先用 `rg --files` 确认真实路径；当前没有 `scripts/research/generate_stable_lady_typical_traces.py` 或 `src/mytrading/backtest/report_json.py`，报告入口在 `src/mytrading/backtest/report.py`。
- 在 Python f-string 中嵌入 CSS/JS 模板时，所有字面 `{}` 都必须双写；新增模板后先跑最小导入或目标测试，避免 `SyntaxError: f-string: single '}' is not allowed`。
- 测试内嵌 JSON 的 HTML 时，不要依赖 `json.dumps` 默认空格；需要精确断言时固定 `separators=(",", ":")`，或解析数据后断言。
- 用 Python `csv.DictReader` 读取行情 CSV 时默认使用 `encoding="utf-8-sig"`；部分文件带 BOM，直接用 `utf-8` 会把表头读成 `\ufeffdate` 并触发 `KeyError: 'date'`。
- 用 bundled Playwright 做本地 HTML 校验时，默认 Chromium 可能未下载；优先尝试 `channel="msedge"` 使用系统 Edge，除非明确需要安装 Playwright browsers。
- `node_repl` 是持久会话，顶层 `const` 名称会保留；重复验证脚本时用块作用域和唯一变量名，避免 `Identifier has already been declared`。
- 全市场回测在策略语义调整后可能超过 25 分钟；命令超时时先检查目标 JSON/HTML 的 `LastWriteTime`、解析 `generated_at` 并确认无残留 python 进程，避免误判为完全未生成。
- PowerShell `Get-Process python -ErrorAction SilentlyContinue` 在没有匹配进程时可能返回非零退出码；检查残留进程时用可容忍空结果的写法或把“无进程”视为正常状态。
- 日频同步可能出现 `mktcap/index` 成功但 `kline` 因退市、北交所或长期失败票返回非零；先看 `Sync Report` 的 ok/failed 数和目标日覆盖率，不要把部分失败误当作全量不可用。
- `fetch-kline --retry-failed-only` 即使全部失败也可能以 0 退出；必须解析输出中的 `failed=` 和 `data/meta/failed_stocks.txt`，不能只看退出码判断数据是否补齐。
- 当日选股必须要求股票存在选股日当天 K 线；只用 `<= select_date` 的最后一根历史 K 线会把停牌、退市或同步失败票混进当日信号。
- 在 PowerShell here-string 里写中文列名读取 CSV 可能变成 `????`；校验中文表头时优先用列索引、英文中间变量或脚本文件，避免 `KeyError: '????'`。
- 测试导入 `scripts/research/` 下的独立脚本时，不要假设 `scripts` 是可导入包；在测试中显式把目标脚本目录加入 `sys.path`，或把可复用逻辑移入 `src/` 包内，避免 `ModuleNotFoundError: No module named 'scripts'`。
- 知行双线指标实现文件是 `src/mytrading/indicators/zx_lines.py`；不要猜成 `zhixing.py`，读取前先用 `rg -n "compute_zx_lines" src/mytrading/indicators` 定位。
- 止损变体扩展到 8 个以上后，`scripts/research/compare_stable_lady_stop_methods.py` 全市场 6 个月组合回测可能超过 25 分钟；运行正式结果时将超时设置到 45 分钟以上，并在超时后检查输出目录和残留 `python` 进程，避免误判未完成。
- `git stash pop` 在 rebase 后可能因文档类文件冲突而以非零退出，并保留 stash；解决冲突后先 `git add` 标记，再在确认提交完成后手动 `git stash drop`，避免重复套用同一批改动。
- PowerShell 会把 `stash@{0}` 里的花括号当作特殊语法；执行 `git stash drop`、`git stash show` 等命令时把引用写成引号形式：`git stash drop 'stash@{0}'`。
- Codex 临时 worktree 可能没有 `data/` 缓存；全市场回测前先用 `Resolve-Path -LiteralPath <主工作树>\data` 显式传 `--data-root` 或环境变量，不要假设当前 worktree 的 `data\kline\...` 存在。
- 对比 `precompute_signals` 与慢路径时，测试交易日不要超过个股最后一根 K 线；默认慢路径会复用 `<= date` 的最后历史，而预计算通常要求当日精确命中，否则会出现“预计算少信号”的假失败。
- 已删除文件参与同一提交时，不要用普通 pathspec 单独 `git add <deleted-file>`；PowerShell/Git 会报 `pathspec ... did not match any files`，应使用 `git add -A` 或 `git add -u` 同步删除状态。
- PowerShell 中执行 Git 上游引用命令时要给 `@{u}` 加引号，例如 `git rev-parse --abbrev-ref --symbolic-full-name '@{u}'`，否则会被解析成 PowerShell 哈希字面量并报 `Missing '=' operator after key in hash literal`。
- 非交互 rebase 解决冲突后继续时，先设置 `$env:GIT_EDITOR='true'` 再执行 `git rebase --continue`，避免 Git 尝试打开编辑器卡住；若冲突集中在 `AGENTS.md` 避坑区，保留双方新增条目后再继续。
