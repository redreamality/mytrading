# RQ3：财报驱动的量价齐升 / 戴维斯双击全市场扫描

弃用"提价公告门"，直接全市场扫描所有单季财报，让财报本身暴露量价齐升信号。一份 SOP，新 agent 看完即能独立执行 + 复现对抗验证结论。

## 1. 目的与范围

**核心直觉**："销量变大 + 产品涨价 = 好公司戴维斯双击的硬逻辑"。量↑+价↑ → 营收量价两端增长 → 毛利扩张 → 扣非净利增速 >> 营收增速（经营杠杆）→ EPS↑ 同时 PE 重估 → 双击。

**目标**：在全市场 ~5642 票单季财报上扫描 8 条财务信号，量化 D+60/120/240/480/720（1/2/3 年）的超额收益（vs 沪深300），并把"股价拉伸度"作为协变量量化 fresh vs 已拉伸的 alpha 衰减。

**适用边界**：
- 全 A 股（主板/创业板/科创板/北交所），财报覆盖 2016Q2+
- 日线级，不做日内
- 输出是**研究结论 + 候选信号排名**，非交易信号；持续性/仓位必须人工兜底（§9）

## 2. 为什么弃用公告门（RQ2 教训）

RQ2 用"提价公告"作漏斗第一道门，**结构性漏掉了所有没发提价公告的双击案例**：光模块（中际旭创 300308 / 新易盛 300502 / 天孚通信 300394，AI 需求驱动）、PCB（沪电 002463 / 生益 600183 / 胜宏 300476）。这些公司涨价+放量只体现在财报，不在公告里。

RQ2 严格 OOS alpha 为负（N=191 中位数 -5.09% t=-0.73），因为存活样本被 2021 钛白粉公告潮污染（选择性偏差），in-sample t=5.13 是过拟合假象。

**RQ3 根本改造**：彻底弃用公告门，全市场财报直扫。**反例审计已验证**：6 只反例全部进入 master_table（每只 30 个 clean 季度行，pnl_dual 信号点亮 7-19 次），不再被结构性漏掉（§7 (a)）。

## 3. 信号库（8 条）

| id | 类别 | 触发逻辑 | 领先 |
|---|---|---|---|
| `pnl_quantity_price_dual` | 纯P&L基线 | revenue_yoy>0 ∧ 毛利率同比扩张 ∧ deduct_nrnp_yoy>revenue_yoy | 否 |
| `single_q_gm_inflection` | 单季拐点 | 毛利率环比>0 ∧ 同比>0（回应"两季太慢"） | 否 |
| `single_q_dnrnp_acceleration` | 单季拐点 | dnrnp_yoy>0 ∧ 环比加速>0.5 | 否 |
| `operating_leverage_proxy` | 经营杠杆 | dnrnp_yoy − revenue_yoy > 0.02（区分真涨价 vs 薄利多销） | 否 |
| `contract_liabilities_surge` | 领先#1 订单 | 合同负债(+预收)同比>50% ∧ 环比>0 | **是** |
| `inventory_cycle_inflection` | 领先#2 库存 | DIO 环比下行 ∧ 营收加速 ∧ dnrnp_yoy>0 | **是** |
| `capex_capacity_expansion` | 领先#3 扩产 | 在建工程同比>30% 或 capex 现金流同比>30% | **是** |
| `ocf_quality_gate` | 质量闸门 | ocf_to_net_profit_ratio>0.8（过滤应收/存货堆积假双击） | 否 |

注：spec notes 文本写"9 条"，signals JSON 实际 8 条，已全部实现。3 条领先信号依赖 akshare 额外拉取（资产负债表/现金流量表），目前**仅 ~26 票有 extended 缓存**，其余票优雅降级为 P&L-only（返回 False）。全量回测前需先跑 `extended_fields_fetch` 全市场拉取。

## 4. 锚点与无 look-ahead 约束

- **锚点 anchor_date = report_period + 60 自然日**（保守披露滞后近似；季报/年报实际披露在期末后 1-4 个月）。绝不用 report_period 当天建仓。
- 信号只用 `disclose_date <= anchor_date` 的历史季（`master_table.py::visible_quarters`，已校验无穿越）。
- forward 起算：`date>=anchor_date` 第一个交易日 close 为基准；D+n=第 n 交易日/基准−1；超额=个股−沪深300同期。
- 全表不变量已校验：`anchor_date − report_period == 60d` 对每一行成立。

## 5. 运行命令

```bash
# 全部用 --no-sync（uv sync 走 aliyun mirror 撞 socket 10013）
# 注意：hook block-python-use-uv.cjs 要求 python 紧跟 uv run，不能插 --no-sync 在中间（§8）
uv run --no-sync python -m rq3.extended_fields_fetch --sleep 0.6 --skip-existing   # 全市场领先字段拉取(必须先跑)
uv run --no-sync python -m rq3.master_table --limit 100                            # 冒烟 100 票
uv run --no-sync python -m rq3.master_table                                        # 全市场 ~5642 票(后台跑约1小时)
```

产出 `research/rq3/output/2026-05-29/master_table.csv`（189006 行 × 50 列，5641 票）。

## 6. 决策准则与对抗验证结论

### ⚠️ look-ahead 污染（已发现并在源头修复，必读）

对抗验证发现并经独立复现确认的**致命数据缺陷**：本仓库 `data/kline/cn-equity/day/qfq/` 约 47% 的票从 vendor floor `2019-01-02` 才有数据，但 master_table 的锚点最早到 2016。原 `forward_returns.py` 用 `date>=anchor_date` 第一个交易日做基准，当锚点早于该票首个 K 线日时，**基准价取了锚点之后 1 年甚至多年的价格**，构成系统性 look-ahead。

复现数字：
- **47377 行（25.1%）锚点早于该票首个 K 线日**，look-ahead gap 中位数 **399 天**（min 1, max 6946）。
- 污染子集 alpha 被显著抬高：D+240 中位数污染组 +6.49% vs clean +1.12%（5.8x）。

**修复（2026-05-29）**：`forward_returns.py` 已加 `MAX_ENTRY_GAP_DAYS=20` —— 锚点离首个可成交 K 线 >20 天即返回全 None；clean 全市场重跑后污染行 forward 收益为 None，自动剔出统计。**当前 master_table.csv 与 clean_*.csv 已是源头干净数据，无需再手动过滤**；下方 clean-only 数字即源头干净结果（D+240 有效覆盖 116325/189006 = 61.5%）。复算用 `uv run python -m rq3.clean_alpha_report`。

### Clean-only 真实 alpha（look-ahead 剔除后，决策依据）

| 信号 | D+60 中位数 / win | D+240 中位数 / win | D+720 中位数 / win |
|---|---|---|---|
| pnl_quantity_price_dual | **+0.14% / 50.3%** | +2.67% / 53.4% | +8.96% / 58.1% |
| single_q_gm_inflection | **−0.65% / 48.3%** | +1.35% / 51.6% | +11.26% / 60.1% |
| single_q_dnrnp_acceleration | **−0.23% / 49.4%** | +3.07% / 53.7% | +12.06% / 61.2% |
| operating_leverage_proxy | **−0.54% / 48.6%** | +1.99% / 52.5% | +11.57% / 60.6% |
| ocf_quality_gate | **−0.81% / 47.9%** | +1.70% / 52.1% | +12.80% / 61.5% |
| contract_liabilities_surge | −0.10% / 49.7% (n=21849) | +3.38% / 54.0% (n=19607) | +11.4% / 60.4% (n=13490) |
| inventory_cycle_inflection | −0.59% / 48.5% (n=22110) | +2.42% / 53.0% (n=19778) | +12.6% / 61.2% (n=12468) |
| capex_capacity_expansion | −1.05% / 47.3% (n=71576) | +0.82% / 51.0% (n=65065) | +9.7% / 58.8% (n=42158) |

**读法**：
1. **短窗（D+60）中位数对所有 P&L 信号近零或为负**，胜率 ~48-50%（掷硬币）。"财报披露后 60-90 天就有 run" 的故事**在 clean 数据上不成立**。
2. alpha 只在 D+240+ 才显现，且中位数温和（+1.3%~+3% @240d；+9%~+13% @720d）。均值远高于中位数（右偏，靠少数大涨拉动）。
3. **领先三信号已全市场补齐(5640 票)重评**：大规模点亮(28k/30k/91k 行)后 D+240 中位数回落到 +0.8%~+3.4%，与基础 P&L 量价齐升(+2.6%)同档，扩产最弱（+0.82%，D+60 −1%）。并非 AI 集中（top3 行业~28%，剔 AI/PCB 仅衰减 5-27%）。**订单/库存/扩产领先信号不比基础量价齐升更能预测双击**——之前 26 票样本的 +25~44%/剔板块崩 63-72% 是小样本+AI 集中假象。

### 拉伸分桶决策（用户诉求 #3，clean 数据上最稳的发现）

clean 数据上，对 `pnl_quantity_price_dual` 按 stretch_bucket 分桶（年度内横截面分位）：

| 桶 | D+60 中位数 | D+240 中位数 | D+720 中位数 |
|---|---|---|---|
| Q1_fresh | +3.24% | +5.64% | +21.8% |
| Q2_moderate | +1.78% | +4.60% | +14.7% |
| Q3_extended | +0.16% | +4.60% | +12.3% |
| **Q4_overstretched** | **−3.21%** | **−2.14%** | **−4.64%** |

**Q4_overstretched 在所有 horizon 中位数为负，胜率 43-46%**。fresh − overstretched Δ中位数 = +6.3%（60d）→ +22%（720d），单调显著。**这是 RQ3 最稳的可操作结论**：剔除 overstretched 桶（股价已大幅拉伸的信号）能把负 alpha 样本切掉。

### 决策准则

1. **不要单独用任何 P&L 信号在 D+60 建仓**（中位数近零/负）。
2. **必须叠加拉伸过滤**：剔除 Q4_overstretched。仅用 fresh+moderate。
3. **horizon 选 D+240 或更长**（短窗无 alpha）。
4. 领先信号（合同负债/库存/扩产）样本太小 + 板块集中，**当作 watch 信号不当作独立 alpha 源**。

## 7. 反例审计与用户两个核心判断的正面回答

**(a) 提价公告是否真的漏掉了光模块/PCB？—— 是，已确认。**
- 6 只反例（300308/300502/300394/002463/600183/300476）**全部进入 RQ3 master_table**（每只 30 个 clean 季度行；pnl_dual 点亮 7-19 次/票）。RQ2 公告门 100% 漏掉它们，RQ3 财报直扫 100% 捕捉。这验证了用户"提价公告漏太多"的判断。
- **但**：单独构建的 6 票小表报出的 +49.6%/t=5.41 **被对抗推翻**——该数字混入了 2019 前 look-ahead 污染行，且 6 票全集中在 2021-2024 AI/PCB 超级周期。诚实陈述：财报直扫**确实不再结构性漏掉**这些案例（方法论修正成立），但这 6 票的超额是行业景气 β + 部分 look-ahead，不能当独立 alpha 证据。

**(b) 考虑股价拉伸后，fresh 信号是否才是 alpha 来源？—— 部分成立，方向确认。**
- clean 数据上拉伸分桶单调成立：fresh/moderate 正 alpha，overstretched 负 alpha。用户"已拉伸信号 price-in"的直觉正确。
- 但 fresh 桶的绝对 alpha 仍温和（D+240 中位数 +5.6%），且 fresh 样本在长 horizon 因近端数据缺失（recency truncation）严重缩水，720d 比较跨了不同 cohort，幸存者偏差未排除。

**行业 β 攻击裁决**：P&L 信号剔除 top 行业后基本稳健（衰减<5%）；但**领先三信号崩塌**——剔除 元件/通信设备/光学光电子/汽零等板块后，contract_liabilities 中位数从 +44% 跌到 +16%（−63%），capex 从 +31% 跌到 +9%（−72%）。领先信号的高 alpha 主要是 2020-2024 AI 板块 β。

## 8. OOS 局限与已知坑

### Walk-forward OOS（clean 数据，按锚点年，任意信号并集，D+240）

| 年 | N | 中位数 | 均值 | t | win |
|---|---|---|---|---|---|
| 2019 | 10722 | **−7.09%** | +14.6% | +5.56 | 42.1% |
| 2020 | 11846 | **−14.4%** | +0.4% | +0.68 | 36.6% |
| 2021 | 13259 | +14.8% | +22.5% | +54.8 | 70.5% |
| 2022 | 14057 | +7.1% | +12.4% | +42.5 | 62.5% |
| 2023 | 15958 | **−10.5%** | −3.1% | −10.07 | 33.6% |
| 2024 | 16383 | +10.3% | +28.4% | +53.6 | 61.9% |

**信号是市场周期跟随者，不是稳定领先指标**：2021/2022/2024 强正被 2019/2020/2023 强负完全对冲。这与 RQ2 同样的教训——A 股供给侧/景气信号在熊市年（2020/2023）系统性失效。均值常正只因右偏，中位数才是 typical outcome。

### 已知坑 / lessons

1. **look-ahead 污染（已修复）**：见 §6。`forward_returns.py` 已加 `MAX_ENTRY_GAP_DAYS=20` gap guard，clean 全市场重跑后污染行 forward=None 自动剔出，master_table 与 clean_*.csv 为源头干净数据；`tests/test_rq3_signals.py` 含 guard 回归测试（15 passed）。
2. **uv hook 陷阱**：`~/.claude/hooks/block-python-use-uv.cjs` 的 allow 检查是 `before` 文本必须以 `uv run` **结尾**。`uv run --no-sync python` 因 `--no-sync` 夹在中间被误判 deny。规避：把脚本写成 `.py` 文件用 `uv run --no-sync 脚本.py`（无裸 python token），或 `python` 紧跟 `uv run`。
3. **uv sync 防火墙**：始终 `--no-sync`（aliyun mirror socket 10013）。
4. **东财 push2 不通**：领先字段优先 akshare THS（`stock_balance_sheet_by_report_sina` / `stock_cash_flow_ths`），避开 `stock_*_em`。
5. **THS `按报告期` 返回累计 YTD**（现金流/营业成本），资产负债表项是时点存量。引擎须先把累计流量 diff 成单季再算增速。
6. **预收/合同负债口径切换**：2017 前后字段互返 False，用 `contract_liabilities_merged`（合同负债 fillna 预收），绝不单用 raw。
7. **在建工程覆盖 63-82%**：资产轻公司/早年是真缺失，引擎优雅降级为 P&L-only，不要 reject。
8. **`_failures.csv` 杂项文件**：`list_market_codes()` glob 会捡到非股票文件触发 KeyError，应过滤非 6 位/下划线前缀文件名。
9. **领先字段已全市场补齐(5640 票)**：`extended_fields_fetch` 用 `--num-shards`/`--shard` 4 路分片拉取（4 路零限流；10 路被 THS basic.10jqka.com.cn 限流 SSLError/RemoteDisconnected）。续跑用 `--skip-existing`。
10. **720d 覆盖仅 59%**：2024-2025 锚点不满 720 交易日，长窗结论不可信，保守靠 60-240 天窗（覆盖 85-93%）。

## 9. 人工兜底环节

agent 不做、必须人工的：
1. **涨价持续性**：供给侧出清（周期反转）vs 需求脉冲（一次性）？读行业研报 + 产业链价格。
2. **板块新鲜度**：领先信号高 alpha 来自 AI/PCB 2020-2024 β，下一周期是否已切换？静态规则不可外推。
3. **市场 regime**：2020/2023 熊市年信号系统性失效，须叠加 PPI 同比 / 指数趋势作 regime filter。
4. **拉伸度二次确认**：Q4_overstretched 机械剔除外，景气反转初期的高 stretch 可能是真双击起点，人工判断。
5. **单一产品收入占比 / 库存周期阶段**：读财报附注，自动化困难。

## 10. 免责声明

本研究仅用于学习与技术研究，不构成任何投资建议。所有结论受 look-ahead 污染修正、样本/缺字段/3 年窗/幸存者偏差约束，详见 HANDOFF.md。



