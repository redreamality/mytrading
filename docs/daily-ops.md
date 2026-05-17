# 每日运维

## 自动运行

GitHub Actions 每个工作日收盘后自动执行数据同步、选股和日终决策，无需手动操作。

手动触发：GitHub → Actions → Daily Run → Run workflow。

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
