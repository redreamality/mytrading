## ADDED Requirements

### Requirement: Read-only research cockpit

The workbench SHALL provide a local read-only control surface for existing mytrading artifacts without starting Python trading commands or modifying market data.

#### Scenario: Open the overview

- **WHEN** a user opens the workbench with the repository available
- **THEN** the overview shows the latest target date, data gate, selection, market regime, decision and model portfolio as separate statuses
- **AND** the page reports unknown or unavailable evidence instead of inventing success.

### Requirement: Quality and freshness visibility

The workbench SHALL distinguish task completion, data coverage, market gate availability and freshness for sync, selection, decision and portfolio facts.

#### Scenario: Decision state is stale

- **WHEN** the latest selection date is newer than the latest decision or model portfolio date
- **THEN** the decision and portfolio states are shown as stale
- **AND** their own fact dates and source paths remain visible.

#### Scenario: Red-layer gate blocks entries

- **WHEN** the selection evidence contains a red-layer decision with `allowed=false`
- **THEN** the market status is shown as blocked with its regime and reason
- **AND** the selection summary keeps candidate counts separate from gate-filtered counts.

### Requirement: Persistent lineage index

The workbench SHALL persist idempotent run and artifact indexes in its own SQLite database, keyed by source path and carrying each artifact's own fact date.

#### Scenario: Restart the preview

- **WHEN** the workbench preview is stopped and started again
- **THEN** previously indexed runs remain queryable
- **AND** the workbench does not rebuild, delete or rewrite `data/`, `artifacts/` or `research/`.

### Requirement: Evidence-aware research center

The research center SHALL show RQ1, RQ2 and RQ3 artifact dates, data cutoffs, limitations and readable paths, with RQ3 evidence restricted to `clean_*.csv` and RQ2 strict walk-forward outputs accepted as evidence.

#### Scenario: Research output predates the market scan

- **WHEN** a research artifact date is older than the latest target trading date
- **THEN** the card is marked stale
- **AND** the artifact is not presented as a current market scan.

### Requirement: Export boundary

The workbench package SHALL contain source, migrations and manifest metadata but SHALL exclude preview databases, credentials, Python environments and full market data.

#### Scenario: Create a local package

- **WHEN** the author runs the template package command
- **THEN** a `.fbworkbench` source package is produced
- **AND** the command reports that import creates a new independent workspace.
