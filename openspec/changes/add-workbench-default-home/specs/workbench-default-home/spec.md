## ADDED Requirements
### Requirement: Three-block default home
The workbench SHALL open on a read-only home containing exactly three primary blocks: latest valid 0AMV, settled holdings action status, and sync/selection status. Existing data, trading, research, holdings, overview, backtest and workspace views SHALL remain available through secondary navigation.

#### Scenario: Initial desktop load
- **WHEN** the app loads successfully
- **THEN** the initial view shows only the three primary blocks and secondary navigation, without historical HTML, technical paths, or research error lists

#### Scenario: Narrow viewport
- **WHEN** the viewport is narrow
- **THEN** the three blocks remain readable in a single column and details remain expandable on demand

### Requirement: Authoritative 0AMV
The home SHALL read the latest valid value from the authoritative 0AMV sequence and show its actual data-as-of date; it MUST NOT substitute system time or an old acceptance date.

#### Scenario: Latest valid row
- **WHEN** the sequence contains valid and invalid rows
- **THEN** the latest row with a parseable date and finite value is shown with that row's date and source

#### Scenario: No valid row
- **WHEN** no valid row exists
- **THEN** the block states the concrete data gap and does not infer a market regime

### Requirement: Settled holdings and quote safety
The home SHALL use settled holdings from the default simulation account when available, and SHALL distinguish not connected, missing ledger, empty, pending verification, stale quote and live quote states. It MUST NOT treat plans, validation accounts, historical decisions or missing data as holdings or default to keep.

#### Scenario: Valid settled holding
- **WHEN** a settled holding has an authorized current quote
- **THEN** show quote time, rule-backed action among stop-loss, sell-all, trim-half or hold, and an expandable reason

#### Scenario: Missing source
- **WHEN** no formal settled ledger or quote source is available
- **THEN** state the exact missing source and minimum connection needed, without inventing an action

### Requirement: Beijing-time sync lifecycle
The home SHALL use Asia/Shanghai time, fold selection by default from 09:00 inclusive through 15:00 exclusive, and show the previous complete trading-day result while the 16:00 sync/selection run is incomplete. It SHALL expose running, failed, stalled, not-started, holiday and zero-candidate states and switch only after same-day verification/freeze/selection acceptance.

#### Scenario: Folded selection window
- **WHEN** local time is 09:00 through 14:59 on an active trading day
- **THEN** selection is collapsed by default and may be expanded manually without refresh resetting the user's state

#### Scenario: Sync in progress
- **WHEN** local time is at or after 16:00 and today's verified run is incomplete
- **THEN** show syncing and retain the previous complete trading-day result

#### Scenario: Completed zero candidates
- **WHEN** today's sync, verification and selection complete with zero candidates
- **THEN** show today's completion and an explicit zero-candidate result