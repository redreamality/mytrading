## ADDED Requirements

### Requirement: Filter B2 Key-K Entries On Crowded Signal Days
The system SHALL allow `zhixing_b2_key_k` to optionally suppress new entry signals on dates where the raw same-day B2 key-K signal count exceeds a configured threshold.

#### Scenario: 默认行为保持兼容
- **WHEN** `zhixing_b2_key_k` is constructed without a daily signal-count threshold
- **THEN** its precomputed signals match the existing unfiltered B2 key-K signal set

#### Scenario: 拥挤日被过滤
- **WHEN** `zhixing_b2_key_k` is configured with `max_daily_signal_count = 3`
- **AND** a trading date has more than 3 raw B2 key-K signal candidates
- **THEN** the strategy emits no new B2 key-K entry signals for that date
- **AND** non-crowded dates remain eligible for normal candidate generation

### Requirement: Evaluate Congestion Filters With Payoff-First Metrics
The system SHALL evaluate key-K congestion-filter research primarily with payoff and profit-factor metrics rather than absolute win-rate metrics.

#### Scenario: 回测报告排序使用盈亏比
- **WHEN** a key-K congestion-filter matrix is summarized
- **THEN** variants are ranked by window-level profit factor and payoff ratio before positive-window count
- **AND** the report preserves positive-window count only as supporting context
