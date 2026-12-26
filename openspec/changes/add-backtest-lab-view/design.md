## Context

工作台运行在 Floatboat 模板提供的 Node 22 + React + SQLite 边界内；回测事实位于上级仓库的 `artifacts/backtest/`，文件命名和目录结构由已有回测脚本产生。

## Goals / Non-Goals

- Goals: 统一索引既有回测证据；让策略、窗口、风险指标和产物新鲜度可比较；保留 HTML 原报告的可读入口。
- Non-Goals: 在工作台内重新运行 Python 回测、编辑回测结果、连接券商或生成交易指令。

## Decisions

- Decision: 服务端扫描 JSON/HTML、`summary.json` 和 CSV，React 只消费 `BacktestLabResponse`。
- Decision: 以同步验收目标日作为 freshness 参照；报告文件修改日期早于目标日时标记 `stale`。
- Decision: HTML 路由只接受回测根目录下的单层 `.html` 文件名，并通过 `basename`/扩展名校验拒绝路径穿越。
- Decision: 指标缺失返回 `null`，前端显示占位符，不推断收益、回撤或交易数。

## Risks / Trade-offs

- 历史产物可能命名不一致，扫描器只接受明确日期后缀的根目录 JSON 和带 `summary.json` 的实验目录，减少误读但可能遗漏非标准产物。
- CSV 字段可能中英文混用，解析器保留两套列名映射；复杂带逗号字段不在当前统一窗口文件契约内。

## Migration Plan

无需数据库迁移；新增 API 和页面随现有工作台一起发布。旧页面和已有 SQLite 索引保持兼容。

## Open Questions

- 是否需要后续为实验矩阵增加按策略、窗口或指标的筛选；本次先保持完整只读列表。
