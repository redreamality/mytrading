## ADDED Requirements

### Requirement: Daily evidence review
The daily view SHALL separate automation status, candidate evidence, paper settlement and target plans, and index local research documents with source paths.

#### Scenario: Partial run
- **WHEN** the latest run lacks same-day signal evidence
- **THEN** missing evidence is explicit and older confirmations are not attributed to this run.

#### Scenario: Earlier settlement
- **WHEN** the paper ledger predates the run
- **THEN** its date and lag are visible and only settled positions and cash appear as actual holdings.
- **AND** target positions are labelled as unexecuted plans.
