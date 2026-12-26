## ADDED Requirements

### Requirement: Separate plans from settled positions
The system SHALL use only settled paper positions and cash as the opening state of each paper decision, independently of legacy target snapshots.

#### Scenario: 首日计划
- **WHEN** 空仓账户在 T 日收盘生成买入计划
- **THEN** 计划留存参考价和数量，结算前持仓与现金保持不变

### Requirement: Settle orders on the next session
The system SHALL settle sells before buys at the next session open using backtest execution constraints and costs, recording fills and rejection reasons.

#### Scenario: 卖出被阻断
- **WHEN** 满仓时计划换股，旧仓次日开盘因跌停无法卖出
- **THEN** 保留旧仓，不释放现金或席位，记录换入失败原因，当日收盘重新评估

#### Scenario: 买入跳空
- **WHEN** 开盘含费成本超过现金预算
- **THEN** 按可负担的交易单位缩量，不足一个单位则拒绝，现金不得为负

### Requirement: Replay without duplicate postings
The system SHALL identify settlements by account, plan and session, preserve input versions and block advancement on missing required data.

#### Scenario: 同日重跑
- **WHEN** 同一账户使用相同输入再次结算相同计划
- **THEN** 成交、费用、现金与持仓均与首次一致

#### Scenario: 缺失开盘数据
- **WHEN** 缺少待成交标的开盘数据且不能确认停牌
- **THEN** 标记待核，禁止推进结算日期或以收盘参考价补成交
