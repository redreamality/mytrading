# 每日运维

## 自动运行

GitHub Actions 每个工作日收盘后自动执行数据同步、选股和日终决策，无需手动操作。

手动触发：GitHub → Actions → Daily Run → Run workflow。

## 本地日终逐股研究与飞书回执

从仓库根目录运行[日终入口](../scripts/ops/run_daily.py)。上海当日收盘后按日期加锁，执行同步、冻结、选股、逐票信号复核和研究。周末生成休市报告；法定休市日需由调度方跳过。[飞书发送脚本](../scripts/research/feishu_delivery.py)使用[本机机器人配置](../scripts/research/feishu_destination.py)：优先读取 `SYNC_FEISHU_WEBHOOK`，Windows 下未设置时读取 `%LOCALAPPDATA%\mytrading\sync-feishu.dpapi`（当前账户加密）。不要把地址写入仓库或日志。零入选也发送清单和说明，0AMV 空头拦截时列出策略和拦截条数。

```powershell
# 当日运行，报告和分片就绪后停在 report_ready
uv run python scripts/ops/run_daily.py

# 当日运行并发送，全部分片确认后才标记 complete
uv run python scripts/ops/run_daily.py --send

# 历史回放和原回执审计只读取本地证据
uv run python scripts/ops/run_daily.py --date 2026-12-15 --dry-run
uv run python scripts/research/run_research_delivery.py validate --date 2026-12-15
```

检查点在 `artifacts/automation/daily/YYYYMMDD/state.json`，研究和交付在 `artifacts/automation/sync/YYYYMMDD/`。`selection_verification.json`、`signal_evidence.json` 和冻结快照共同确定候选。缺失的 `research_<code>.md` 由已登录的本机 Codex CLI 在临时目录逐票生成，使用只读模式和网页检索。已有文件保留，格式错误时按 `research_verification.json` 的 `errors` 修正后重跑。

日线重试后若失败不超过 5 只且股票池覆盖率至少 99%，日终入口会核对同步报告、两份失败清单和其余股票的末日，排除失败股票后继续选股。原始同步失败记录和重试清单保留。`selection_inputs.json` 记录扫描数、股票池大小、排除代码和同步实际使用的市值快照日期；复用近期快照时保留原日期。超限、清单不一致、市值或指数任务失败仍会中止。0AMV 仍按原规则独立处理。

单股文件首行为 `## 六位代码 股票名称`，次行为 `目标交易日：YYYY-MM-DD`。四节依次写主营与结构、涨价性质、需求与供给（含库存、产能、竞争与客户集中度）、结论与不确定性，末行 `> 飞书摘要：` 写一至两句。正文需 3 至 6 个不同的 `[YYYY-MM-DD 标题](来源地址)`。脚本检查日期与链接可访问性，事实和披露日仍需对照原文。

已有选股证据时可调用[研究入口](../scripts/research/run_research_delivery.py)，格式为 `uv run python scripts/research/run_research_delivery.py 动作 --date YYYY-MM-DD`。`research` 或 `all` 补缺并生成报告和分片；`report` 或 `messages` 只使用已有逐股文件重建两者；`send` 复核预检记录后发送，`all --send` 合并执行。研究不全会输出未完成报告并返回非零，零候选仍生成清单和理由。

`run_report.md` 汇总逐股正文和每片状态。`delivery_preflight.json` 记录正文哈希和字节数；`feishu_messages.json` 先清单后理由，每片请求体最多 18,000 字节。发送前先写 `feishu_receipts.json`，HTTP 成功且业务码全部为零才确认。已确认分片跳过，明确失败可重试；`unknown` 或 `in_flight` 必须先核实群内记录，不要删除回执重跑。进程异常退出若遗留锁，先按锁内 PID 核实进程已结束。`notification_verification.json` 和 `completion_verification.json` 分别记录通知和整体完成情况。

## 本地手动运行

### 第一步：同步数据

```bash
uv run python -m mytrading data sync --daily
```

**非工作日处理：**
- 周末或法定休市日如果只是例行日更，可以直接跳过，不需要为了 `sync --daily` 手动补跑。
- 非工作日即使执行 `sync --daily`，通常也只会停留在上一个交易日的数据状态，不会产出新的交易日结果。

**输出物：**
- `data/kline/cn-equity/day/qfq/` 下约 3400+ 个 CSV 更新到最新交易日
- `data/index/` 下 7 个指数 CSV 更新到最新交易日
- `data/snapshots/cn-equity/mktcap/mktcap_{日期}.csv` 市值快照

**检查项：** 命令结束时输出 Sync Report，全部 `[OK]` 即成功：

```
Sync Report: 3/3 tasks succeeded, 0 failed
  [OK] mktcap: date=20260403
  [OK] kline: 3465 updated, 0 failed
  [OK] index: 7/7 indices
```

出现 `[FAILED]` 重跑即可（失败股票自动优先重试）。

### 第二步：选股

```bash
uv run python -m mytrading select
```

**输出物：**
- `artifacts/selection/selection_result_{日期}.csv` — 汇总结果（按盈亏比降序）
- 控制台打印选股表格（股票名称、代码、策略、盈亏比、市值）

**检查项：**
- 每个策略都有执行结果（0 只也正常，说明当日无信号）
- CSV 中股票名称、市值列不为空
- 盈亏比排序正确（高 → 低），顶部的股票值得优先关注

CSV 示例：

```
股票名称,股票代码,选择器,盈亏比,市值(亿元)
合康新能,300048,填坑战法,81.3333,72.66
辽宁能源,600758,TePu战法,18.75,53.41
```

### 第三步：日终决策

```bash
uv run python -m mytrading decision --date today
```

**输出物：**
- `artifacts/decision/{日期}/decision.json` — 机器可读决策包
- `artifacts/decision/{日期}/review.md` — 人工复盘报告
- `artifacts/portfolio/model_state_latest.json` — 最新模型组合状态

### 第四步：回测（按需）

```bash
uv run python -m mytrading backtest --strategy bbi_kdj --start 2024-01-01 --end 2024-12-31
```

输出收益率、夏普比率等指标，生成 JSON/HTML 报告到 `artifacts/backtest/`。

---

全量同步（含周线、板块、财报）：`uv run python -m mytrading data sync --all`

详细命令参数见 [CLI 参考](cli.md)，技术原理见 [数据管线文档](dev/data-pipeline.md)。
