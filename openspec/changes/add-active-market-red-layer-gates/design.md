## Context
0AMV 数据管线已经将活跃市值日 K 写入 `data/active_market_value/0amv_daily.csv`，并生成 `0amv_regime_state.json`。知行模块原 proposal 明确只预留外部红色层输入，不在仓内计算活跃市值；现在数据源已就绪，可以把它接入策略信号层。

现状里有两个需要分开的概念：
- 0AMV regime：生产数据源，来自专门的活跃市值日 K。
- 全市场成交额聚合：研究因子，当前用于少数 `*_active` B2 变体。

## Goals
- 用 0AMV regime 作为生产红色层新开仓 gate。
- 让策略通过配置开启 gate，默认行为不变。
- 选股、回测、日终决策共用同一过滤结果。
- 过滤原因可以在报告、候选元数据和回测调试中复盘。

## Non-Goals
- 不重新定义 0AMV 牛熊阈值。
- 不用红色层直接管理已有持仓退出。
- 不用新增大量 `*_active` 策略名表达组合。

## Decisions
- Decision: 以策略外层通用 gate 为主，而不是继续复制 active 策略类。
  - Rationale: gate 是市场环境约束，跨策略共用；配置比类继承更适合逐步开关。
- Decision: 0AMV state 转换为按日期查询的 gate 输入。
  - Rationale: 回测需要历史日期过滤，不能只看“最新状态”。实现时应优先从 `0amv_daily.csv` 重建每个交易日的 regime。
- Decision: 默认缺失 0AMV 数据时 fail closed 或 fail open 由配置决定，初始默认 fail open。
  - Rationale: 当前数据是新增依赖，默认 fail open 能保持既有选股和回测基线；生产配置可以显式选择缺失即阻断。
- Decision: 报告中记录过滤来源、as-of date、regime、规则和被过滤数量。
  - Rationale: 红色层会让“形态命中但不交易”变多，必须可解释。

## Risks
- Risk: 0AMV state 只保存最新一天，无法回测历史 gate。
  - Mitigation: 由 0AMV daily K 重建历史 regime 序列，并为单日决策保留 state 快速路径。
- Risk: 默认开启会破坏现有基线。
  - Mitigation: 配置项默认关闭，先为重点策略逐个开启并回测。
- Risk: 研究口径和生产口径混淆。
  - Mitigation: 将全市场成交额聚合保留为 research factor，并在文档中明确 0AMV 是 production red-layer source。

## Migration Plan
1. 新增 0AMV gate 读取和日期查询接口。
2. 为策略实例提供可选 gate wrapper 或基类配置字段。
3. 在选股、回测、日终决策入口接入同一 gate。
4. 为重点策略配置 gate，但默认不改全局启用策略结果。
5. 对每个开启策略补充单测，并跑小样本回测 smoke。

## Open Questions
- 生产默认规则是仅 `bear` 阻断，还是要求 `bull` 才允许新开仓？
- `unknown` regime 在正式选股中应该 fail open 还是 fail closed？
- `bbi_kdj` 原始稳定版是否也应开启，还是只给 `bbi_kdj_line_lifecycle` 开启？
