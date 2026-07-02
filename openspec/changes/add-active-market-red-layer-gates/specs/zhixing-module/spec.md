## ADDED Requirements

### Requirement: Derive Red-Layer Gate From 0AMV Data
The system SHALL derive production red-layer new-entry gating from locally stored 0AMV active-market-value data.

#### Scenario: 历史回测按交易日重建红层
- **WHEN** a backtest evaluates strategy signals across multiple trading days
- **THEN** the red-layer gate uses `0amv_daily.csv` to determine the regime for each evaluated date
- **AND** it must not use only the latest `0amv_regime_state.json` for historical dates

#### Scenario: 单日决策复用最新状态
- **WHEN** a close-decision run evaluates the latest available 0AMV date
- **THEN** the red-layer gate may reuse `0amv_regime_state.json`
- **AND** the decision output records the 0AMV source date and regime label

### Requirement: Apply Optional Red-Layer Gate To Strategy Signals
The system SHALL allow supported strategies to suppress new entry signals with a configurable red-layer gate while preserving existing behavior when the gate is disabled.

#### Scenario: 默认行为保持不变
- **WHEN** a strategy has no red-layer gate configuration
- **THEN** its `select` and `precompute_signals` outputs remain unchanged from the current implementation

#### Scenario: 被阻断日期不产生新信号
- **WHEN** a supported strategy has the 0AMV red-layer gate enabled
- **AND** the evaluated date is blocked by the configured red-layer rule
- **THEN** the strategy emits no new entry signal for that date
- **AND** existing holding lifecycle rules remain responsible for already-open positions

### Requirement: Use One Gate Across Selection Backtest And Decision
The system SHALL use one shared red-layer gate construction path for selection, backtest, and close-decision workflows.

#### Scenario: 三个入口过滤结果一致
- **WHEN** the same strategy, data root, date, and red-layer configuration are used by selection, backtest, and close decision
- **THEN** all three workflows apply the same allow/block decision for new entries
- **AND** differences in outputs must come from portfolio state or ranking rules rather than red-layer gate drift

### Requirement: Explain Red-Layer Filtering
The system SHALL make red-layer filtering observable in strategy and workflow outputs.

#### Scenario: 报告记录红层过滤原因
- **WHEN** the red-layer gate suppresses one or more new entry signals
- **THEN** the output metadata records the gate source, source date, regime label, rule, and filtered count
- **AND** candidate explanations distinguish red-layer filtering from a failed blue-layer pattern

### Requirement: Keep Research Active-Market Factors Separate
The system SHALL distinguish production 0AMV red-layer gating from research-only active-market factors that aggregate per-stock amount data.

#### Scenario: 研究口径不会被误认为生产红层
- **WHEN** a strategy or report refers to the production red-layer gate
- **THEN** it uses the 0AMV gate source
- **AND** any all-stock amount aggregation factor is labeled as research or comparison evidence rather than the production red-layer source
