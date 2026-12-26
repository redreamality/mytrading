## Context

工作台是仓库内的控制面，不是新的交易引擎。模板的 Node 服务运行在 `workbench/`，其工作目录的上一级是 mytrading 仓库；市场事实保留在原目录，预览 SQLite 存在 `workbench/.local/`。

## Goals / Non-Goals

- Goals: 只读扫描产物、计算质量门、持久化运行索引、展示过期和断档、提供可导入的 `.fbworkbench` 包。
- Non-Goals: 重算因子和回测、改写 Python CLI、同步市场数据、下单或显示真实券商持仓。

## Decisions

- Decision: 通过服务端 `repository` 扫描器和 `cockpit` 深模块提供少量稳定 API；React 只消费序列化契约。
- Decision: SQLite 只保存 `cockpit_runs` 与 `cockpit_artifacts`，同一产物按 `(kind, source_path)` 幂等更新。
- Decision: 运行日期取各产物自身事实日期；目标交易日只用于判定新鲜度，避免把过期决策伪装成当前运行。
- Decision: 数据健康优先读取 `final_data_verification.json`；RQ3 只索引 `clean_*.csv`，RQ2 认严格 walk-forward CSV/Markdown。

## Risks / Trade-offs

- 目录扫描仍依赖本地仓库可读性，导入后的 workbench 若没有资源绑定会显示未知或未配置。
- `git status` 是只读外部命令，若 Git 不可用则只缺少卫生计数，不阻断业务视图。
- 本阶段没有运行 Python 命令，运行账本描述已发现的产物而不是新的执行实例。

## Migration Plan

工作台迁移 `0002_cockpit_ledger.sql` 追加两张索引表。预览重启会自动应用迁移，已存在的模板元数据表不改动。未来 Phase 1 通过包装器增加异步运行记录，不改变现有数据目录。
