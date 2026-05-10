# rq1-rotation-report Specification

## Purpose
TBD - created by archiving change add-rq1-uptrend-rotation-report. Update Purpose after archive.
## Requirements
### Requirement: Generate A Static RQ1 Rotation Report
系统 MUST 生成静态报告，展示上证指数上涨区间与申万一级行业轮动结果。

#### Scenario: 报告包含区间图与轮动表
- **GIVEN** 已生成上涨区间、行业收益/超额、轮动顺序与汇总统计
- **WHEN** 生成 RQ1 报告
- **THEN** 报告必须展示每个上涨区间的日期范围与指数表现
- **AND** 报告必须展示该区间的行业轮动顺序表
- **AND** 报告必须包含跨区间汇总统计

### Requirement: Export Chart Data For Reuse
系统 MUST 将报告用到的关键图表数据以机器可读格式落盘，便于后续集成到静态站点或二次分析。

#### Scenario: 输出 JSON/CSV 图表数据
- **WHEN** 报告生成完成
- **THEN** 系统必须输出至少一种机器可读格式（JSON 或 CSV）
- **AND** 数据文件必须包含版本/参数/日期范围等元信息或可追溯字段

### Requirement: Record Provenance For Reproducibility
系统 MUST 记录本次报告生成所使用的数据来源与参数，以支持复现与对比实验。

#### Scenario: 输出 run metadata
- **WHEN** 报告生成完成
- **THEN** 系统必须输出元数据文件，至少包含：数据源、拉取时间、输入覆盖日期范围、关键参数

