# Design: Repository Layout Refactor

## Context
本仓库已经同时承载三类内容：

- 可发布或可测试的 Python 代码：`src/mytrading`、`src/rq1`
- 个人研究与领域知识：`交易策略.md`、`交易系统/`、`RQ/RQ1`
- 可再生的运行产物与缓存：`data/`、`output/`、`reports/`

随着功能增加，根目录逐渐失去“导航入口”作用，新的文件被直接堆到顶层，路径约定也开始漂移。最明显的例子是 RQ1 工作区和 Web UI：前者文档、脚本和目录不一致，后者则保留了多处引用但实际目录已不存在。

## Goals
- 让顶层目录职责一眼可见。
- 让源码路径、研究工作区路径、生成产物路径不再混用。
- 让 README、CLI 默认值、脚本和实际文件树保持一致。
- 在不重构核心业务模块的前提下，降低后续继续演化的混乱度。

## Non-Goals
- 不做业务架构重写。
- 不改变 `data/` 的缓存语义和 OpenSpec 中的数据布局要求。
- 不重建 Web UI；当前缺失的 Web 代码只做一致性清理。

## Decisions

### 1. Keep Package Layout Stable
`src/mytrading` 和 `src/rq1` 保持原位。目录整理只针对顶层工作区和路径引用，不在本次变更中做包级别合并。

### 2. Separate Knowledge Docs From Root
根目录中文资料迁入 `docs/domain/`，保留文档内容，但不再把领域知识文件放在仓库根部。

### 3. Use `research/rq1/` As The Canonical RQ1 Workspace
`src/rq1` 代表源码包；`research/rq1/` 代表运行时的 README、cache、output 和 smoke output。两者名字可以相同，但职责必须分离。

### 4. Use `artifacts/` For Non-Data Outputs
`data/` 继续保留给市场数据缓存。回测、选股、组合快照、研究报表等输出统一迁入 `artifacts/`，避免 `output/` 与 `reports/` 并存。

### 5. Treat Missing `web/` As The Current Truth
当前仓库没有 `web/` 目录，因此：
- 文档中不应继续宣传 `web/frontend`、`web/backend`
- 打包和测试配置不应继续引用 `web`
- CLI 中如保留 `web` 入口，必须改为与现状一致；否则直接下线

## Target Layout
```text
.
├── src/
│   ├── mytrading/
│   └── rq1/
├── tests/
├── configs/
├── scripts/
│   ├── ops/
│   ├── backtest/
│   └── research/
├── docs/
│   ├── user/
│   ├── dev/
│   ├── domain/
│   └── research/
├── research/
│   └── rq1/
├── data/
├── artifacts/
├── third_party/
├── openspec/
└── .github/
```

## Migration Plan

### Phase 1: Move Docs And Scripts
- 先迁移根目录文档和独立脚本。
- 更新 README 与文档链接。
- 此阶段不改动数据目录。

### Phase 2: Unify RQ1 Workspace
- 移动 `RQ/RQ1` 到 `research/rq1`
- 修改 RQ1 CLI 默认路径与 PowerShell 脚本
- 更新 README 和 OpenSpec 文档中的研究路径

### Phase 3: Consolidate Generated Outputs
- 将 `output/`、`reports/` 的默认目标改为 `artifacts/`
- 回测和选股命令默认写入新位置
- 统一 `.gitignore`

### Phase 4: Remove Broken References
- 清理缺失 `web/` 路径的文档和配置
- 修复 `pyproject.toml` 中错误的测试/打包路径
- 处理 CLI 中失效的 `web` 入口

## Risks / Trade-offs
- 目录迁移会打破历史命令习惯，因此必须同步更新文档和默认路径。
- 旧产物目录可能仍被手动脚本依赖，需要在变更说明里明确迁移影响。
- `mytrading web` 当前已经与代码树不一致，处理方式需要足够保守，避免留下半失效状态。

## Validation Strategy
- 用 `rg` 全仓搜索旧路径关键字，确认迁移后不存在悬空引用。
- 跑最小 CLI smoke test：`data sync`、`select`、`backtest`、`rq1 run`
- 确认 `.gitignore` 能覆盖 `data/`、`artifacts/`、`research/rq1/cache`、`research/rq1/output*`
