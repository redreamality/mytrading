# Design: Market Data Layer（数据层打底）

## 1. Goal
为 mytrading 建立可复用的数据层能力，优先解决：
- **不重复抓取**：复用本地已有历史数据（`StockTradebyZ/data`），缺口再抓取。
- **数据治理**：`./data` 下按数据集分区，避免互相干扰。
- **可复现**：记录数据来源、覆盖范围与参数快照（provenance）。
- **对齐硬约束**：mootdx 优先、akshare 兜底、禁止 tushare。

## 2. Non-Goals
- 本次不引入复杂的数据湖/数据库（先从 CSV + 清晰目录结构开始）。
- 不做展示层/Pages 集成（展示只消费聚合产物）。
- 不做行业成分映射、资金面等扩展数据（后续按 RQ/策略增量）。

## 3. Data Layout（./data 目录治理）

> 目标：避免 `000001.csv`、`mktcap_*.csv`、失败列表、元数据等混放；不同数据集相互独立。

建议目录（MVP）：
- `data/kline/cn-equity/day/<adjust>/<code>.csv`
  - 例：`data/kline/cn-equity/day/qfq/000001.csv`
- `data/snapshots/cn-equity/mktcap/mktcap_<YYYYMMDD>.csv`
- `data/meta/provenance.json`
- `data/meta/failed_stocks.txt`

约定：
- `data_root` 默认 `./data`，允许通过环境变量或 CLI 指定（便于本地/CI 切换）。
- 全量行情数据默认 **gitignored**；仅提交小体积示例/聚合产物（如果需要）。

## 4. Canonical Schema（统一 K 线字段）
以“消费者最少假设”为原则，统一输出最小必需字段：
- `date`：交易日（建议 `YYYY-MM-DD`；落盘为 CSV 时可用 ISO 字符串）
- `open, high, low, close, volume`：数值列（float/int 均可，读取时转为数值）

兼容策略：
- 允许额外列存在（例如 `amount/turnover`），但下游读取只依赖上述最小集合。
- 从 `seed_dir` 导入时做一次标准化（字段映射、排序、去重、日期转换）。

## 5. Reuse Strategy（复用 StockTradebyZ/data）

### 5.1 背景
`StockTradebyZ/data` 已有大量 `000001.csv` 形式的历史数据；直接重抓既浪费时间也加大外部依赖风险。

### 5.2 MVP 方案（已确认）
采用**导入型 seed（复制到 data_root）**：
- 提供导入命令，将 `StockTradebyZ/data` 中的历史 CSV 按新目录结构导入到本仓库 `data_root`
- 导入后所有读取/增量更新均只依赖 `data_root`（CI 环境也可复用同一逻辑）

说明：
- 导入属于一次性迁移动作，不作为运行时的数据源选项（避免长期依赖外部路径）。

## 6. Data Source Policy（数据源优先级与禁用 tushare）
对任何需要联网抓取的数据：
1) 本地 data_root 已覆盖的文件（cache）
2) mootdx
3) akshare（兜底）
4) **禁止 tushare**

并且：
- 每次落盘/更新必须记录 provenance（source、拉取时间、覆盖范围、行数、关键参数）。

## 7. Incremental Update（增量更新策略）
目标：避免全量重写；同时避免“末日数据不稳定”导致的断档/重复。

推荐策略（与 StockTradebyZ 思路一致）：
- 若本地已存在 `code.csv`：
  - 读取最后日期 `last_date`
  - 增量抓取从 `last_date - 1 trading day` 开始（覆盖前一日，降低对齐风险）
  - 合并：保留旧数据中 `< new_start` 的部分 + 新数据；按 `date` 去重并排序
- 若不存在：按 `[start, end]` 全量抓取
- 质量检查：空值比例、关键列缺失、异常重复等（MVP 先保留最关键检查）

## 8. CLI / Script Shape（从 fetch_kline.py 重构）
重构目标：
- 保留现有 CLI 能力（筛选、抓取、并发、增量、失败重试），但把逻辑拆成模块可测试。
- 禁用 tushare（移除 datasource 选项与 import）。
- 输出路径按本仓库数据治理规范落盘。

## 9. Testing Strategy
- 单测优先覆盖纯函数/确定性逻辑：路径生成、日期解析、增量合并、schema 标准化。
- 少量网络 smoke test（可选）：限制股票数与日期范围，验证“首次抓取→二次命中缓存不抓取”。
