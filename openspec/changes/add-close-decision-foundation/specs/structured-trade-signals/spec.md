## ADDED Requirements

### Requirement: Emit Structured Strategy Candidates
The system SHALL normalize each end-of-day strategy result into a structured candidate that can be consumed by the close decision pipeline.

#### Scenario: 收盘后产出可决策的候选对象
- **WHEN** the system evaluates a strategy for a trading day after the close
- **THEN** each selected instrument is represented as a structured candidate instead of a bare stock-code list
- **AND** each candidate includes the trading day, instrument identifier, strategy identifier, rationale, ranking field, initial stop anchor, and an exit or take-profit framework

### Requirement: Preserve Strategy-Owned Trading Profiles
The system SHALL keep universe rules, holding preferences, and exit preferences inside the originating strategy contract rather than replacing them with a single global configuration.

#### Scenario: 不同策略拥有不同股票池与持有画像
- **WHEN** the close decision pipeline processes candidates from multiple strategies
- **THEN** each candidate retains the originating strategy's universe definition, holding profile, and exit profile
- **AND** the portfolio decision layer reads those per-strategy fields without overwriting them with one global stock-pool or holding-days setting

### Requirement: Support Legacy Selection Strategies During Migration
The system SHALL allow existing list-returning selection strategies to participate in the close decision pipeline through an explicit compatibility adapter.

#### Scenario: 旧策略仍可进入日终决策流程
- **WHEN** a registered strategy only returns stock codes or minimal selection results
- **THEN** the decision pipeline wraps its outputs into structured candidates with explicit legacy-adapter provenance
- **AND** any missing optional fields are filled by documented defaults or marked unresolved rather than being silently omitted
