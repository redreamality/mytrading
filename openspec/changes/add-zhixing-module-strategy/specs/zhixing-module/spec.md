## ADDED Requirements

### Requirement: Consume External Red-Layer Market Regime Input
The system SHALL accept an externally supplied end-of-day market regime input for the zhixing module instead of computing active-market-cap timing inside the repository.

#### Scenario: 手工注入红色层状态
- **WHEN** a close-decision or backtest run is started for the zhixing module
- **THEN** the caller can supply a dated market-regime input that includes at least regime label, score, source, and exposure guidance
- **AND** the zhixing workflow records that input in its decision outputs for replay and debugging

### Requirement: Gate New Entries And Exposure By Red-Layer State
The system SHALL let the supplied red-layer state control whether new zhixing entries are allowed and how much portfolio exposure may be added.

#### Scenario: 空头区间禁止新增知行仓位
- **WHEN** the supplied market regime marks the session as bear
- **THEN** the zhixing module does not open new positions from blue-layer signals
- **AND** any resulting action bundle explains that the red layer blocked or capped new exposure

### Requirement: Expose Reusable Zhixing Factors
The system SHALL expose reusable zhixing factors for the supported public red-layer, blue-layer, and yellow-layer rules instead of bundling them into a single mandatory strategy implementation.

#### Scenario: 公开版买点以独立因子形式暴露
- **WHEN** repository code needs zhixing logic such as B1, B2, B3 basic, pull-ticket, brick green-to-red, or yellow-layer lifecycle checks
- **THEN** it can call independent factor modules rather than depending on one monolithic zhixing strategy class
- **AND** those factor modules expose structured outputs that can later be consumed by strategy composition, close decision, or backtest flows

### Requirement: Emit Structured Blue-Layer Candidate Metadata
The system SHALL allow strategy composition code to turn supported blue-layer factor hits into structured candidates for the existing close-decision pipeline.

#### Scenario: 因子命中后进入统一候选流
- **WHEN** strategy composition code combines supported zhixing blue-layer factors into an entry decision
- **THEN** the resulting candidate includes `signal_family`, rationale, score, initial stop anchor, and patience metadata
- **AND** the candidate remains consumable by the existing close-decision pipeline

### Requirement: Implement Stable Lady B1 Strategy Rules
The `bbi_kdj` strategy SHALL represent the stable lady strategy as a B1 pullback system instead of a generic BBI/KDJ/MACD filter.

#### Scenario: 稳定版少妇入场
- **WHEN** `bbi_kdj` evaluates an A-share daily candidate
- **THEN** the candidate must have flat-or-rising BBI, `KDJ.J <= 13`, price near BBI, and reward/risk no lower than the strategy threshold
- **AND** `DIF > 0` may improve score or rationale but must not be required for entry

#### Scenario: 稳定版少妇退出
- **WHEN** a `bbi_kdj` position is managed after entry
- **THEN** the strategy uses a hard stop below the executed buy bar low, exits stagnant B1 positions after the configured patience window, trims when price is far above BBI with high KDJ, and fully exits after two consecutive held closes below BBI
- **AND** the default generic trailing-profit runner must not override these stable lady exit reasons

### Requirement: Use Canonical Repository White And Yellow Lines
The system SHALL use one repository-approved definition for zhixing white-line and yellow-line rules.

#### Scenario: 白黄线口径在策略与退出中一致
- **WHEN** the zhixing module evaluates holding or exit rules
- **THEN** the white line is computed from the short-line output `ZXDQ` of `src/mytrading/indicators/zx_lines.py`
- **AND** the yellow line is computed from the long-line output `ZXDKX` of `src/mytrading/indicators/zx_lines.py`
- **AND** both lines are derived only from close-based EMA or SMA calculations

### Requirement: Apply Yellow-Layer Early-Warning Rules
The system SHALL evaluate zhixing positions for `没涨` and `盈转亏` before they degrade into slower trend exits.

#### Scenario: 没涨先于盈转亏触发处理
- **WHEN** a zhixing position stays in its cost zone beyond the patience window defined for its signal family
- **THEN** the system emits an early-warning exit or trim action before the position is allowed to drift into an avoidable loss
- **AND** if the position had already shown profit and later turns negative, the system forces a full exit

### Requirement: Support Partial De-Risk Actions For 放飞 And 滴滴
The system SHALL support explicit partial de-risk actions for zhixing profit-management rules rather than collapsing them into full sells.

#### Scenario: 放飞或滴滴触发部分减仓
- **WHEN** a zhixing position triggers 放飞 or 滴滴 according to its yellow-layer lifecycle
- **THEN** the decision and backtest flows emit a `trim` action with an explicit sell ratio
- **AND** the resulting state preserves the remaining shares, updated target weight, and the rationale for the reduction

### Requirement: Track Yellow-Line Punch-Through State
The system SHALL remember and reuse the first-breach threshold required by the zhixing punch-through rule after a yellow-line breakdown.

#### Scenario: 跌破黄线后按击穿对手盘阈值续判
- **WHEN** a zhixing position first breaks below the yellow line
- **THEN** the system stores the low of that breach bar as the punch-through threshold
- **AND** later closes at or above that threshold keep the position eligible to continue
- **AND** any close below that threshold triggers a final exit
