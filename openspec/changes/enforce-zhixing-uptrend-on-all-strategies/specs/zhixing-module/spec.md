## ADDED Requirements

### Requirement: Gate Every Strategy Entry By Canonical Zhixing Uptrend
The system SHALL apply the canonical zhixing uptrend gate to every registered strategy buy candidate before the candidate can enter selection, backtest, or close-decision flows. The gate SHALL require `ZXDQ white line > ZXDKX yellow line` and `close price > ZXDKX yellow line` on the signal date.

#### Scenario: 逐票策略候选不满足黄白线趋势
- **WHEN** any strategy-specific entry rules pass for a candidate
- **AND** the signal-date white line is not above the yellow line or the close is not above the yellow line
- **THEN** direct selection and single-stock selection reject the candidate

#### Scenario: 预计算信号使用相同门槛
- **WHEN** any strategy returns a precomputed signal date
- **THEN** the system evaluates the canonical white line, yellow line, and close on that same date
- **AND** the signal is retained only when both uptrend comparisons pass

#### Scenario: 黄线历史不足
- **WHEN** a candidate does not have enough history to calculate the 114-session yellow-line component
- **THEN** the canonical uptrend gate fails closed
- **AND** the candidate is not emitted by any strategy

#### Scenario: 默认关闭的研究策略被显式运行
- **WHEN** a registered research strategy is explicitly instantiated and run through a supported strategy creation path
- **THEN** it receives the same canonical uptrend gate without a runtime opt-out

#### Scenario: 线上选股与回测信号一致
- **WHEN** direct selection and precomputed backtest evaluation consume the same raw OHLCV history and signal date
- **THEN** both paths produce the same uptrend-gate verdict without requiring pre-injected white-line or yellow-line columns
