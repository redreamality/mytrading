# cn-equity-kline-ingestion Specification

## Purpose
TBD - created by archiving change add-market-data-layer. Update Purpose after archive.
## Requirements
### Requirement: Provide CN Equity Daily Kline Series
系统 MUST 能为指定 A 股股票代码在给定日期范围内提供日线 K 线数据，且至少包含 `date, open, high, low, close, volume` 字段。

#### Scenario: 获取日线 K 线覆盖指定日期范围
- **GIVEN** 用户指定 `code` 与日期范围 `[start_date, end_date]`
- **WHEN** 系统获取该股票日线 K 线
- **THEN** 返回数据必须包含 `date, open, high, low, close, volume`
- **AND** 返回数据必须按 `date` 升序排列并对 `date` 去重

### Requirement: Prefer Existing Local Data Before Fetching
系统 MUST 在联网抓取前优先使用本地 `data_root` 中已存在且覆盖范围满足需求的数据，以避免重复抓取。

#### Scenario: 本地数据已覆盖则不联网
- **GIVEN** 本地已存在覆盖到 `end_date` 的 `code` 日线数据文件
- **WHEN** 用户请求相同 `code` 的 `[start_date, end_date]`
- **THEN** 系统必须直接返回本地数据结果
- **AND** 系统不得触发联网抓取

### Requirement: Import Legacy Kline Data Into Data Root
系统 MUST 提供一次性导入能力，将外部 legacy 行情目录（例如 `StockTradebyZ/data`）中的历史 CSV 导入/拷贝到本仓库的 `data_root` 新目录结构中，并在导入时完成标准化（字段映射、日期转换、排序去重）。

#### Scenario: 一次性导入 legacy CSV
- **GIVEN** 用户提供 legacy 目录路径（例如 `StockTradebyZ/data`）
- **WHEN** 系统执行导入
- **THEN** 系统必须将 legacy CSV 拷贝/导入到 `data_root` 的规范路径下
- **AND** 系统必须对导入数据执行标准化（字段映射、日期转换、排序去重）
- **AND** 系统必须记录导入 provenance（来源路径、导入时间、覆盖范围、行数）

### Requirement: Enforce Data Source Policy And Prohibit Tushare
系统 MUST 遵循数据源优先级：本地 `data_root` → `mootdx` → `akshare`；并且系统 MUST NOT 使用 tushare。

#### Scenario: 数据源优先级与禁用 tushare
- **GIVEN** 本地 `data_root` 缺失所需数据
- **WHEN** 系统尝试获取数据
- **THEN** 系统必须按 “mootdx 优先、akshare 兜底” 的顺序尝试
- **AND** 系统不得调用 tushare 相关接口或依赖

### Requirement: Support Incremental Updates
系统 MUST 支持对已存在的股票数据文件进行增量更新，仅抓取缺失区间并合并到本地数据中。

#### Scenario: 增量更新并合并去重
- **GIVEN** 本地存在 `code` 数据，最大日期小于 `end_date`
- **WHEN** 用户请求更新到 `end_date`
- **THEN** 系统必须仅抓取缺失区间（允许向前覆盖 1 个交易日以提升稳健性）
- **AND** 系统必须将新旧数据按 `date` 合并去重并排序

### Requirement: Record Provenance For Reproducibility
系统 MUST 记录每次数据写入/更新的 provenance（至少包括：数据源、拉取时间、覆盖日期范围、行数、关键参数），以支持复现与排错。

#### Scenario: 写入 provenance
- **WHEN** 系统完成一次 `code` 日线数据写入或更新
- **THEN** 系统必须写入/更新 provenance 记录
- **AND** provenance 必须包含数据源与覆盖范围信息

### Requirement: Persist Failures For Retry
系统 MUST 将抓取失败的股票记录为可复用的失败列表，以支持后续“只重试失败股票”的恢复流程。

#### Scenario: 失败列表可重试
- **GIVEN** 本次抓取过程中存在失败股票
- **WHEN** 本次抓取流程结束
- **THEN** 系统必须将失败股票写入失败列表
- **AND** 系统必须支持基于失败列表发起仅重试失败股票的抓取流程

