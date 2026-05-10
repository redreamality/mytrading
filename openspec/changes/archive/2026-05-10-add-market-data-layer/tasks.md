## 1. Data Layout & Policy
- [x] 1.1 定义 `data_root`（默认 `./data`，支持通过环境变量或 CLI 覆盖）
- [x] 1.2 明确数据目录分区（kline / snapshots / meta），并更新 `.gitignore` 默认忽略全量行情数据
- [x] 1.3 定义统一的 CSV schema（字段、类型、日期格式）与“允许额外列但消费者忽略”的约定

## 2. Seed / Reuse Existing Data
- [x] 2.1 提供一次性导入命令：从 `StockTradebyZ/data` 拷贝历史 CSV 到 `data_root` 的新目录结构
- [x] 2.2 实现 legacy 数据导入/映射（flat `000001.csv` → 新目录结构），避免重复抓取
- [x] 2.3 在 provenance 中记录导入来源（源路径/导入时间/覆盖范围/行数）

## 3. Market Cap Snapshots & Universe
- [x] 3.1 落盘市值快照（`mktcap_YYYYMMDD`），并支持“近期复用”避免重复抓取
- [x] 3.2 实现股票池筛选（min/max mktcap、可选排除创业/科创/北交所）并可复现（记录筛选参数与快照日期）

## 4. Kline Fetch & Incremental Update (Refactor From StockTradebyZ)
- [x] 4.1 将 `StockTradebyZ/fetch_kline.py` 拆分为可测试模块（数据源适配、增量合并、质量检查、失败处理、CLI）
- [x] 4.2 迁移并保留核心功能：并发抓取、增量更新、数据质量检查、失败列表与重试
- [x] 4.3 执行数据源政策：本地 `data_root` 优先 → mootdx → akshare；禁止 tushare（移除选项/依赖/调用）
- [x] 4.4 为输出数据写入 provenance（source、拉取时间、min/max date、rows、参数快照）

## 5. Validation
- [x] 5.1 单元测试：路径解析、日期解析、增量更新边界（last_date 覆盖策略）、合并去重与排序稳定性
- [x] 5.2 smoke test：用少量股票 + 短日期范围跑通抓取 → 落盘 → 再次运行验证“命中缓存不重复抓取”

## 6. Docs
- [x] 6.1 更新 `README.md`/`docs/domain/交易系统规划.md`：数据目录规范、如何复用 `StockTradebyZ/data`
- [x] 6.2 补充运行示例与常见故障排查（数据源不可用、缺失日期、失败列表处理）
