# sw1-industry-data Specification

## Purpose
TBD - created by archiving change add-rq1-uptrend-rotation-report. Update Purpose after archive.
## Requirements
### Requirement: Provide SW1 Industry Universe
系统 MUST 能获取并输出申万一级行业列表（行业标识 + 行业名称），作为后续分析维度。

#### Scenario: 获取行业列表
- **WHEN** 用户请求申万一级行业列表
- **THEN** 系统返回的列表必须包含稳定的行业标识（或可稳定对齐的名称）与行业名称

### Requirement: Provide SW1 Industry Daily Series
系统 MUST 能为每个申万一级行业提供按交易日对齐的日线序列（至少包含 `date` 与 `close`），用于计算行业收益与相对强弱。

#### Scenario: 获取行业日线并对齐交易日历
- **GIVEN** 用户指定日期范围 `[start_date, end_date]`
- **WHEN** 获取行业日线数据
- **THEN** 系统输出必须覆盖范围内所有交易日（对缺失交易日的处理策略必须一致且可复现）

### Requirement: Enforce Data Source Policy
系统 MUST 遵循数据源优先级并记录数据来源；同时 MUST NOT 使用 tushare。

#### Scenario: 数据源优先级与禁用 tushare
- **GIVEN** 本地缓存缺失所需数据
- **WHEN** 系统尝试获取数据
- **THEN** 系统必须按“mootdx 优先、akshare 兜底”的顺序尝试
- **AND** 系统必须记录最终使用的数据源（含拉取时间与覆盖范围）
- **AND** 系统不得调用 tushare 相关接口

