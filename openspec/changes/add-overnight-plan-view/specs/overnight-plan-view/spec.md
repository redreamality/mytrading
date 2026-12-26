## ADDED Requirements

### Requirement: Visible daily actions
The local report SHALL present dated paper decisions with instrument, side, size, timing, price condition, evidence and an explanation for no trade.

#### Scenario: Opening a dated plan
- **WHEN** the user selects a session
- **THEN** orders use only information known before the indicated action
- **AND** a later simulated fill is separated from its instruction

### Requirement: Market and execution constraints
The simulation SHALL enforce market data visibility, trading dates, board lots, costs, cash limits, suspensions and blocked exits.

#### Scenario: Stale gate or unavailable quote
- **WHEN** required inputs fail freshness or coverage checks
- **THEN** new entries are withheld with the reason and pending positions remain visible

#### Scenario: Early exit
- **WHEN** a new ordinary share position triggers a defense on its purchase date
- **THEN** the earliest simulated sale is the next executable session

### Requirement: Research evidence
The report SHALL distinguish research observations from verified orders and expose comparable net returns, win rate, average win to loss ratio, drawdown and sample support.

#### Scenario: Unqualified strategy
- **WHEN** a validation threshold fails
- **THEN** the interface labels the model as research only and explains the limitation
