# Change: add-zhixing-module-strategy

## Why
当前仓库已经有日终决策底座、结构化候选、模型组合、止损/放飞与若干买点策略，但还没有把“知行模块”拆成可复用、可组合的因子体系：
- 红色层缺少可注入的择时输入，无法统一控制“只卖不买 / 正常交易 / 积极参与”。
- 蓝色层买点散落在多个策略与过滤器里，缺少可复用的 B1 / B2 / B3 基础版 / 补票 / 砖型图因子。
- 黄色层应对也散落在止损、卖点与回测逻辑中，尚未形成可复用的“没涨 → 盈转亏 → 放飞 → S1 → 滴滴 → 白线 → 黄线”因子与状态流转。

用户已明确本次边界：
- 活跃市值本期**不在仓内计算**，只预留外部输入。
- 白线/黄线直接沿用 `src/mytrading/indicators/zx_lines.py` 的 `ZXDQ / ZXDKX` 实现。
- 单针下30按当前“补票战法”口径落地。
- 未公开的细节（例如长安 strict 版本）本期不实现。

如果继续把这些规则塞进一个新的单一策略，或继续散落在若干策略/止损里，后续策略组合、因子复用、决策解释与回测对齐都会越来越困难。

## What Changes
- 新增 `zhixing-module` capability，定义知行模块的红/蓝/黄三层因子边界。
- 引入外部择时输入契约，让决策流程消费手工或文件注入的市场状态，而不是在仓内计算活跃市值。
- 新增知行模块因子库，把公开版 B1、B2、B3 基础版、补票、砖型图绿转红拆成独立因子模块，供后续策略组合。
- 扩展持仓生命周期与决策动作，支持“没涨”“盈转亏”“放飞”“滴滴”“白线”“黄线”“击穿对手盘”以及部分减仓动作。
- 统一知行模块的线定义：白线 = `compute_zx_lines(...)[0]`（`ZXDQ`），黄线 = `compute_zx_lines(...)[1]`（`ZXDKX`）。
- 为现有策略、日终决策与回测补齐因子复用接口，而不是再堆一个新的超级策略入口。

## Scope
- A 股、日频、收盘后决策。
- 活跃市值仅作为外部输入，不在本变更中计算。
- B3 仅实现公开资料可支持的基础版，不实现长安 strict 版。
- 让日终决策与回测共用同一套知行生命周期规则。
- 让后续策略可以自由组合知行因子，而不是绑定单一实现。

## Out of Scope
- 活跃市值原始数据抓取、清洗与计算公式实现。
- 长安战法 strict 版、未公开 B3 细节、其他未公开口径。
- 板块主线/支线/调剂的自动识别。
- 盘中执行、自动下单、券商接入。

## Impact
- Affected specs:
  - `zhixing-module`
- Depends on active change:
  - `add-close-decision-foundation`
- Affected code:
  - `src/mytrading/factors/`
  - `src/mytrading/strategies/`
  - `src/mytrading/indicators/`
  - `src/mytrading/close_decision/`
  - `src/mytrading/backtest/`
  - `src/mytrading/cli/`
  - `tests/`
  - `docs/`
