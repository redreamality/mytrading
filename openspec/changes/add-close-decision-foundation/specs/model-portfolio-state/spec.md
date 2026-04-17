## ADDED Requirements

### Requirement: Persist A Broker-Independent Model Portfolio
The system SHALL persist an internal model portfolio state that can operate without broker connectivity or imported brokerage positions.

#### Scenario: 首个决策日初始化模型组合
- **WHEN** a close decision run is executed and no previous model portfolio state exists
- **THEN** the system initializes a cash-only model portfolio from configured starting capital and risk settings
- **AND** it stores that baseline state for subsequent decision days

### Requirement: Reuse The Latest Model State Across Decision Days
The system SHALL start each close decision run from the latest available model portfolio snapshot rather than rebuilding state from scratch.

#### Scenario: 次日决策延续前一日模型组合
- **WHEN** the latest model portfolio snapshot for an earlier trading day contains active positions
- **THEN** the next close decision run loads that snapshot before evaluating new actions
- **AND** the resulting decision artifact records which prior snapshot date was used as the state input

### Requirement: Record A Deterministic Decision Ledger
The system SHALL persist a dated action ledger that captures portfolio actions and the resulting target state for every close decision run.

#### Scenario: 同输入重跑得到相同动作账本
- **WHEN** a close decision run produces buy, sell, hold, or reject decisions for a trading day
- **THEN** the system writes those actions together with rationale and resulting target positions into a dated ledger
- **AND** rerunning the same trading day with identical inputs yields the same ledger and resulting target state
