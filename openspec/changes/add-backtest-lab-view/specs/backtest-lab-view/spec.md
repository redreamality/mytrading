## ADDED Requirements

### Requirement: Backtest evidence index

The workbench SHALL expose existing strategy backtest reports, experiment summaries and unified-window rows through a read-only backtest laboratory response.

#### Scenario: Existing strategy reports are available

- **WHEN** `artifacts/backtest` contains a dated strategy JSON and an optional same-name HTML report
- **THEN** the laboratory lists the strategy, period, available metrics and an HTML report link when the pair exists
- **AND** the source JSON path remains associated with the row.

#### Scenario: Experiment matrix is available

- **WHEN** a backtest subdirectory contains `summary.json`
- **THEN** the laboratory lists the experiment directory, summary counts and artifact date
- **AND** it does not execute the experiment or regenerate its outputs.

### Requirement: Nested trade dashboard catalog

The workbench SHALL catalog nested `*_trade_dashboard.html`, `*_dashboard.html` and `index.html` files by relative directory and provide safe read-only links without copying their embedded trade payloads into the API response.

#### Scenario: Stable-lady trade dashboard is present

- **WHEN** a backtest directory contains a trade dashboard alongside its JSON and standard HTML report
- **THEN** the laboratory shows the directory, strategy, window, related JSON/report presence and a trade-dashboard link
- **AND** opening the link serves the original self-contained HTML document.

#### Scenario: Dashboard directory has no JSON companion

- **WHEN** a dashboard or index has no directly associated JSON file
- **THEN** the catalog keeps the HTML entry with an explicit missing-companion state
- **AND** it does not infer metrics from the HTML payload.

### Requirement: Backtest freshness and missing metrics

The workbench SHALL compare backtest artifact dates with the current target date and represent unavailable numeric fields as empty values.

#### Scenario: Historical report predates the target date

- **WHEN** a report's artifact date is earlier than the latest synchronization target date
- **THEN** the report is marked `stale`
- **AND** its historical metrics remain visible without being presented as current trading state.

#### Scenario: Metric is absent

- **WHEN** a JSON report or CSV row does not contain a supported metric
- **THEN** the API returns `null` for that metric
- **AND** the UI displays an explicit placeholder rather than a calculated default.

### Requirement: Strategy usefulness triage

The workbench SHALL put a concise strategy-level research recommendation ahead of raw artifact tables, using only the unified-window evidence it has scanned.

#### Scenario: Strategy has repeatable positive windows

- **WHEN** a strategy has trades, positive total-return windows and bounded maximum drawdown across the unified-window table
- **THEN** the laboratory labels it `优先继续` or `继续观察` and shows the positive-window count, average return, worst window, drawdown and trade count
- **AND** the label is presented as a research priority rather than a production activation.

#### Scenario: Strategy has no trades or persistently negative evidence

- **WHEN** a strategy has no trades in all unified windows or has negative average return with materially weak windows
- **THEN** the laboratory labels it `无有效信号` or `暂不推荐`
- **AND** raw reports remain available only in the secondary evidence section.

### Requirement: Safe HTML report access

The workbench SHALL serve only single-level HTML files from the `artifacts/backtest` root through the report endpoint.

#### Scenario: Valid report is requested

- **WHEN** a client requests an existing root-level `.html` report name
- **THEN** the endpoint returns the report with `text/html` content type and no-store caching.

#### Scenario: Path traversal is requested

- **WHEN** a client requests a nested path, a non-HTML extension or a missing report
- **THEN** the endpoint rejects the request with a client or not-found status
- **AND** no file outside the backtest root is read.
