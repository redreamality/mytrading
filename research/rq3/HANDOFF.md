# RQ3 工作流 Handoff

**接手人**：进入 mytrading 的新 agent
**移交日期**：2026-05-29
**当前状态**：全市场扫描 + 8 信号回测 + 拉伸分桶 + 对抗验证完整闭环。**look-ahead guard 已修复并 clean 全市场重跑 + 领先字段全市场补齐(5640 票)并重建**。结论表已用干净+全量数据刷新。等下一轮方向决策。

---

## 30 秒 TL;DR

1. **方法论修正成立**：弃用 RQ2 公告门、改全市场财报直扫——6 只反例（光模块 300308/300502/300394 + PCB 002463/600183/300476）**全部进表**，不再被结构性漏掉。用户"提价公告漏太多"=确认。
2. **致命 bug 已修**：对抗验证抓出 25.1%(47377/189006) 行 look-ahead 污染（锚点早于该票首个 K 线日，gap 中位数 399 天）。已在 `forward_returns.py` 加 `MAX_ENTRY_GAP_DAYS=20` gap guard 并 clean 全市场重跑——污染行 forward 收益现为 None，自动剔出统计。**当前 master_table 与 clean_*.csv 全部为干净数据。**
3. **真正稳健的发现 = 拉伸过滤**（抗 look-ahead、单调、跨 horizon）：量价齐升若股价已大幅拉伸（Q4_overstretched）= **负 alpha**（D+60 −3.2% / D+240 −2.1% / D+720 −4.7%，胜率 43-47%）；fresh 才有 alpha。直接坐实用户"涨价头尾 price-in"直觉。
4. **量价齐升信号本身**：D+60 短窗中位数近零（pnl_dual +0.13%, win 50.3%），"披露后立刻 run"不成立；中长窗温和（D+240 +2.6% / D+720 +8.8%）且长窗相对 no-signal 对照增益微弱（720d 对照 +10.3% 几乎追平）。
5. **强 regime 依赖**：pnl_dual D+240 按年——2021 +13.6% / 2024 +12.3% 牛市正，2020 −8.8% / 2023 −10.7%(t=−5) 熊市系统性负。与 RQ2 同病。
6. **领先三信号全市场重评 = 无增量 alpha**：领先字段已补全 5640 票，三信号大规模点亮（28k/30k/91k 行）后 D+240 中位数回落到 **+0.8%~+3.4%**（与 P&L 量价齐升 +2.6% 同档，扩产最弱 +0.82% 且 D+60 −1%）。**并非 AI 集中**（top3 行业~28%，剔 AI/PCB 仅衰减 5-27%）——之前 26 票样本的 +25~44%/剔板块崩 63-72% 是小样本+AI 集中假象。订单/扩产/库存领先信号**并不比基础量价齐升更能预测双击**。

## verdict：部分成立

方法论（弃公告门、覆盖反例）成立；alpha 中真正稳健、抗 look-ahead 的部分是**拉伸过滤**（overstretched 量价齐升=负 alpha）。量价齐升信号单独短窗无 alpha、中长窗温和且强 regime 依赖。**不构成可单独实盘的稳定 alpha**。最优用法 = 量价齐升做候选池 **+ 剔除 overstretched + 中长持有(D+240/720) + regime filter + 人工兜底**。

## 最稳可操作规则（clean 数据）

`pnl_quantity_price_dual`（营收增长 ∧ 毛利同比扩张 ∧ 扣非增速>营收增速）**+ 剔除 Q4_overstretched + D+240/720 持有**：
- fresh+moderate：D+240 中位数 **+4.62%**（win 55.2%, n=8539, t=22）；D+720 **+16.01%**（win 63.3%, n=5262）。
- overstretched 对照：D+240 **−2.14%**（win 47.3%）；D+720 **−4.66%**（win 45.5%）——加拉伸过滤是真增益来源。
- 必叠加 regime filter（熊市年 2020/2023 关闭）；仅作研究候选池，持续性/仓位人工兜底。期望按中位数（分布右偏，均值是中位数 3-4x）。

## 关键数字（clean-only，源头已修 look-ahead）

| 维度 | D+60 | D+240 | D+720 |
|---|---|---|---|
| pnl_dual 中位数(win) | +0.13%(50.3%) | +2.60%(53.4%) | +8.84%(58.0%) |
| **Q1_fresh 中位数** | +3.24% | +5.60% | +21.80% |
| **Q4_overstretched 中位数(win)** | **−3.18%(43%)** | **−2.14%(47%)** | **−4.66%(45%)** |
| pnl_dual+fresh/mod 中位数(win) | +2.15%(55%) | +4.62%(55%) | +16.01%(63%) |
| no_signal 对照 中位数 | −1.68% | −0.13% | +10.28% |
| 领先信号(全市场) 合同负债/库存/扩产 | −0.1/−0.6/−1.1% | +3.4/+2.4/+0.8% | +11.4/+12.6/+9.7% |
| D+240 有效样本(coverage) | — | 116325(61.5%) | — |

OOS pnl_dual D+240 按年中位数：2019 +0.2% / 2020 **−8.8%** / 2021 +13.6% / 2022 +4.2% / 2023 **−10.7%(t=−5)** / 2024 +12.3% / 2025 +9.5%。

## 代码地图（src/rq3/，全部 ≤200 行）

| 文件 | 职责 |
|---|---|
| `financial_panel.py` | 11 列单季财报加载 + 锚点(report_period+60d) + disclose_date |
| `davis_signals.py` | 8 条信号触发逻辑 |
| `stretch_covariate.py` | 4 价格指标 + stretch_index + 年度内分位分桶（已 guard 零分母）|
| `forward_returns.py` | D+60/120/240/480/720 forward 超额。✅ `MAX_ENTRY_GAP_DAYS=20` gap guard（锚点离首个可成交 K 线 >20 天即丢弃，杜绝 look-ahead）|
| `master_table.py` | `build_master_table` 主入口 + `visible_quarters`(无穿越) + CLI |
| `clean_alpha_report.py` | 从 master_table 复算 4 张结论表（信号×horizon / 拉伸衰减 / 按年 OOS / 可操作组合）+ CLI |
| `kline_ohlc.py` | 读 date/high/close（52 周回撤需 high）|
| `industry_lookup.py` | 股票→行业映射 |
| `extended_fields_fetch.py` / `extended_fields_schema.py` / `ths_amount_parse.py` | akshare(THS) 领先字段拉取 + schema + parse；`--num-shards/--shard` 多进程分片（4 路零限流，10 路被 THS SSLError/RemoteDisconnected 限流）|
| `tests/test_rq3_signals.py` | **15 passed**（含 look-ahead guard 回归测试）|

## 数据地图

```
data/                                              ← 永久数据（gitignored）
├── financial_quarterly/cn-equity/{code}.csv       ← ~5642 票单季财报 11 列（2016+，~40 季）
├── kline/cn-equity/day/qfq/{code}.csv             ← 5765 票 qfq。~47% 从 2019-01-02 vendor floor 起 → 已被 forward_returns gap guard 处理
└── index/sh000300.csv                             ← 沪深 300（2016-07+）

research/rq3/
├── cache/extended/                                ← 领先字段缓存，5640 票(100%)，THS 三表，4 路分片拉取
└── output/2026-05-29/
    ├── master_table.csv                           ← 189006 行 × 50 列（5641 票）核心产物（已 clean 重跑）
    ├── clean_signal_alpha.csv                     ← 8 信号 + any/control × 5 horizon（clean）
    ├── clean_stretch_decay.csv                    ← pnl_dual × 4 拉伸桶 × 5 horizon（clean，核心表）
    ├── clean_oos_by_year.csv                      ← pnl_dual D+240 按锚点年（clean，regime 依赖）
    ├── clean_actionable_combo.csv                 ← 量价齐升+fresh/mod vs overstretched（clean）
    ├── rerun_clean.log / rebuild_with_extended.log ← clean 重跑 / 领先字段补齐后重建日志
    └── (旧)signal_alpha_analysis.csv 等            ← Phase4 agent 产物，含污染，已被 clean_*.csv 取代，勿引用
```

## 关键运行命令

```bash
# hook：python 必须紧跟 uv run（--no-sync 夹中间会被 deny 提示 'always use uv'）。venv 已同步时不联网。
uv run python -m rq3.master_table                  # 全市场 clean 重跑（约 1h）
uv run python -m rq3.master_table --limit 100      # 冒烟
uv run python -m rq3.clean_alpha_report            # 刷新 4 张 clean 结论表
uv run --no-sync pytest tests/test_rq3_signals.py  # 15 passed（不含 python 字面量，hook 不拦）
# 领先字段全市场拉取：4 路分片(10 路会被 THS 限流)，--skip-existing 可续跑
for k in 0 1 2 3; do uv run python -m rq3.extended_fields_fetch --skip-existing --sleep 1.2 --num-shards 4 --shard $k & done; wait
```

## 下一步（按业务价值）

1. ~~补领先字段全市场拉取~~ ✅ 已完成（5640 票 100%）；~~领先信号去板块 β~~ ✅ 已查（非 AI 集中，全市场 alpha ≈ P&L 水平，无增量）。
2. **加 regime filter（当前最高价值）**：PPI 同比 / 沪深300 趋势作开关，熊市年（2020/2023）关闭信号——把"周期跟随者"变成可用工具的关键。
3. **fresh 桶 recency truncation 修正**：720d fresh vs over 跨锚点年 cohort，需对齐年再比，进一步排除幸存者偏差。
4. **量价齐升 vs no-signal 对照长窗增益微弱**值得深挖：720d 信号几乎被对照追平，提示长窗"alpha"含小盘/样本期 drift；可加规模中性或对照差分。
5. **领先信号既无增量 alpha**：可从信号库精简（YAGNI），或转向"领先信号做拐点择时、P&L 做确认"的组合而非独立 alpha 源。

## 给接手 agent 的提醒

- 项目 CLAUDE.md：源文件 200 行硬上限、SRP、中文、uv（python 紧跟 uv run，见 CLAUDE.md Tooling 避坑）
- 用户全局：仓库默认私有、**不主动 commit/push**（本轮未 commit，写文件落地即可）
- 数据是 source of truth：look-ahead 已在源头修复，clean_*.csv 为准；旧 signal_alpha_analysis.csv 等含污染勿引用
- 真正稳健的结论是**拉伸过滤**（overstretched 量价齐升=负 alpha），量价齐升信号本身弱且 regime 依赖——不要把它当独立 alpha 源宣传
