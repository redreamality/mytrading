# Change: 按数据、交易、研究和共享持仓基建组织工作台，追踪策略晋级

## Why

当前每日研究同时展示候选、调研、结算和计划，回测实验室另有研究优先级。使用者难以沿同一策略版本查清数据是否可用、策略是否经过样本外验证、计划是否成交。需要保留原始证据并明确每一步的责任边界。

## What Changes

- 数据模块回答哪些输入可用；交易模块回答当日信号、阻断原因和次日计划；研究模块组织 RQ、逐股证据、策略实验和晋级审查。
- 共享持仓基建为交易和研究提供同一套账户、成交、现金、持仓及净值事实，提供只读核对入口，隔离回测与模拟账本。
- 按策略版本追踪假设、可复现实验、样本外验证、模拟观察、人工批准、配置启用以及暂停和回退。研究推荐不授予交易权限。
- 保留原入口和只读边界。提案待 owner 批准；本次不实现界面、账本写入、策略启用或调度变更。

## Impact

- 增量规格：[工作台](specs/research-cockpit-workbench/spec.md)、[持仓证据](specs/position-evidence/spec.md)、[策略晋级](specs/strategy-promotion/spec.md)。
- 未来涉及 `workbench/app/src/` 及研究证据产出；以策略注册表和 `configs/strategies.json` 核对启用事实。沿用既有数据、日终决策和独立模拟账本。
- 衔接 `add-research-cockpit-workbench`、`update-research-evidence-desk`、`add-backtest-lab-view`、`add-overnight-plan-view` 与 `add-paper-execution-ledger`，不替代原有验收条件。
- 评审材料：[设计与待决事项](design.md)、[实施清单](tasks.md)。
