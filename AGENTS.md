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
