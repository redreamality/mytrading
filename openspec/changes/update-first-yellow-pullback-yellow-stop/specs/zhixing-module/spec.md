## ADDED Requirements

### Requirement: Stop First-Pullback Positions After Two Failed Yellow-Line Closes
The system SHALL provide a configurable yellow-line confirmation stop for `zhixing_first_yellow_pullback` positions and SHALL default it to two consecutive closes below the yellow line.

#### Scenario: 第一根收盘跌破黄线只观察
- **WHEN** a held first-yellow-pullback position closes below the current yellow line for the first consecutive session
- **THEN** the strategy keeps the position
- **AND** the all-cases review marks the first-breach observation as a key action

#### Scenario: 第二根收盘仍未收回黄线止损
- **WHEN** the next held session also closes below its current yellow line
- **THEN** the strategy confirms a full risk exit at that close
- **AND** the backtest executes the sale at the next tradable open with a traceable yellow-line stop reason

#### Scenario: 第二根收盘站回黄线重置
- **WHEN** a first below-yellow close is followed by a close at or above the yellow line
- **THEN** the yellow-line stop does not trigger
- **AND** any later below-yellow sequence starts a new confirmation count

#### Scenario: 多窗口效果透明
- **WHEN** the yellow-line stop is adopted for the final research profile
- **THEN** the system reruns the fixed profile across development, exploratory validation, bull, bear, mixed, recent, and post-selection windows
- **AND** reports disclose per-window Sharpe, return, drawdown, trade count, and exit reasons without enabling the strategy solely because of this rule
