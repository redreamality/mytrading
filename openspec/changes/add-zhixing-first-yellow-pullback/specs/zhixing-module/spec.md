## ADDED Requirements

### Requirement: Detect The First Yellow-Line Pullback In An Established Uptrend
The system SHALL expose a reusable zhixing factor that detects the first yellow-line pullback event after the white line has remained above the yellow line for an established multi-day interval.

#### Scenario: 长期白线上黄线后首次回踩并收回
- **WHEN** the configured lookback contains a prior session where the white line was at or below the yellow line
- **AND** every session after the most recent such anchor keeps the white line above the yellow line for at least the configured minimum duration
- **AND** price enters its first pullback event by touching or crossing below the yellow line
- **AND** the current session is the first session in that event to close back at or above the yellow line
- **THEN** the factor emits one first-yellow-pullback signal with structured interval and line metadata

#### Scenario: 金叉不要求发生在前一日
- **WHEN** the white line crossed above the yellow line many sessions before the current session
- **AND** the established interval and first-pullback conditions remain valid
- **THEN** the factor may emit the signal without requiring the immediately previous session to have white line at or below yellow line

#### Scenario: 同一多头区间不重复触发
- **WHEN** a first yellow-line pullback event has already reclaimed the yellow line in the current continuous white-above-yellow interval
- **THEN** later yellow-line pullbacks in that interval do not emit another first-pullback signal
- **AND** a new eligible interval can begin only after the white line returns to or below the yellow line

### Requirement: Expose A Configurable First-Yellow-Pullback Strategy
The system SHALL register a `zhixing_first_yellow_pullback` strategy that consumes the reusable factor and supports both normal selection and full-market precomputed signals.

#### Scenario: 策略输出可解释候选
- **WHEN** the first-yellow-pullback factor hits on a tradable A-share daily bar
- **THEN** the strategy emits structured factor hits, rationale, score, initial stop context, and zhixing lifecycle metadata
- **AND** 60-day price range, BBI distance, and BBI direction are not required for entry
- **AND** the strategy is present in configuration but disabled by default until research validates it

#### Scenario: 预计算与慢路径一致
- **WHEN** the strategy evaluates the same stocks and trading dates through normal selection and precomputed signals
- **THEN** both paths return the same signal dates

### Requirement: Research Transparent First-Pullback Exits
The system SHALL support isolated and reproducible research of one-bar-risk stops, release-profit trims, and white-line profit exits for `zhixing_first_yellow_pullback` positions.

#### Scenario: 只输一根止损可追溯
- **WHEN** a first-yellow-pullback position is opened with a configured one-bar-risk stop
- **THEN** the stop anchors to the configured signal or executed-buy bar low with the configured buffer and trigger price
- **AND** the trade output records the resolved initial stop price and exit reason

#### Scenario: 放飞后白线止盈
- **WHEN** a position reaches the configured release-profit activation and later pulls back from its peak
- **THEN** the strategy trims only the configured ratio once
- **AND** the remaining position may fully exit only after it has been profitable, has stood above the white line, and later closes below the configured white-line confirmation

#### Scenario: 多段牛熊研究透明
- **WHEN** exit variants are evaluated for promotion
- **THEN** the research output reports each variant's complete parameters and per-window Sharpe, return, drawdown, win rate, profit factor, trade count, and exit-reason distribution
- **AND** it begins with development windows using one shared entry signal table per window
- **AND** only variants that pass the development gate may be evaluated on independent holdout and earlier bull/bear audit windows
- **AND** if no variant passes development, the report records early rejection and the strategy remains disabled without opening the holdout

#### Scenario: 低频强市 sleeve 保持默认关闭
- **WHEN** a variant passes the development gate and is evaluated on independent holdout and earlier bull/bear audit windows
- **AND** the holdout or a representative audit window contains no executable trades
- **THEN** the research conclusion may retain the strong-market sleeve hypothesis only as a research label rather than an enabled strategy
- **AND** the strategy remains disabled by default even when every window containing trades has non-negative return

#### Scenario: 提前查看留出集后恢复透明隔离
- **WHEN** any validation window is evaluated before a variant passes the development gate
- **THEN** the report labels that window as exploratory validation rather than an independent holdout
- **AND** final parameters are frozen before one previously unused post-selection window is evaluated
- **AND** no parameters are changed in response to that post-selection result
- **AND** a non-positive post-selection Sharpe prevents the strategy from being described as suitable or enabled
