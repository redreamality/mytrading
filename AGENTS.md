# 仓库协作说明

## 基本规则

- 使用中文沟通；Python 依赖与命令统一使用 `uv`。新仓库默认保持 private。
- 源码文件硬上限 200 行，测试文件硬上限 400 行；接近上限先按单一职责拆分。
- 注释只解释为什么；不写重复签名的 docstring、分节横幅或无意义叙述。
- 文件名必须具体，禁止新增 `helpers`、`utils`、`common`、`misc`、`shared` 等泛名。
- 市场数据只放 `data/`，非市场数据产物放 `artifacts/` 或对应 `research/<rq>/`；绝不删除、清空或重建 `data/`。
- 当前仓库没有 `web/` 实现，不要在文档、配置、测试或 CLI 中引用不存在的 web 子系统。
- 未经用户明确要求，不提交、推送、发布或改动远端状态；保留用户已有工作区改动。

## 目录与入口

- 主系统：`src/mytrading/`；CLI 主入口：`uv run python -m mytrading`。
- 数据管线：`src/mytrading/market_data/`；策略：`src/mytrading/strategies/`；回测：`src/mytrading/backtest/`；日终决策：`src/mytrading/close_decision/`。
- 研究源码：`src/rq1/`、`src/rq2/`、`src/rq3/`；运行工作区分别为 `research/rq1/`、`research/rq2/`、`research/rq3/`。
- 研究脚本：`scripts/research/`；运维脚本：`scripts/ops/`；配置事实：`configs/strategies.json`。
- 日终选股与飞书：`uv run python scripts/ops/run_daily.py --send`，专用机器人发送脚本为 `scripts/research/feishu_delivery.py`，配置和回执见 `docs/daily-ops.md`。零入选也推送，有空头拦截须说明原因和条数；补发前核对原群与已有回执，禁止重复发送。
- 文档入口：`README.md`、`docs/index.md`；规格流程：`openspec/`。

## 正确性底线

- 实现事实以源码、注册表和配置为准；`docs/` 只做解释，发现冲突时更新文档并注明口径。
- 回测默认 T+1 开盘成交，保留成本、涨跌停、停牌和组合容量约束；`--research-signal-mode` 仅用于信号研究。
- 交易复盘图按完整持仓周期多列展示后复权 K 线，默认保留买入前、最终清仓后各两个自然月，数据不足时标明。叠加黄白线、成交量和实际止损线；信号、买入、退出判断、每次减仓和清仓用可区分的字母圆点及引线定位到具体 K 线和对应价格，区分决策与成交，不虚构缺失点位。
- 模拟账户使用独立 `--paper` 账本：`settled` 才是实际持仓和现金，`plan.resulting_state` 只是下一交易日目标；先结算卖出/减仓，再结算买入，禁止把目标快照当作成交结果。
- 模拟账本按交易日顺序推进；同日重跑只能恢复原账本，参数、账本校验或必要开盘数据异常时必须暂停，不能补用收盘价成交。
- 模拟账户目前独立于 `scripts/ops/run_daily.py` 和飞书发送流程；接入日终流水线前需补集成测试和连续净值验证。
- 修改策略时保持逐票路径与 `precompute_signals` 等价并补 focused 测试；默认关闭未经跨窗口验证的新策略。
- 研究必须检查披露可见性、look-ahead、首个可成交日、样本覆盖、no-signal 对照、跨年份和 OOS；RQ3 结论只引用 `clean_*.csv`。
- 数据同步不能只看退出码，需核对 Sync Report、`data/meta/failed_stocks.txt`、文件首尾日期和目标股票池覆盖率。

## 命令约定

- 使用 `uv run python -m mytrading ...`、`uv run python -m rq1 ...`、`uv run python -m rq2 ...`、`uv run python -m rq3.<module> ...`；不要把 `cli_main.py` 当作模块入口。
- PowerShell 不使用 Bash heredoc；复杂临时脚本写成真实 `.py` 后运行。`python` 必须紧跟 `uv run`，避免项目 hook 拒绝。
- 路径含 `【` 等特殊字符时先用 `Resolve-Path -LiteralPath` 传入；CSV 默认 `utf-8-sig`，JSON/Markdown 写入 UTF-8 且 JSON 不带 BOM。
- 全市场任务先用 `--limit` 或短窗口估时；命令超时先检查产物更新时间和本轮进程，再决定等待或清理，禁止重复启动。
- 临时诊断脚本放 `scripts/research/`，命名 `diagnose_<topic>.py`；确认不再需要后再删除。

## OpenSpec 与验证

- 涉及新能力、破坏性变更或架构调整时，先阅读 `openspec/AGENTS.md`、现有 specs 和 changes；提案批准前不实现。
- 文档改动检查链接、路径、代码块命令和编码；源码改动先跑 focused 测试。

```powershell
uv run pytest -q
uv run pytest -q --durations=20
```

若全量测试超时，先按 `--durations=20` 定位慢测；没有断言失败输出时不要直接判定为失败。维护本文件时先去重、保持适用范围最小；超过 80 行应整理归档，不再机械追加。
