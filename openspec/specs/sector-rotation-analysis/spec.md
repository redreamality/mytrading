# sector-rotation-analysis Specification

## Purpose
TBD - created by archiving change add-rq1-uptrend-rotation-report. Update Purpose after archive.
## Requirements
### Requirement: Compute Industry Performance Within Each Uptrend Segment
系统 MUST 在每个上涨区间内计算各申万一级行业的累计收益与相对强弱（超额收益）。

#### Scenario: 计算行业累计收益与超额
- **GIVEN** 已有上涨区间列表与行业日线 `close` 序列
- **WHEN** 针对某个区间 `[start_date, end_date]` 计算行业累计收益
- **THEN** 系统必须输出每个行业的 `segment_return`
- **AND** 系统必须输出每个行业相对指数的 `segment_excess_return`

### Requirement: Derive A Rotation Order For Each Segment
系统 MUST 能为每个上涨区间输出行业“轮动顺序”，并记录顺序生成规则。

#### Scenario: 按峰值超额日期排序
- **GIVEN** 行业在区间内的超额序列 `excess(t)`
- **WHEN** 使用默认规则按 `excess(t)` 的峰值日期从早到晚排序
- **THEN** 系统输出必须包含按序排列的行业列表
- **AND** 每个行业条目必须包含 `peak_excess_date` 与 `peak_excess_value`

### Requirement: Summarize Rotation Across Segments
系统 MUST 输出跨上涨区间的汇总统计，用于回答“是否存在稳定的轮动顺序”。

#### Scenario: 输出行业跨区间的平均峰值位置
- **GIVEN** 多个上涨区间的行业 `peak_excess_date`
- **WHEN** 计算行业在各区间内的相对位置（归一化到 0..1）
- **THEN** 系统必须输出每个行业的平均值与中位数
- **AND** 系统必须输出行业样本覆盖的区间数量（避免误读）

