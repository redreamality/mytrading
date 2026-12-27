# Change: Add the read-only research cockpit workbench

## Why

mytrading 已有同步验收、选股、收盘决策、模型组合和 RQ 研究产物，但事实分散在 `data/`、`artifacts/` 和 `research/`。需要一个只读控制面，把日期、质量门、运行血缘和过期状态放在同一入口，避免把静态文件误读成当前交易状态。

## What Changes

- 增加独立的 `workbench/` Floatboat workbench 子项目，使用 Node + React + SQLite 模板运行。
- 扫描既有同步验收、选股、决策、模型组合和 RQ1/RQ2/RQ3 产物，形成 overview、数据健康、研究中心和工作区卫生视图。
- 在工作台自己的 SQLite 中保存只读扫描索引和运行账本；不复制或修改市场数据，不启动 Python 交易命令，不连接券商。
- 明确区分数据验收、选股、红层、决策和模型组合的 `passed`、`blocked`、`stale`、`unknown` 状态。

## Impact

- Affected specs: `research-cockpit-workbench`（新增）。
- Affected code: `workbench/app/src/`、`workbench/app/migrations/`、`workbench/app/manifest.json`。
- Existing Python strategy, data and decision behavior remains unchanged.
