# Change: 日终证据工作台

## Why
现有每日研究页无法同时核实自动化阶段、逐票确认和模拟账户结算。不同日期、不同账户的结果容易混读。

## What Changes
- 扩展现有 workbench 每日研究入口，按最新自动化日期展示阶段状态、候选与逐票证据，索引本地研究文档。
- 单独展示模拟账本事实日期、实际持仓与次日目标；验证用账本明确标注来源。
- 保持本地只读，不触发交易、同步或发送。

## Impact
- Affected specs: research-cockpit-workbench
- Affected code: workbench/app，workbench/package.json
