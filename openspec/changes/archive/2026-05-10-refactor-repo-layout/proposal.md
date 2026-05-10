# Proposal: refactor-repo-layout

## Why
当前仓库的顶层目录同时承载了源码、运行入口、研究资料、领域笔记、生成产物和历史草稿，已经出现几类明显问题：

- 根目录职责混杂：`main.py`、`run_backtest_2025.py`、`start.ps1`、`RQ/`、`data/`、`output/`、`reports/`、`交易策略.md` 等并列存在，难以快速判断哪些是源码、哪些是资料、哪些是产物。
- 路径约定漂移：文档和脚本大量引用 `RQ1/`，但实际目录是 `RQ/RQ1`；后续继续堆叠只会放大路径不一致问题。
- 失效引用未清理：`README.md`、`pyproject.toml`、`start.ps1`、`src/mytrading/cli/web.py` 等位置仍引用不存在的 `web/` 目录，导致文档和入口不可信。
- 产物目录重复：`output/`、`reports/`、`RQ/RQ1/output` 同时存在，语义重叠，难以制定统一的忽略规则和保留策略。
- 领域文档位置不合理：`交易策略.md`、`交易系统规划.md`、`网页展示原则.md` 与 `交易系统/` 更像长期知识库，不应继续停留在根目录。

在继续新增策略、研究和脚本前，需要先把仓库目录职责稳定下来，降低后续维护成本。

## What Changes
- 定义一套规范的顶层目录布局，区分源码、文档、研究工作区、脚本、数据缓存和生成产物。
- 将领域文档与战法笔记迁移到 `docs/domain/`，避免根目录继续堆积中文资料文件。
- 将研究工作区统一到 `research/rq1/`，保留 `src/rq1` 作为 Python 包，不再混用工作区路径与源码包路径。
- 将独立脚本迁移到 `scripts/ops/`、`scripts/backtest/`、`scripts/research/` 等子目录。
- 将非原始数据类生成结果统一归并到 `artifacts/`，明确 `data/` 只承担可再生市场数据缓存。
- 清理或下线当前仓库中所有指向不存在目录的路径引用，尤其是 `web/` 相关文档、测试路径和启动入口。

## Scope
- 顶层目录整理与文件迁移。
- 路径常量、默认输出目录、README/文档/脚本引用修正。
- `.gitignore` 与打包/测试配置同步更新。
- 对缺失实现的 Web UI 引用做一致性清理，使仓库状态与文档一致。

## Out of Scope
- 不重构 `src/mytrading/` 的业务模块边界。
- 不合并 `src/rq1/` 到 `src/mytrading/`。
- 不调整 `third_party/` 内第三方代码组织方式。
- 不修改 `data/` 的数据分区设计；本次只整理代码与资料目录，不改变数据层规范。
- 不恢复缺失的 Web 前后端实现；若后续仍需要 Web UI，应单独提交新提案。

## Breaking Changes
- **BREAKING**：RQ1 工作区默认路径将从历史的 `RQ1/` 或当前漂移状态 `RQ/RQ1` 统一为 `research/rq1/`。
- **BREAKING**：默认回测/选股/研究输出路径将从 `output/`、`reports/` 等旧目录统一迁移到 `artifacts/`。
- **BREAKING**：若仓库内不存在 Web 实现，则 `web/` 相关入口和文档将被移除或下线。

## Impact
- Affected specs: `repository-layout`
- Affected docs: `README.md`, `docs/cli.md`, `docs/backtest.md`, `docs/daily-ops.md`, `docs/dev/architecture.md`
- Affected code: `src/mytrading/cli_main.py`, `src/mytrading/cli/web.py`, `src/rq1/cli.py`, `main.py`, `run_backtest_2025.py`, `start.ps1`, `pyproject.toml`, `.gitignore`
- Affected paths: `RQ/RQ1`, `output/`, `reports/`, root-level Chinese docs, root-level helper scripts

## Assumptions
- 当前缺失的 `web/` 目录意味着 Web UI 实现并未随仓库保留，因此本次整理默认以“清理失效引用”为准，而不是补回整套 Web 工程。
- `data/` 仍然是默认 `data_root`，因为现有 CLI、文档和 OpenSpec 已围绕该目录建立约定。
