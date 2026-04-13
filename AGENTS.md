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
