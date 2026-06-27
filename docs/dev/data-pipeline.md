# 数据管线技术文档

## 架构

```
Phase 1 (顺序)          Phase 2 (ProcessPoolExecutor)    Phase 3 (顺序)
┌─────────┐    ┌──────┬───────┬──────┬─────────┬────────┐    ┌────────┐
│ mktcap  │───>│kline │ index │0AMV  │financ.  │ sector │───>│ weekly │
└─────────┘    └──────┴───────┴──────┴─────────┴────────┘    └────────┘
```

Phase 1 的 mktcap 为后续任务提供股票域（universe），必须先完成。

## 数据源优先级

| 数据类型 | 主力源 | 备用源 | 协议 |
|---------|--------|--------|------|
| mktcap | datacenter-web.eastmoney.com | akshare (push2.eastmoney.com) | HTTPS |
| kline | mootdx | akshare | TCP/HTTPS |
| index | mootdx | akshare | TCP/HTTPS |
| active_market_value | 0AMV private TCP replay | 候选服务器自动探活 | TCP |
| financial | mootdx (Affair) | — | TCP |
| sector | akshare | — | HTTPS |
| weekly | mootdx | 日线聚合 | TCP |

## 容错机制

- **双源 fallback**：mktcap 和 kline 主力源失败后自动切换备用源
- **增量更新**：快速读取 CSV 首尾行检测日期范围，只拉缺失部分
- **一致性校验**：kline 与源比对最近 1-16 天（指数退避），发现偏差则回溯重拉
- **失败重试**：失败股票代码写入 `data/failed_stocks.txt`，下次优先重试（最多 3 轮）
- **黑名单**：退市股（名称含"退"）自动加入 `data/blacklist.json`
- **跨进程安全**：provenance.json 和 failed_stocks.txt 使用文件锁（`.lock` 文件 + `open('x')` 原子创建）
- **provenance 损坏自动修复**：`_read_all()` 遇到 JSON 损坏时用 `raw_decode` 恢复第一个有效对象

## 存储结构

```
data/
├── kline/cn-equity/day/qfq/     # 前复权日线 CSV（~5700 文件）
├── kline/cn-equity/week/qfq/    # 前复权周线
├── snapshots/cn-equity/mktcap/  # 市值快照 mktcap_YYYYMMDD.csv
├── index/                       # 指数 CSV（7 个）
├── active_market_value/         # 0AMV 活跃市值日 K
├── financial/                   # 财报 YYYYMMDD.csv
├── sector/                      # 行业/概念板块
├── meta/provenance.json         # 抓取元信息追踪
├── blacklist.json               # 退市/问题股
└── failed_stocks.txt            # 待重试列表
```

## 更新频率

| 任务 | 频率 | CLI 参数 |
|------|------|----------|
| mktcap + kline + index + active_market_value | 每个交易日收盘后 | `--daily` |
| weekly + sector_list | 每周五 | `--weekly` |
| financial | 季报披露后 | `--quarterly` |
| 全量刷新 | 按需 | `--all --force-refresh` |

## 数据校验

```bash
# 检查今日更新记录数
uv run python -c "
import json; from collections import Counter
data = json.load(open('data/meta/provenance.json', encoding='utf-8'))
today = {k: v for k, v in data.items() if '$(date +%Y-%m-%d)' in v.get('updated_at_utc','')}
klines = {k: v for k, v in today.items() if k.startswith('kline/')}
print(f'Kline: {len(klines)}, Index: {sum(1 for k in today if k.startswith(\"index/\"))}')
dates = Counter(v.get('max_date') for v in klines.values())
for d, c in dates.most_common(3): print(f'  max_date={d}: {c}')
"
```

正常值：日线约 3400-3500 只，指数 7 个，max_date 为最近交易日。

## 故障排查

### push2.eastmoney.com 连接失败

东方财富 push2 域名对非浏览器 TLS 指纹做了检测，Python HTTP 库会被拒。
mktcap 已自动 fallback 到 datacenter-web，kline/index 主力走 mootdx 不受影响。

确认方法：
```bash
curl -v https://push2.eastmoney.com 2>&1 | grep -i "closed\|renegotiat"
```

### mktcap 快照过期

`SyncConfig.mktcap_max_age_days` 默认 7 天，长假期间可能过期。
单独执行 `uv run python -m mytrading data fetch-mktcap` 会走 datacenter fallback 生成新快照。

### mootdx 连接超时

降低并发：`--workers 1`。失败的股票自动记录，下次运行优先重试。

### provenance.json 损坏

程序启动时自动修复。如失败，可手动重置：
```bash
cp data/meta/provenance.json data/meta/provenance.json.bak
echo "{}" > data/meta/provenance.json
```
