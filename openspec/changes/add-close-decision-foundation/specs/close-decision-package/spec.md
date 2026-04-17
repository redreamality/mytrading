## ADDED Requirements

### Requirement: Use End-Of-Day Inputs For Next-Session Plans
The system SHALL use finalized end-of-day inputs to generate a plan for the next executable session instead of issuing intraday instructions.

#### Scenario: 收盘数据生成次日计划
- **WHEN** the close decision workflow is run for trading day `T`
- **THEN** it consumes data finalized at the close of `T`
- **AND** every generated action is labeled as a plan for the next executable session after `T`

### Requirement: Generate A Machine-Readable Daily Decision Bundle
The system SHALL produce a machine-readable decision bundle for each successful close decision run.

#### Scenario: 生成标准化日终决策包
- **WHEN** a close decision run completes successfully
- **THEN** the system writes a decision bundle under `artifacts/`
- **AND** the bundle includes market status, buy/sell/hold decisions, target position sizes, initial stop, take-profit or exit framework, risk summary, and provenance

### Requirement: Resolve Portfolio Actions From Signals And Existing Positions
The system SHALL separate strategy opportunity discovery from portfolio action resolution when producing final decisions.

#### Scenario: 持仓与新候选在风险预算下发生竞争
- **WHEN** existing model positions and same-day candidates compete for limited cash or risk budget
- **THEN** the decision bundle states whether each affected symbol should be bought, sold, or held
- **AND** it records which portfolio constraint or strategy rule caused the final action

### Requirement: Export A Human-Readable Review Report
The system SHALL export a human-readable report alongside the machine-readable decision bundle for end-of-day review.

#### Scenario: 人工复盘查看买卖持有建议
- **WHEN** a daily decision bundle is generated
- **THEN** the system also exports a human-readable report for the same trading day
- **AND** the report groups decisions into buy, sell, hold, and skipped outcomes with concise reasons
