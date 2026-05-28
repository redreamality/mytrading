# RQ2：涨价品种 × 财报印证漏斗

LLM 自驱动周度筛查工作流，把"涨价公告 → 行业级确认 → 财报印证 → 估值标注"四步漏斗固化成可重跑流水线。一份 SOP，新 agent 看完即能独立执行。

## 1. 目的与范围

**目标**：在 A 股日线粒度下，找当前**正在涨价**且**财报已印证经营好转**的公司，作为价值/景气方向的候选清单。

**适用边界**：
- 仅 A 股主板 / 创业板 / 科创板（排除 ST、退市、B 股、北交所）
- 日线级，不做日内
- 输入信号是上市公司涨价**公告**，不覆盖未公告的隐性提价
- 输出是**研究候选池**，不是交易信号；持续性判断必须人工兜底（§9）

## 2. 方法论：4 步漏斗

| 步骤 | 做什么 | 为什么 |
|---|---|---|
| Step1 信号池 | 巨潮 `searchkey` 抓涨价公告，按 11 keywords + 18 黑名单清洗 | 公司层涨价信号源头 |
| Step2 行业映射 | 给每家命中公司打申万一级行业标签；若同行业 ≥ 2 家发同期涨价公告则 `industry_confirmed=True` | 区分孤例 vs 行业级提价潮 |
| Step3 财报印证 | 拉最近 6 季度财报，按 4 维度打分（毛利率↑/营收 yoy>0/扣非净利 yoy>0/OCF 健康），`confirmation_score ≥ 3` 才保留 | 公告是嘴，财报是腿 |
| Step4 估值标注 | 拉 PE-TTM + 3 年分位，**不做硬过滤**，只在候选 csv 上标注 | 估值留人工判断，不机械砍 |

## 3. 运行方式

```bash
uv run --no-sync python -m rq2 run                     # 完整 4 步
uv run --no-sync python -m rq2 run --smoke             # 跳过 Step4 估值
uv run --no-sync python -m rq2 fetch-announcements --start 2025-01-01 --end 2026-05-27
uv run --no-sync python -m rq2 fetch-financials --codes 601579,600059 --lookback 6
```

常用参数：
- `--announcement-lookback-days N`（默认 540 ≈ 17 个月，A 股涨价稀疏需长窗口）
- `--min-confirmation-score N`（默认 3，0-4 整数）
- `--keywords kw1,kw2,...`（覆盖 `juchao.DEFAULT_KEYWORDS`）
- `--force-refresh`（忽略 cache 重抓）

**必须用 `uv run --no-sync`**：uv sync 会走 aliyun mirror，Windows 下 socket 10013 报错。

## 4. 数据来源与优先级

| 维度 | 来源 | 接口 | 备注 |
|---|---|---|---|
| 公告 | 巨潮 cninfo | POST `http://www.cninfo.com.cn/new/hisAnnouncement/query` | **不要**用 `akshare.stock_zh_a_disclosure_report_cninfo`（强制 symbol 非空，0 行时列名 KeyError） |
| 财报 | akshare | `stock_financial_abstract` / `stock_financial_report_sina` | 季度粒度 |
| 行业映射 | 东财 → akshare 申万降级 | `stock_board_industry_name_em` / `stock_individual_info_em` | **东财 `push2.eastmoney.com` 当前不稳**（§8） |
| 估值 PE | akshare | `stock_a_indicator_lg` | 3 年分位本地算 |

**公告数据落地路径**（基建标准，与 `data/kline / corporate_actions / financial` 对齐）：

```
data/announcements/cn-equity/price_hike/all.csv     主题大表，主键 = announcement_id (upsert 增量)
```

字段：`announcement_date, stock_code, stock_name, title, url, keyword_matched, announcement_id, ingest_date`。

`fetch-announcements` 子命令按年分段抓取（每段限速 ≥1s），自动 upsert 进大表。lessons 留在 `research/rq2/cache/announcements/keyword_calibration.md`（研究结论性质，与数据分离）。

## 5. 决策准则

**Step3 财报印证**（4 维度，每维 0 或 1）：
1. `gross_margin_rising`：最近一期毛利率 > 上一期
2. `revenue_growing`：营收 yoy > 0
3. `dnrnp_growing`：扣非归母净利 yoy > 0
4. `ocf_healthy`：经营现金流净额 / 净利润 ≥ 0.5

阈值：`confirmation_score ≥ 3` 进 Step4；可调（`--min-confirmation-score`）。

**Step2 行业级信号**：同 `industry` 内 ≥ 2 家命中公告 → `industry_confirmed=True`。不强制要求；孤例公司也能进 Step3，标签留给人工读。

**Step4 估值**：不过滤，只标 `pe_ttm` 和 `pe_3y_percentile` 列。分位 > 80% 时由人工兜底（§9）。

## 6. 输出物规范

每次 run 写到 `research/rq2/output/{run_date:%Y-%m-%d}/`：

| 文件 | 内容 |
|---|---|
| `candidates.csv` | 候选清单，22 列（见下） |
| `funnel_stats.json` | 各步输入/输出/耗时 + run metadata |
| `report.md` | 漏斗表 + 元信息 + 候选 markdown 表 |

`candidates.csv` 字段：`stock_code, stock_name, industry, industry_confirmed, latest_announcement_date, latest_announcement_title, confirmation_score, gross_margin_rising, revenue_growing, dnrnp_growing, ocf_healthy, last_close, pe_ttm, pe_3y_percentile, notes, url, keyword_matched, announcement_id, gross_margin_delta, revenue_yoy, deduct_nrnp_yoy, ocf_to_net_profit_ratio`。

第一轮真实输出（2026-05-28，non-smoke）：

| 代码 | 公司 | 行业 | industry_confirmed | 公告日 | score | 毛利率Δ | 营收yoy | 扣非yoy | OCF/净利 |
|---|---|---|---|---|---|---|---|---|---|
| 601579 | 会稽山 | 未知 | False | 2025-04-01 | 4 | +1.13% | +3.94% | +24.08% | 0.88 |

## 7. 每周运行 SOP

agent 每周一早 9 点跑：
1. `uv run --no-sync python -m rq2 run`
2. 输出归档自动到 `research/rq2/output/{今日}/`
3. **检查清单**：
   - 候选数 < 3 → 调小 `--min-confirmation-score`（3→2）重跑；若仍 < 3 见 §9 人工兜底
   - 候选数 > 30 → 调大 `--min-confirmation-score`（3→4）
   - 任一 step 报错 → 看 `funnel_stats.json` 找 step；东财问题见 §8
4. **看 actionable_candidates.csv 的 `recommendation` 字段**（Step6 决策树输出）：
   - `strong_buy`：行业 tier=strong + 财报 score≥3 + 公告 ≤30 天 + PE 3年分位<70。直接进观察池
   - `watch`：strong/medium tier 但 days 30-60 或 score=2。准备但不下单
   - `pass`：weak tier 行业（食品饮料/小金属/钢铁/塑料等）。即使财报印证过也不推 — 历史 alpha 弱
   - `alpha_consumed`：days>60 或 current_excess≥中位数 alpha×0.8。已错过最佳窗口
5. 在 `report.md` 末尾追加"本周观察"节，结构：本周候选 / 行业级信号 / 与上周 diff / 待人工判断项

### ⚠️ 期望收益基准（关键认知更新，Task #11/12）

旧版基于 N=50 手动子集得出"D+60 平均超额 +17.9%、胜率 64%"，**存在存活者偏差**。

Task #11 扩词后 N=298 大表的真实分布：
- D+60 **均值** +8.77%（被少数大涨拉高）
- D+60 **中位数** +2.45% ← **策略期望应基于此**
- 全集胜率 55.7%（旧 N=50 = 64% 是幸存者高位）
- 行业 β 主导：钛白粉/化学原料 tier=medium (t=4.8, win=57%)，食品饮料 tier=weak (t=0.23, win=37%)

**操作含义**：
- 期望收益按 D+60 中位数 +2.45%，**不要按均值 +8.77% 设预期**（避免追高失望）
- 行业 tier 比单股财报印证更重要 — 一只食品饮料股 score=4 仍是 pass，因为行业整体不显著
- `actionable_candidates.csv` 的 `expected_remaining_alpha_median` 列已自动按中位数计算，参考它做仓位/止盈

### Step6 行业 alpha tier 维护

- `data/announcements/cn-equity/price_hike/industry_alpha_profile.csv` 是 tier 数据源
- 每次大表扩容（fetch-announcements 后）应 rerun `uv run --no-sync python -m rq2 build-industry-profile` 刷新 tier
- tier 门槛硬编码在 `src/rq2/industry_alpha.py::_classify_tier`：strong = N≥10 ∧ t≥3 ∧ 胜率≥60%；medium = N≥5 ∧ t≥2 ∧ 胜率≥55%；其余 weak

### ⚠️⚠️⚠️ OOS 严格验证结论（关键，Task #15）

Task #13 in-sample 看到的"score=2 是 sweet spot, medium×score=2 中位数 +14.7% win 71%" **被 Task #15 严格 OOS 翻盘**：

5 fold OOS (2017~Y-1 训练 → Y 测试, Y∈{2020-2024})，N=191 OOS 样本：

| 分组 | N | mean | median | win | t |
|---|---|---|---|---|---|
| ALL_OOS | 191 | **-1.09%** | **-5.09%** | **39.3%** | -0.73 |
| score=4 | 21 | -8.83% | -7.83% | 19.1% | **-2.96 (显著为负!)** |
| score=2 | 56 | +2.10% | +0.09% | 50.0% | 0.78 (不显著) |
| medium×score=2 | 13 | +10.45% | -3.55% | 46.2% | 1.14 (N 太小, 均值被极少数大涨拉) |

按年:
- 2021 (钛白粉涨价潮): +3.58% 微正
- 2020/2022/2023/2024: 全负
- **2023 (PPI 通缩年): -6.05%, win 25%, t=-2.57 显著为负**

**结论：信号在严格 OOS 下整体 alpha 消失甚至变负**：
- in-sample 高 t / 高胜率严重过拟合，主要由 2021 涨价潮特例驱动
- A 股提价信号在 PPI 通缩年（2022-2024）失效，**单独使用毫无优势**
- score=4 反而显著为负 (t=-2.96) — 公告日已被市场充分定价

**SOP 操作含义**：
- **不要把这个 SOP 当作"周一跑一跑就能选股"的自动化工具**
- 仅在 PPI 同比上行 + 行业景气拐点已确认（人工判断）时启用候选筛选
- `actionable_candidates.csv` 的 `recommendation=strong_buy` **不能机械买入**，必须通过人工兜底（§9）二次过滤
- 期望收益按 OOS 中位数 -5%（不是 in-sample +2.45%），即"大概率亏 5%"的认知前提下做仓位

### 决策树为何不改

按 Task #16 "数据说话" 原则：
- 情景 B (OOS 退化) 落地，**actionable.py 决策树保持原版（strong tier + score≥3 → strong_buy）**
- 不引入 score=2 sweet spot 假设（已被 OOS 证伪）
- 不放宽 strong tier 门槛 (60% 胜率) — 反而应该收紧
- **真正的修正在认知层**：操作者必须理解信号的 OOS 局限，不能用 in-sample 数据骗自己

## 8. 已知坑 / lessons-learned

精简自 `research/rq2/cache/announcements/keyword_calibration.md`，每轮跑完追加：

**公告抓取层**：
- cninfo `searchkey` 是 secName + title 双字段匹配，不是全文搜索
- "涨价"二字在 2015-2024 十年 A 股标题命中 **0 次**
- "提价"是唯一高纯度真信号词（10 年 32 条全是真涨价，集中消费股）
- "调价" / "价格调整" **90%+ 是金融工具噪音**（转股价/回购价/换股价/激励价），必须靠 `DEFAULT_TITLE_BLACKLIST` 兜底
- "上调"单纯命中 17 个月 12 条全是评级上调，靠 `信用评级 / 信用等级 / 评级` 黑名单救
- **A 股 2025-2026 PPI 通缩 → 涨价公告本身极度稀疏**（17 个月才 2 条真信号），漏斗设计已容忍稀疏

**第三方服务层**：
- **东财 `push2.eastmoney.com` 持续 RemoteDisconnected**：`stock_board_industry_name_em` / `stock_individual_info_em` 经常挂，导致 Step2 行业映射降级为 `industry='未知' / industry_confirmed=False`
- 当前候选 csv 实际**缺 industry 真值 / pe_ttm / pe_3y_percentile / last_close**（首轮 2026-05-28 4 列都空），本轮先接受残缺
- 东财不稳定**不**触发 Step4 整步跳过；smoke 模式才跳

**环境层**：
- `uv run python ...` 会触发 sync 走 aliyun mirror → Windows socket 10013。**始终用 `--no-sync`**

## 9. 人工兜底环节

agent 不做、必须人工的：
1. **持续性判断**：涨价是供给侧（产能出清，周期反转）还是需求脉冲（一次性 hike）？读公告全文 + 行业研报。
2. **单一产品收入占比**：会稽山黄酒占总收入 90%+ 还是 30%？需要读财报附注，自动化困难。
3. **库存周期阶段**：被动去库 / 主动补库 / 主动去库 —— PPI + CRB + 行业库存数据交叉判断。
4. **估值分位异常**：`pe_3y_percentile > 80%` 时不能机械踢，可能是景气反转初期。
5. **公告噪音漏网**：黑名单未覆盖到的金融工具类标题，每周复盘 `candidates.csv`。

## 10. 后续迭代路径

按优先级：

1. **替换东财行业依赖** —— 改用 akshare 申万源 / mootdx 本地缓存，消除 Step2 降级
2. **补行业级价格信号源** —— 公告信号 17 个月才 2 条远不够；接入百川资讯 / Mysteel 钢铁价 / 商品期货主力合约月度涨跌幅。这是 RQ2 从"看公告"升级到"看产业链价格"的关键扩张。
3. **LLM 语义二次过滤公告** —— 现在靠 keyword + 黑名单的硬规则；引入 LLM 读全文判断"产品涨价 vs 金融工具调价"，降低关键词维护成本
4. **回测验证 alpha** —— 把历年候选清单作为持仓集回测 1-3 个月 forward return，验证"涨价 + 财报印证"是否真的有超额
5. **付费数据接入入口** —— 当 akshare/cninfo 不足时（高频财报、行业β、龙虎榜），预留 Wind / Choice API 适配位

## 免责声明

本研究仅用于学习与技术研究，不构成任何投资建议。
