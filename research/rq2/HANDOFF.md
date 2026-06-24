# RQ2 工作流 Handoff

**接手人**：进入 mytrading 的新 agent
**移交日期**：2026-05-29
**当前状态**：第一轮研究完整闭环 + OOS 验证已落地。等下一轮方向决策。

---

## 30 秒 TL;DR

1. **业务结论**：RQ2 "涨价 + 财报印证" 漏斗在 A 股 **OOS 严格验证下 alpha 为负**（5 fold N=191, ALL 中位数 -5.09%, 胜率 39.3%, t=-0.73）。in-sample 看似强 (t=5.13) 是过拟合，主要由 2021 钛白粉涨价潮拉动。
2. **代码 + SOP 完整**：`src/rq2/` 完整模块，`docs/research/rq2-涨价财报印证.md` 207 行 SOP（含 OOS 警告章节）。三次 commit 已落地（048d2fe / 821d754 / c3848bf）。
3. **基建已立**：`data/financial_quarterly/cn-equity/` 全 A 股单季财报基建（Task #14 后台跑已 98%, ~5642/5765）。这是永久数据资产，未来任何信号研究都可复用。
4. **当下 actionable**：跑 `uv run --no-sync python -m rq2 run` 出 6 行候选，**0 strong_buy**，符合 OOS 结论。

## 当前 Git 状态

```
c3848bf  feat(rq2): 严格 walk-forward OOS 验证推翻 in-sample 结论
821d754  feat(rq2): 扩词 N=298 + 漏斗 walk-forward 验证 + actionable 决策树
048d2fe  feat(rq2): 涨价品种 + 财报印证 5 步漏斗工作流首版
```
26 个非 RQ2 主代码 modified 未 commit（mytrading 主项目其他工作，不要碰）。

## Task 状态

| Task | 状态 | 备注 |
|---|---|---|
| #14 全市场财报本地化 | 🟡 后台跑 98% | `data/financial_quarterly/cn-equity/` 已 5642/5765，~10 分钟内自然完成 |
| #15 严格 walk-forward OOS | ✅ | 推翻 in-sample，5 fold 全部记录 |
| #16 最终决策树 + actionable rerun | ✅ | 决策树未改（OOS 退化按原则回退）|

## 代码地图（src/rq2/）

| 文件 | 行数 | 职责 |
|---|---|---|
| `cli.py` | 151 | argparse 入口，5 子命令 |
| `cli_handlers.py` | 72 | CLI handler 函数抽离 |
| `paths.py` | 30 | 缓存/输出目录常量 |
| `pipeline.py` | 181 | RQ2Config + run_rq2 / fetch / validate 入口 |
| `funnel.py` | 136 | step1-4 漏斗主逻辑 |
| `sources/juchao_client.py` | 122 | cninfo HTTP 客户端（限速 + retry）|
| `sources/juchao.py` | 161 | 提价公告搜索 + upsert 大表 |
| `sources/akshare_financials.py` | 135 | THS 单季财报 + 4 布尔 + score |
| `sector_index.py` | 97 | 股票→行业映射（优先本地）|
| `industry_alpha.py` | 102 | 行业 tier 计算（strong/medium/weak）|
| `actionable.py` | 143 | Step6 决策树（recommendation）|
| `event_study.py` | 192 | Step5 事件研究 D+N 超额收益 |
| `kline_loader.py` | 43 | 纯本地 K 线 / 沪深 300 加载 |
| `signal_validation_runner.py` | 45 | Layer 2 信号 alpha 验证 |
| `walkforward.py` | 170 | in-sample 倒推漏斗（Task #13）|
| `strict_walkforward.py` | 189 | 5 fold OOS（Task #15）|
| `report.py` | 100 | 输出 csv/json/md |

所有文件 ≤ 200 行硬上限（项目 CLAUDE.md 要求）。

## 数据地图

```
data/                                             ← 永久数据（gitignored）
├── announcements/cn-equity/price_hike/
│   └── all.csv                                   ← 318 条提价公告大表（10 年）
├── financial_quarterly/cn-equity/                ← Task #14 全市场单季财报（98% 跑完）
│   └── {code}.csv                                ← 11 列：revenue_yoy, gross_margin, dnrnp_yoy, ocf_to_net_profit_ratio 等
├── kline/cn-equity/day/qfq/                      ← 5765 只票 K 线（mytrading 主项目维护）
├── index/sh000300.csv                            ← 沪深 300（自 2016-07）
└── financial/gpcw20260331.csv                    ← mootdx Affair 2026Q1 一期（RQ2 没用）

research/rq2/                                     ← RQ2 工作区
├── cache/
│   ├── financials_history/                       ← 78 票完整历史（OOS 验证用）
│   ├── financials/                               ← 6 票当下漏斗命中缓存
│   ├── announcements/keyword_calibration.md      ← 关键词 lessons（含 Task #2/#6/#10/#11）
│   ├── announcements/extra_keywords.md           ← 方法 2 财报反推发现的词
│   └── sector_index.json                         ← 股票→行业反向索引
└── output/2026-05-29/                            ← 最新跑出的输出
    ├── candidates.csv                            ← 完整漏斗结果（带 step5）
    ├── actionable_candidates.csv                 ← Step6 决策树结果（6 行, 0 strong_buy）
    ├── signal_validation.md                      ← Layer 2 统计表（N=298 in-sample）
    ├── walkforward_validation.md                 ← Task #13 in-sample 倒推
    └── strict_walkforward.md                     ← Task #15 OOS 5 fold（关键文件）
```

## 关键运行命令

```bash
# 全部用 --no-sync（uv sync 走 aliyun mirror 撞防火墙 os error 10013）
uv run --no-sync python -m rq2 --help              # 列子命令
uv run --no-sync python -m rq2 fetch-announcements --start 2016-07-01 --end 2026-05-29
uv run --no-sync python -m rq2 run                 # 完整 5+1 步漏斗
uv run --no-sync python -m rq2 validate-signal     # Layer 2 in-sample alpha
uv run --no-sync python -m rq2 strict-walkforward  # 5 fold OOS
uv run --no-sync python -m mytrading data sync --ths-quarterly  # 全市场财报（Task #14）
```

## 8 条关键 lessons（避免重蹈覆辙）

1. **uv sync 防火墙**：直接 `uv run` 会触发 sync 撞 aliyun mirror socket（os error 10013）。永远用 `--no-sync`。
2. **东财 push2 不通**：`ak.stock_zh_a_hist` / `stock_board_industry_name_em` 持续 RemoteDisconnected。降级用本地 `data/kline/` 和 `MarketDataPaths`。
3. **cninfo searchkey 是字段精确匹配**（secName + title），不是全文搜索。
4. **A 股标题"涨价"二字 10 年 0 命中**：监管偏好中性措辞"调整产品价格"（212 条金矿）而非"上调/涨价"。**LLM 同义词联想会漏监管语言模式**，必须从财报正文反推（方法 2）。
5. **扩窗口数量级会暴露质变噪音**：17 个月窗看不到的 219 条债券票面利率公告，10 年窗口才暴露。黑名单需要随窗口扩展更新。
6. **N=50 是存活者偏差**：高 t / 高胜率 / 高均值都因为样本里都是"已知典型涨价案例"。扩到 N=298 后中位数从 +10% 降到 +2.45%，揭穿存活者偏差。
7. **score=4 不是最优**：财报最好的票 OOS t=-2.96 显著负 —— 市场对完美财报票已 price-in。
8. **行业 β 主导**：2021 钛白粉涨价潮（化学原料 medium tier）拉走绝大部分 in-sample alpha，剔除后信号崩塌。

## OOS 严格验证关键数字（c3848bf commit）

| 切片 | N | D+60 中位数 | 胜率 | t-stat |
|---|---|---|---|---|
| in-sample (score=2) | 95 | +10.27% | 66.3% | +5.13 |
| **OOS ALL** | **191** | **-5.09%** | **39.3%** | **-0.73** |
| OOS score=4 | 21 | -7.83% | 19.1% | **-2.96** ⚠️ |
| OOS 2023 (PPI 通缩) | 32 | -6.71% | 25% | -2.57 ⚠️ |
| OOS 2021 (钛白粉潮) | 73 | -2.33% | 42% | +1.14 |

## 三个 agent 当前状态（teams/rq2-price-hike）

- `infra-lead` (blue) — idle，可调用做收尾 git 工作
- `announcement-scraper` (green) — idle，最熟 cninfo + 关键词
- `financials-fetcher` (yellow) — idle，最熟 akshare + 事件研究 + OOS

**协调风格**：每个任务发 DM 派活 + TaskCreate 跟踪。idle 时不要互相主动 chat（早期淹没过用户视野）。

## 下一步可选路径

按业务价值排序：

1. **接受 OOS 结论归档 RQ2**：把 RQ2 标记为"研究方法论范式 + 不稳定的市场结构敏感工具"，开 RQ3 新方向。
2. **深化 RQ2 加 timing 层**：核心问题是漏斗无法判断"涨价周期起点 vs 末尾"。可加：
   - 商品价格 leading indicator（百川 / Mysteel，付费源）
   - PPI 同比 / CPI 同比作 market regime filter（PPI 上行期才启用漏斗）
   - 卖方研报涨价跟踪二次过滤
3. **复盘沉淀方法论 SOP**：把整个 RQ2 流程（in-sample → OOS → 反转）写成 `docs/methodology.md`，供未来研究复用。
4. **重新检视 N=298 大表的行业分布偏斜**：化学原料 153 条占 48%，统计上可能就是"钛白粉行业研究"。可考虑按行业拆分独立验证。

## 给接手 agent 的提醒

- 项目 CLAUDE.md：源文件 200 行硬上限、SOP §10 lessons 必读、中文交流、uv 包管理
- 用户全局规则：所有仓库默认私有、不主动 commit（用户明示再做）
- 数据是 source of truth：OOS 退化就如实回退，不调参追漂亮结果
- agent 派活前先 SendMessage 同步意图，避免误并发改同一文件
- pipeline.py 当前 181 行，新加扩展前先评估是否要拆 `step5_runner.py` 之类
