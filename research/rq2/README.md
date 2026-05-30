# RQ2：涨价品种 × 财报印证漏斗

## 研究口径
找当前在**涨价**的品种，看上市公司财报是否同步印证（毛利率↑、营收↑、扣非净利↑、经营现金流跟上）。

4 步漏斗：
1. **涨价线索** — 从巨潮公告 / 行业新闻提取涨价信号（标的、品类、提价幅度、生效时间）
2. **关联上市公司** — 把品种对应到 A 股标的（产品线占比 → 弹性）
3. **财报印证** — 抓 akshare 最近 4–8 季财报，校验毛利率 / 营收 / 扣非净利 / 经营现金流四项是否同步上行
4. **打分排序** — 综合涨价幅度 + 财报印证强度 + 估值，输出候选名单

## 运行方式（统一使用 uv）
```powershell
uv sync -p 3.12
```

完整跑：
```powershell
uv run -p 3.12 python -m rq2 run
```

只抓公告：
```powershell
uv run -p 3.12 python -m rq2 fetch-announcements
```

只抓财报：
```powershell
uv run -p 3.12 python -m rq2 fetch-financials
```

## 数据来源
- **公告**：巨潮资讯网（cninfo）公开接口
- **财报字段**：`akshare` 财务三表 + 业绩快报接口
- **行情兜底**：mootdx 优先，akshare 兜底；禁止 tushare

## 常用参数
```powershell
uv run -p 3.12 python -m rq2 run `
  --start 2024-01-01 `
  --end today `
  --cache-dir research/rq2/cache `
  --output-dir research/rq2/output
```

只跑指定标的（用于快速 smoke test）：
```powershell
uv run -p 3.12 python -m rq2 run --symbols 600519,000858 --start 2024-01-01
```

或一键 smoke：
```powershell
./scripts/research/smoke_rq2.ps1
```

## 输出物
- 漏斗候选清单：`research/rq2/output/candidates.csv`
- 财报印证明细：`research/rq2/output/financial_evidence.csv`
- 报告：`research/rq2/output/report.html`
- 运行元信息：`research/rq2/output/run_metadata.json`、`research/rq2/cache/provenance.json`

## 免责声明
本研究仅用于学习与技术研究，不构成任何投资建议。
