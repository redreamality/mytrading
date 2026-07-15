## ADDED Requirements

### Requirement: Visualize Every First-Yellow-Pullback Trade Lifecycle
The system SHALL generate one self-contained HTML dashboard containing every trade lifecycle from the final fixed `zhixing_first_yellow_pullback` research candidate across all declared research windows.

#### Scenario: 全部窗口案例进入单页
- **WHEN** the dashboard is generated from the declared Dev, exploratory validation, historical audit, and post-selection reports
- **THEN** trades sharing the same code, executed buy date, and buy price are grouped into one holding-cycle case
- **AND** every resulting case is embedded in one offline HTML without runtime data fetching
- **AND** each case retains its research window and source report identity

#### Scenario: 每个关键动作在图与时间线中可见
- **WHEN** a case is selected
- **THEN** its candlesticks, volume, ZXDQ white line, ZXDKX yellow line, and resolved initial stop are displayed
- **AND** every applicable weak anchor, first yellow touch, reclaim signal, executed buy, stop activation, white-line arming, exit decision, and executed sell is marked on the chart
- **AND** the same actions are listed chronologically with date, price, and explanation
- **AND** disabled release-profit trimming is shown as a rule state rather than a fabricated action

#### Scenario: 筛选与案例切换同步更新
- **WHEN** the user filters by window, exit type, outcome, or code/date text and selects a visible case
- **THEN** the visible case count and case index reflect the filters
- **AND** the main chart, selected-case summary, and action timeline all update to the selected case
