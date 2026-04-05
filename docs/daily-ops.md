# 每日数据更新

## 自动运行

GitHub Actions 每个工作日收盘后（北京时间 18:00）自动执行数据同步和选股，无需手动操作。

手动触发：GitHub → Actions → Daily Run → Run workflow。

## 本地手动运行

```bash
# 日常同步（收盘后执行）
uv run python -m mytrading data sync --daily

# 同步后选股
uv run python -m mytrading select --strategy bbi_kdj --date today
```

如需包含周线、板块、财报等全量数据：

```bash
uv run python -m mytrading data sync --all --workers 2
```

## 检查是否成功

命令结束时会输出 Sync Report，所有任务显示 `[OK]` 即为成功：

```
Sync Report: 3/3 tasks succeeded, 0 failed
  [OK] mktcap: date=20260403
  [OK] kline: 3465 updated, 0 failed
  [OK] index: 7/7 indices
```

如果出现 `[FAILED]`，重跑一次即可（失败的股票会自动优先重试）。

详细的技术原理和故障排查见 [数据管线技术文档](dev/data-pipeline.md)。
