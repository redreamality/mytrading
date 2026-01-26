# Proposal: add-market-data-layer

## Why
当前仓库已落地 RQ1 研究流水线，但尚缺少可复用、可扩展的数据层基础设施。随着后续选股/信号/回检/展示逐步增加，如果没有统一的数据落盘与获取策略，将面临：
- 重复抓取、浪费时间与接口额度（你已在 `StockTradebyZ/data` 有大量历史数据）。
- 数据文件混放导致互相干扰（同名覆盖、不同口径混用、难以复现）。
- 各研究/策略各自实现数据获取，维护成本高、质量不一致。

本变更先把数据层打稳：统一本地数据目录治理、K 线抓取/增量更新、来源记录与复用策略，并对齐仓库硬约束（mootdx 优先、akshare 兜底、禁止 tushare）。

## What Changes
- 定义 `./data` 下的**数据治理目录结构**（K线/快照/元数据分离），确保互不干扰。
- 引入“本地已有数据优先”的读取/落盘约定，支持从 `StockTradebyZ/data` **复用历史 CSV**（避免重复抓取）。
- 参考 `StockTradebyZ/fetch_kline.py` 的稳定逻辑，重构为本仓库的可维护实现（模块化 + 可测试），并**保留核心功能**：
  - 股票池筛选（市值过滤、可选排除创业/科创/北交所）
  - K线抓取（默认增量更新、并发、数据质量检查、失败列表与重试）
  - 统一输出 schema 与 provenance（来源/拉取时间/覆盖范围）
- 严格执行数据源政策：**本地/已有数据优先 → mootdx → akshare**；**不得使用 tushare**。

## Scope (MVP)
- 市场：A 股个股（代码 6 位）。
- 频率：日线（后续再扩展 60m/15m 等）。
- 复权：默认前复权（qfq），并允许配置。
- 存储：CSV（先对齐 `StockTradebyZ/data` 的既有格式，后续如需再引入 Parquet）。
- 数据治理：`./data` 下细分目录；默认不提交全量行情到 Git。

## Out of Scope (for this change)
- 分钟级别/逐笔等高频数据。
- 基本面数据、财报、公告、资金流等。
- 行业成分映射/板块成分聚合（先把“行情数据层”打牢）。

## Assumptions & Risks
- `StockTradebyZ/data` 属于本机路径，CI 环境不可用：需要设计“可选的 seed/import”机制；CI 跑批可走网络抓取与本仓库 `./data` 缓存。
- 数据量较大：默认应通过 `.gitignore` 避免把全量行情提交到仓库；网页展示只使用聚合产物。
- 数据源稳定性：mootdx/akshare 可能波动，需保留 fallback 与失败列表。

## Deliverables
- `./data` 目录治理规范（落盘路径、命名、schema、元信息）。
- 可复用的 K 线获取/增量更新入口（命令/脚本），可从 `StockTradebyZ/data` 复用历史数据。
- 数据来源与覆盖范围记录（provenance），支撑复现与排错。

## Decisions (approved)
- **禁止 tushare**：绝对硬约束；本仓库数据层不得引入 tushare 依赖、不得提供 tushare 数据源选项、不得调用 tushare 相关接口。
- 复用 `StockTradebyZ/data`：采用**一次性导入/拷贝**到 `mytrading/data`（之后的读取/增量更新均以 `data_root` 为准）。

## Open Questions (for approval)
1) `./data` 新目录结构是否允许对 `fetch_kline.py` 的输出路径做破坏性调整（建议：允许，并提供 legacy 导入以避免重复抓取）？
