# Project Context

## Purpose
`mytrading` 是一个面向 A 股的个人量化研究与日终决策系统。当前仓库已经具备市场数据、选股、回测、仓位与止损基础能力，后续目标是稳定产出“收盘后生成次日交易计划”的决策结果，而不是先做自动下单闭环。

## Tech Stack
- Python 3.10+，依赖与命令统一使用 `uv`
- pandas、numpy、scipy、matplotlib、tqdm
- 市场数据源以 `mootdx` 优先，`akshare` 兜底
- pytest 作为测试框架，GitHub Actions 承担 CI 与日更任务

## Project Conventions

### Code Style
- 使用中文沟通。
- 设计遵循 SOLID、GRASP、YAGNI。
- 源码文件硬上限 200 行，测试文件硬上限 400 行；接近上限时先拆分职责。
- 注释只解释“为什么”，不解释“代码在做什么”；不要写分节横幅，不要写重复函数签名的 docstring。
- 文件名必须具体明确，禁止使用 `helpers`、`utils`、`common`、`misc`、`shared`。

### Architecture Patterns
- 主业务代码位于 `src/mytrading/`，按数据、策略、回测、仓位/风控、CLI 分层。
- 市场数据默认根目录是 `data/`；非市场数据输出统一放在 `artifacts/`。
- RQ1 研究工作区固定为 `research/rq1/`；`src/rq1/` 仅表示源码包。
- 当前仓库不包含 `web/` 实现；不要在文档、配置、测试或 CLI 中继续引用 `web/`。
- 新能力、破坏性变更、架构调整必须先走 OpenSpec 提案，再进入实现。

### Testing Strategy
- 默认使用 `uv run pytest -q` 运行自动化测试。
- 集成测试使用 `integration` marker 区分，默认不在常规测试中运行。
- 优先为可复现、确定性逻辑编写单测，再为跨模块流程补 smoke/integration 覆盖。

### Git Workflow
- 涉及新能力、架构调整或提案时，先阅读 `openspec/AGENTS.md`。
- 提案未批准前不要直接实现业务能力。
- 现有能力应通过 OpenSpec capability/spec 维护“当前真实行为”，新增能力通过 `openspec/changes/<change-id>/` 进入评审。

## Domain Context
- 市场与标的范围：A 股。
- 当前系统定位：选股/买入信号、回检/回测、静态展示；第一阶段不接券商、不做自动下单。
- 决策场景以“收盘后生成次日交易计划”为主，而不是盘中低延迟交易。
- 股票池、持有周期、止盈止损框架应尽量由策略自身定义，而不是写成全局硬编码。

## Important Constraints
- 数据源政策：本地数据优先，联网抓取时 `mootdx` 优先、`akshare` 兜底，绝对禁止 `tushare`。
- 任何新增“完整量化系统”能力都要优先补齐结构化决策底座，再叠加实盘账户、通知或自动执行。
- 日终决策产物应可复盘、可重跑、可解释，并落盘到 `artifacts/`。

## External Dependencies
- `mootdx`：A 股行情主数据源
- `akshare`：A 股行情与补充数据兜底来源
- GitHub Actions：CI、定时跑批、后续日终决策自动化
