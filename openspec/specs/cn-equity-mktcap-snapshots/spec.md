# cn-equity-mktcap-snapshots Specification

## Purpose
TBD - created by archiving change add-market-data-layer. Update Purpose after archive.
## Requirements
### Requirement: Provide CN Equity Market Cap Snapshots
系统 MUST 能获取并落盘 A 股市值快照数据，至少包含 `code` 与 `mktcap` 字段（可选包含 `name`），用于股票池筛选与复现。

#### Scenario: 生成指定日期的市值快照
- **GIVEN** 用户指定快照日期 `snapshot_date`
- **WHEN** 系统获取市值快照
- **THEN** 系统必须输出包含 `code` 与 `mktcap` 的数据
- **AND** 系统必须将快照落盘到快照分区目录

### Requirement: Reuse Recent Snapshots When Configured
系统 MUST 支持在配置允许时复用近期已存在的市值快照，以避免重复抓取。

#### Scenario: 近期快照复用
- **GIVEN** 本地存在 `mktcap_<YYYYMMDD>.csv`
- **AND** 用户启用“近期复用”并配置最大可复用天数
- **WHEN** 系统需要市值快照
- **THEN** 系统必须优先使用满足时间窗口的本地快照

### Requirement: Build A Reproducible Equity Universe From Snapshots
系统 MUST 支持基于市值快照构建可复现的股票池（例如按 `min_mktcap/max_mktcap` 过滤，并可选排除创业板/科创板/北交所），并记录筛选参数与使用的快照日期。

#### Scenario: 市值过滤生成股票池并记录参数
- **GIVEN** 用户配置 `min_mktcap/max_mktcap` 与可选的排除规则
- **WHEN** 系统生成股票池
- **THEN** 系统输出的股票池必须满足过滤条件
- **AND** 系统必须记录筛选参数与快照日期以支持复现

