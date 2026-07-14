# autoresearch — 自主迭代量化策略 (v2)

LLM 自驱动的策略研究循环。改编自 [karpathy/autoresearch](https://github.com/karpathy/autoresearch)，把 "5 分钟训练 LLM 刷 val_bpb" 换成 "回测刷 sharpe_ratio"。

## v1 → v2 主要变更

v1 跑了 15 轮实验只产出 1 个 keep，复盘后定位了 9 个流程问题。v2 落地全部修复：

| # | v1 问题 | v2 修法 |
|---|---|---|
| 1 | IS+OOS 单次切分，2024 vs 2025 市场结构差异巨大 | walk-forward：3 个窗口 (2 dev + 1 holdout) |
| 2 | 决策"严格 ≥ baseline"，几乎所有实验自动 discard | 容忍带（dev 退化 ≤ 0.10 即可）+ 一致性（多窗口） |
| 3 | TSV 只记 sharpe/return/DD，看不出"为什么" | 加 profit_factor / win_rate / payoff，含跨窗口分布 |
| 4 | 没有 lessons-learned 闭环，下个 LOOP 重复试同样实验 | §11 维护 lessons 节，新 LOOP 强制读 |
| 5 | NEVER STOP 死磕容易过拟合 | 3 次连续 discard 强制写 reflection |
| 6 | 不能改 BacktestConfig 默认，导致 holding_days 与策略错配 | 白名单加 `cli/backtest.py` 默认（baseline 必须重跑） |
| 7 | score 函数无效是真 bug，反复浪费实验 | 写入 lessons "已知无效杠杆"，跳过 |
| 8 | 诊断 helper 无规约，每次乱建乱删 | `scripts/research/diagnose_*.py` 命名约定 |
| 9 | 单回测决策，统计噪声大 | walk-forward 多段中位数 + min/max 范围 |

## 1. 启动设置

由 LLM 与人类合作完成：

1. **选目标策略/因子方向**：从 `bbi_kdj`/`peak_kdj`/`bbi_short_long`/`breakout_volume`/`big_bullish`/`super_b1`/`inst_accumulation`/`zhixing_b2`/`zhixing_b2_parallel`(若已注册)/`zhixing_b3_basic`/`zhixing_pull_ticket`/`zhixing_brick_turn` 任选一个；也可以从 `C:\Users\Remy\sensedeal\code\projects\personal\【investment\quant-notes\wiki` 的 `因子-*`、`策略-*` 页面选择一个可日线量化的公共因子方向。
2. **约定 run tag**：基于日期（如 `may7-zhixingb2`）。分支 `autoresearch/<tag>` 必须不存在。
3. **建分支**：`git checkout -b autoresearch/<tag>` 自当前 main。
4. **必读文件**：
   - `CLAUDE.md` — 项目硬约束（200/400 行、SRP、中文）。
   - `docs/strategies.md` — 策略说明。
   - `docs/domain/战法笔记/` 中目标策略对应战法笔记。
   - 若做 wiki 因子挖掘，先读 `quant-notes/wiki/索引.md` 和目标 `因子-*` / `策略-*` 页面。
   - 目标策略源码 + 它依赖的因子源码。
   - **本文件 §11 lessons-learned**（避免重复试错）。
5. **数据就绪**：`uv run python -m mytrading data sync --daily` 至少完成过一次。
6. **初始化 results.tsv**：在 root 创建带新 header 的空 `results.tsv`（gitignored）。
7. **跑 baseline**：用当前未改动的策略跑 walk-forward 全 3 窗口，作为表头记录。

## 2. 优化目标

主指标：**sharpe_ratio**，副指标：**total_return**，约束：**max_drawdown ≤ baseline 1.5×**。

自动优化阶段必须先使用 `--research-signal-mode`：放开持仓数量限制，并允许现金为负，避免 `max_positions=5` 把大部分信号截断。这个阶段只判断“信号本身 + 持仓/退出逻辑”是否有效；候选保留后，再用正式组合约束复测容量、排序和资金效率。

允许交易次数明显低于 baseline，前提是 Sharpe、回撤和跨窗口一致性更好；不要只因为交易次数下降就否决一个因子。但若 Dev1+Dev2 总交易过低，必须在 TSV/反思里标注统计意义不足，不可直接当作已验证 keep。

不再用单段 IS+OOS。改为 **3 段 walk-forward**，决策基于跨段中位数与一致性。

## 3. 评估协议（walk-forward, fixed）

3 个固定窗口：

| 窗口 | 区间 | 用途 |
|---|---|---|
| **Dev1** | 2024-01-01 ~ 2024-08-31 | 每实验都跑，决策依据 |
| **Dev2** | 2024-09-01 ~ 2025-04-30 | 每实验都跑，决策依据 |
| **Holdout** | 2025-05-01 ~ 2025-12-31 | 仅 keep 候选跑一次验证 |

回测命令模板（资本固定 80000）：

```bash
# Dev1
uv run python -m mytrading backtest --strategy <NAME> \
  --start 2024-01-01 --end 2024-08-31 --initial-capital 80000 \
  --research-signal-mode > run_dev1.log 2>&1

# Dev2
uv run python -m mytrading backtest --strategy <NAME> \
  --start 2024-09-01 --end 2025-04-30 --initial-capital 80000 \
  --research-signal-mode > run_dev2.log 2>&1

# Holdout (仅 keep 候选)
uv run python -m mytrading backtest --strategy <NAME> \
  --start 2025-05-01 --end 2025-12-31 --initial-capital 80000 \
  --research-signal-mode > run_holdout.log 2>&1
```

读出指标：

```bash
grep -E "Sharpe Ratio|Total Return|Max Drawdown|Total Trades|Win Rate" run_dev1.log
```

跨窗口聚合（写入 TSV）：
- `sharpe_med` = median(Dev1 sharpe, Dev2 sharpe)
- `sharpe_min` = min(Dev1, Dev2)
- `dd_max` = max(Dev1 DD, Dev2 DD)
- `pf_med` = median(profit_factor)
- 全部加上 holdout 列（仅 keep 候选有值）

## 4. 决策准则（容忍带 + 一致性）

### Keep 候选（dev 阶段）

全部满足：
- `sharpe_min ≥ baseline.sharpe_min - 0.10`（最差窗口不显著退化）
- `sharpe_med ≥ baseline.sharpe_med - 0.05` 且至少一个窗口改善 `≥ 0.15`（中位数稳定 + 至少有一个真实改善）
- `dd_max ≤ baseline.dd_max × 1.5`（任一窗口都不能爆雷）

### Keep 确认（holdout 阶段）

跑 holdout 窗口，要求：
- `holdout.sharpe ≥ baseline.holdout.sharpe - 0.15`（容忍带）
- `holdout.dd ≤ baseline.holdout.dd × 1.5`

### Discard 触发条件（任一即 discard）

- `sharpe_min < baseline.sharpe_min - 0.15`
- `sharpe_med < baseline.sharpe_med - 0.10`
- `dd_max > baseline.dd_max × 1.5`
- `total_trades < 20` 且没有明显高 Sharpe/低回撤优势（信号过少，无统计意义）
- holdout 退化超阈值

## 5. TSV 格式（11 列）

```
commit  sharpe_med  sharpe_min  return_med  dd_max  pf_med  win_rate_med  trades_total  holdout_sharpe  status  description
```

- `sharpe_med` / `sharpe_min` / `return_med` / `pf_med` / `win_rate_med`：Dev1+Dev2 的中位数 / 最差
- `dd_max`：Dev1+Dev2 的最大回撤
- `trades_total`：Dev1 + Dev2 总交易数
- `holdout_sharpe`：仅 keep 候选有值，否则 `-`
- `status`：`keep` / `discard` / `crash`
- `description`：commit 短描述（commit hash 已在第 1 列）

不再 commit `results.tsv`（gitignored）。

## 6. 可改 / 不可改边界

### 白名单（可以改）

针对 `bbi_kdj`：
- `src/mytrading/strategies/bbi_kdj.py` + `bbi_kdj_precompute.py`
- `src/mytrading/factors/b1_setup.py`（该策略依赖的因子）
- `configs/strategies.json` 中 `bbi_kdj` 块
- **新增**：`src/mytrading/cli/backtest.py` 中的 BacktestConfig 默认值（`max_positions` / `position_size` / `holding_days`）。**前提：改后 baseline 必须用同一份新默认重跑，TSV 重建 baseline 行。**

其它策略类比。**只能改本轮选定策略涉及的文件**。

### Wiki 因子挖掘补充

- 新因子必须先落在 `src/mytrading/factors/`，形成可复用 snapshot/builder，并补 focused 单元测试。
- 因子验证通过后，再新增或调整 `src/mytrading/strategies/` 下的策略组合候选；不要把跨层逻辑塞进因子。
- 每实现一个独立因子或策略组合就单独 commit。策略回测不理想时，公共因子可以保留；未验证通过的策略默认保持 `configs/strategies.json` 中 `enabled=false`。
- 修改策略行为、卖出信号或预计算路径时，必须加对应测试；`tests/**` 允许做与本轮实现直接相关的 focused 测试修改。

### 黑名单（不能改）

- `src/mytrading/backtest/engine*.py` / `metrics.py` / `daily_recorder.py` 等回测核心 — 评估 ground truth
- `data/**` 与 `src/mytrading/market_data/**`
- `src/mytrading/indicators/**`
- `src/mytrading/portfolio/**` / `stoploss/**`
- `tests/**`（每次 commit 前 `uv run pytest -q` 必须全绿）
- `pyproject.toml` / `uv.lock`

## 7. 编码硬约束（复述 CLAUDE.md）

- 源 ≤ 200 行，测试 ≤ 400 行
- 不写 docstring 解释 what，只写 why
- 文件名具体（不用 helpers/utils/common）
- 中文沟通

## 8. 简洁性

- 同等 sharpe + 简单代码 = keep
- 删代码达到同等结果 = 大胜
- 0.05 sharpe 改进 + 50 行丑代码 = discard

## 9. 实验循环

LOOP FOREVER:

1. 看 git 状态。
2. 在白名单文件里改一个有想法的实验。**先查 §11 lessons-learned，不要重复已知无效改动。** Wiki 因子方向优先遵循“公共因子 → 策略组合 → 回测”的顺序，而不是只改参数。
3. `uv run pytest -q` —— 必须全绿。
4. `git commit -am "<short description>"`。
5. 跑 Dev1 + Dev2（约 12-15 分钟）：
   ```bash
   uv run python -m mytrading backtest --strategy <NAME> --start 2024-01-01 --end 2024-08-31 --initial-capital 80000 --research-signal-mode > run_dev1.log 2>&1
   uv run python -m mytrading backtest --strategy <NAME> --start 2024-09-01 --end 2025-04-30 --initial-capital 80000 --research-signal-mode > run_dev2.log 2>&1
   ```
6. 读 dev 指标，按 §4 keep 候选 / discard 决策。
7. 如果 discard：`git reset --hard HEAD~1`，TSV 写一行（holdout_sharpe 留空）。
8. 如果 keep 候选：跑 holdout：
   ```bash
   uv run python -m mytrading backtest --strategy <NAME> --start 2025-05-01 --end 2025-12-31 --initial-capital 80000 --research-signal-mode > run_holdout.log 2>&1
   ```
9. 按 §4 keep 确认 / discard 决策。keep 则保留 commit，分支推进；discard 则 `git reset --hard HEAD~1`。
10. **每轮强制 push**（无论 keep / discard / crash）：
    ```bash
    git push -u origin autoresearch/<tag> --force-with-lease
    ```
    push 失败时启动后台 retry：`(for i in $(seq 1 30); do git push --force-with-lease 2>/dev/null && break || sleep 30; done) &`。
11. **失败保险**：检查 §10。

## 10. 失败保险（NEVER STOP, but with reflection）

- **3 次连续 discard**：暂停跑实验，在分支上加一个 `reflections/<n>.md` 写：
  - 这 3 次试了什么、为什么失败
  - 是否暴露了"已知无效杠杆"或"已知触发过拟合的方向"
  - 接下来要换什么方向
  - **把发现 append 到本文件 §11**
  - reflection commit 后再继续 LOOP
- **整轮 LOOP 完成时**（用户中断或自然达成 keep 数 ≥ 5）：把所有 reflections 汇总到主 doc 的 lessons-learned 节
- **永远不要主动停**，只在以上明确触发条件下才暂停反思

## 11. Lessons Learned（live, append 节）

> 每次 LOOP 完成或触发 §10 反思时更新此节。新 LOOP 启动前必读。

### ⚠️ 历史 results.tsv 数字全部失效（2026-05-09 engine 大修）

此前所有 v1 LOOP 的 results.tsv 行（含 baseline）都基于**有 bug 的回测引擎**，不可信：
- `total_return` 是单笔 trade 累乘 → 等价"每笔都用 100% 资金"虚假复利（baseline 1712% 实际仅 ~6%）
- 同日 close 价成交 → lookahead bias（信号基于当日 close 算出但同日 close 价就成交）
- 没有涨停板拦截 → 高估"放量长阳"信号可执行性
- 没有跌停板拦截 → 跌停日卖出按 close 价虚假成交
- 几何递减仓位 → 第 5 仓金额仅约第 1 仓的 41%
- score 函数 → 引擎根本不调用排序，picks 按 dict 遍历顺序硬选

修复后的真实 baseline（zhixing_b2, 2024 H1, 80k）：
- Sharpe `-1.68`（旧 `-0.82` 假数据）
- DD `45.49%`（旧 `27.74%` 假数据）
- Return `-25.62%`（旧 `+1712%` 假数据）

**所有未来 LOOP 必须用修复后的 engine 重跑 baseline，旧 results.tsv 行删除。**

### 修复后的 engine 行为（v3）

新规：
- buy/sell 用 **T+1 日开盘价**成交（T 日决策晚上推 pending，T+1 早盘 open 执行）
- 涨停板（pct ≥ 9.5% / 19.5% / 29.5%）当日不允许新买入
- 跌停板（pct ≤ -9.5% / -19.5% / -29.5%）当日不允许卖出
- 仓位 = `initial_capital × position_size`（固定金额，不再几何递减）
- picks 按 `strategy.get_signal_score` 降序排序后取 top `max_positions`
- 持仓票连续 30 天无 K 线数据 → 视为长期停牌强平
- `total_return` 基于真实账户净值曲线端点（`equity_curve[-1] / equity_curve[0] - 1`）
- JSON 报告输出完整 equity_curve（可独立验证）
- `--research-signal-mode` 用于自动优化初筛：买入所有未持仓且可成交信号，忽略持仓上限和现金不足，但仍保留 T+1、滑点、费用、涨跌停与退出规则

### 已知无效杠杆（不要再试）

- `_score_snapshot` / `get_signal_score` 函数：在 `--research-signal-mode` 初筛中所有信号都会买入，score 不参与容量排序；score 只能放到正式组合约束复测阶段验证
- `s1_drop_pct`：S1 离场信号在 zhixing_b2 + 全市场 IS 期间从未触发，调它无影响（v1 EXP13）
- `fly_trim_ratio`（部分减仓比例）：变化 0.5 → 0.3 对 sharpe 影响 < 0.01（v1 EXP12）
- `patience_days` 单独调（2 → 4）：对 sharpe 影响 < 0.05（v1 EXP9）

### 已知有效杠杆

- `fly_activate_profit` × `fly_pullback_pct`：放飞激活点 + trailing 回撤是真实有效的退出杠杆
  - 5%/3% (default) 对短线噪声敏感
  - 8%/5% 是 v1 EXP10 找到的甜蜜点（IS sharpe -0.82 → -0.52, OOS 0.94 → 0.85）
  - 10%/6% 太宽（return -40%）
- `big_bullish` 候选排序是真实有效杠杆：保留原长阳放量入口，但 `get_signal_score` 复用公共暴力 K 因子，加入当日暴力 K 强度 + “底部暴力 K 后缩量回调、不破低点、无放量长阴”的二次确认加分后，Dev1/Dev2/Holdout sharpe `-0.45/0.35/0.54`，相对 baseline `-2.53/1.28/-1.37`，Dev 中位数 `-0.62 → -0.05` 且 Holdout 转正。
- `zhixing_b2_eager_move`（横盘平台 + 红肥绿瘦 + B2确认）是当前 wiki 因子挖掘里最稳定的 B2 子图形：Dev1 `-0.01`、Dev2 `1.09`、Holdout `1.11`，回撤分别约 `10.93%/10.61%/5.38%`，交易数 `105/115/155`，优先继续围绕该子图形做择时/仓位优化。
- `zhixing_b2_eager_double30`（B2 预动 + 双 30 建仓波质量）是当前数据 ready 的 wiki 公共因子组合里最值得 keep 的变体：Dev1/Dev2/Holdout Sharpe `0.42/1.10/1.70`，收益 `4.69%/11.59%/15.44%`，回撤 `4.76%/7.40%/6.02%`，交易数 `67/52/96`。相比 `zhixing_b2_eager_move`，三段回撤都更低，Holdout Sharpe 提升明显；后续优先围绕它做红色层择时和仓位组合。
- `zhixing_b2_eager_double30` 的关键标的覆盖偏窄：按 wiki B2/双30/B1B2B3 案例表核对，当前只命中海天瑞声 `2025-07-08` 和无日期双30反面案例风华高科，未覆盖百普赛斯、南亚新材、中富电路、美迪西、新瀚新材等教学 B2 案例。它更像“跃跃欲试 + 建仓波质量”子策略，不应替代平行重炮、灾后重建、反向重炮等图形；后续每新增组合必须带关键标的命中检查。
- `zhixing_b2_quality_suite`（B2确认后接受“跃跃欲试+双30”或“灾后重建”）在 34 只 wiki 关键标的小池 `2025-04-01~2025-12-31` 上显著改善覆盖，命中南亚新材 `2025-08-13`、财富趋势 `2025-08-11`、四会富仕 `2025-08-28`、英飞特 `2025-09-05` 等案例，小池 Sharpe `0.67`、收益 `6.54%`、回撤 `5.42%`。但这是关键标的小池，不是全市场 walk-forward；正式判定前必须恢复全市场带换手率数据后重跑 Dev1/Dev2/Holdout。

### 已知"看似改进实则过拟合"模式

- 任何"加严入场过滤"（min_volume_ratio↑、max_j_value↓、close>white_line 等）在 zhixing_b2 上都是 IS 改善 + OOS collapse。原因：2024 震荡市 vs 2025 单边牛市，被砍掉的"弱信号"在 OOS 是赚钱的。**触发即视为高概率过拟合，跑 holdout 验证前先怀疑。**
- `zhixing_b2_parallel` 纯平行重炮形态在全市场多窗口不稳：`max_positions=5` 时 2024 Dev1 sharpe -4.93、Dev2 -0.66；按 B2 精选原则改 `max_positions=1` 后 Dev2/Holdout 转正（0.63/0.76），但 Dev1 仍 -2.77，2022/2023/2026 也为负。**没有红色层市场择时前，不要把平行重炮作为可用策略 keep。**
- B2"灾后重建"原型（放量 B2 前 5 日缩量回踩黄线）在 `max_positions=1` 下 Dev2 有效（sharpe 0.93），但 Dev1 -1.92、Holdout -2.67。**黄线回踩过滤单独不足以解决市场环境错配，继续做前必须先补红色层择时。**
- B2"灾后重建"OHLCV 结构版（首波放量 + 缩量回踩黄线 + B2再确认，`max_positions=5`）：Dev1 `-4.32`、Dev2 `0.61`、Holdout `-0.18`；相对普通 B2 有改善但跨窗口不稳。**不要单独 keep，可作为子因子继续叠加市场择时或更严格平台质量。**
- B2 上影线实验（`max_positions=1`，Dev1/Dev2/Holdout，全市场）：全局放宽到 4% 让 holdout 变好（-0.06→0.22）但 Dev 更差（sharpe_med -2.03→-2.28）；仅特殊形态放宽到 4% 同样不改善；特殊形态放宽到 5% 改善 Dev（sharpe_med -1.06）但 holdout collapse（-1.22）。**不要直接放宽 B2 上影线；若要覆盖教学案例，应拆成更精确的子形态并单独过 walk-forward。**
- `big_bullish` 把“底部暴力 K 后缩量回调/不破位”做成硬过滤会显著降低交易数或损害 Holdout：loose/strict/no-bottom 过滤变体 Dev 交易数 45/15/49，低于 50；key-low-only Dev 中位 sharpe `-0.24` 但 Holdout `-2.06`。**该实践更适合作为拥挤候选排序加分，不适合直接砍信号。**
- 2020-2024 的 audit 事件级复核显示，单日暴力K直接入场的无涨幅 case 偏多；`hold_low_2d`（信号后 2 个交易日不破信号低点 98% 再入场）可把 120D `<=0%` 从 `7.1%` 降到 `0.9%`，且 120D `50%+` 从 `32.3%` 升到 `34.2%`。但这是事件级最大涨幅结论，不等于策略默认入场。
- 组合回测验证后需要修正上条的解释：`hold_low_2d` 适合配长持有捕捉右尾，不适合直接套当前默认退出（平均年收益仅 `0.55%`）。当前默认止损/黄色层退出下，`signal_close + all_default + cap5_size20` 更稳健：2020-2024 五个年度全为正，平均年收益 `4.23%`，最大回撤 `7.14%`。
- 把 `big_bullish` 作为当前 CLI 风格的 past-lookback overlay 叠到主策略上效果很差：`bbi_kdj_line_lifecycle` 与 `bbi_short_long` 在 `signal_close/hold_low_2d/hold_low_3d_reclaim`、0/3 日 lookback 下全为 0 笔交易；`zhixing_b2_key_k + signal_close` 只剩 3 笔且平均年收益 `-0.28%`。后续应验证“主策略先入观察池，未来 N 日等待暴力K确认后入场”的 watchlist-confirmation，而不是要求暴力K已在主策略信号日前出现。
- watchlist-confirmation 已验证，仍不适合当前三类主策略：`bbi_kdj_line_lifecycle -> signal_close_next20d` 只产生 3 笔交易，`zhixing_b2_key_k -> hold_low_2d_next*` 只产生 1 笔，`bbi_short_long` 即使等待 20 日也没有成交。结论是 `big_bullish` 更像独立 B2/暴力K入口，应继续优化其自身的退出、仓位和市场状态过滤，而不是叠到这些主策略上。
- `big_bullish` 自身叠指数 MA regime 过滤的结果：`signal_all_default` 无过滤最好保持稳健（5/5 年正收益，平均 `4.23%`，最大回撤 `7.14%`），简单 MA 过滤会降低正收益年份；`hold2_time60` 的右尾不能用 MA 过滤，会把平均收益从 `10.11%` 打到负值；唯一值得继续研究的是 `hold2_no_strategy_stop + hs300_ma60`，平均收益 `5.11%`、最大回撤 `8.91%`、交易数 `66`，比无过滤少一半交易并压回撤。
- `big_bullish` 的右尾方案更适合用“拥挤候选排序 + 仓位容量 + 个股流动性”控制随机性，而不是指数 MA：`hold_low_2d + time_60d + cap3_size20 + amount50m_turnover1pct` 在 2020-2024 五个年度全正，平均年收益 `11.98%`，最差年度 `4.69%`，最大回撤 `23.81%`，交易数 `43`。同样的成交额/换手过滤会把稳健口径 `signal_close + all_default` 打坏（仅 `1/5` 年正收益），所以不要把流动性过滤全局化。
- `big_bullish` 右尾退出敏感性矩阵显示，纯 `time_60d` 是目前右尾收益来源；45/75/90 天窗口、简单信号低点止损和 trailing 都会不同程度牺牲收益或放大尾部回撤。唯一清晰防守折中是 `hold_low_2d + lifecycle_60d + cap3_size20 + avg_amount_50m`：五年全正，平均年收益 `5.35%`，最大回撤 `7.59%`，但收益/回撤比暂未明显超过默认稳健口径。
- `big_bullish` recipe 资金配比矩阵显示，组合层可以把右尾收益转成更平滑的账户曲线：`stable50_right50` 五年全正，平均年收益 `8.11%`，最差年度 `4.31%`，最大回撤 `13.94%`；`stable50_right30_def20` 五年全正，平均 `6.78%`，最大回撤 `8.79%`，更接近稳健默认的回撤区间。该结果来自袖珍组合净值叠加，不等于多策略同账户撮合。
- `big_bullish` 的多矩阵结果已收束到 `artifacts/backtest/big_bullish_combined_summary/README.md`，可复跑配方在同目录 `recipes.json`。后续继续调 `big_bullish` 前先更新配方，而不是只新增零散矩阵。
- `zhixing_b2_eager_active_market`（B2 预动 + 全市场成交额活跃）跨窗口不稳：Dev1/Dev2/Holdout Sharpe `-0.39/1.23/0.89`，Dev1 与 Holdout 都弱于双 30。全市场成交额状态可以保留为红色层候选，但不要单独替代双 30。
- `zhixing_b2_eager_double30_active` 回撤最低但过滤过重：Dev1/Dev2/Holdout Sharpe `-0.11/0.85/1.66`，回撤 `4.90%/2.61%/3.79%`，交易数 `43/23/62`。它适合做防守型候选，不作为当前主 keep；继续优化时不要只追求低交易数，先保证 Dev1 不塌。
- `zhixing_first_yellow_pullback` 只靠个股黄白线无法形成稳健主策略：无 gate 的 8 组止损/放飞/白线退出 Dev Sharpe 中位均为负，最佳约 `-0.67`。快速收回、浅回踩、黄线斜率和 40 日成熟期硬过滤都只是在窗口间搬运损益，40 日组合甚至 Dev 双负；不要继续叠个股硬过滤。
- 黄线首回踩最有效的杠杆是 0AMV 红层和白线持仓管理。研究候选 `bull_start=5.5% / bear_start=-1.5% + 买入K低点-0.05收盘止损 + 不放飞 + 盈利3%后白线止盈` 的 Dev Sharpe 为 `0.62/2.18`，但 2025H2 已在探索期被提前查看且为 0 笔；固定参数后一次性运行的未使用 2019 窗口 Sharpe `-0.03`、收益 `2.26%`、回撤 `11.45%`。它不满足“整体效果好、Sharpe 高”，保持默认关闭，不再按 2019 结果调参。

### 已知关键基础设施（不要随便关）

- `use_zhixing_lifecycle = True`：关闭后 zhixing_b2 在 2024 IS 直接亏穿 -95%（v1 EXP8）。lifecycle 退出框架是 baseline 的核心保护。
- `max_upper_wick_pct = 0.02`：B2 因子的 2% 上影过滤是真实有效的（v1 EXP15 放宽到 4% 让 DD 越过 1.5× baseline）。

### 历史最佳

- `zhixing_b2` baseline IS sharpe **-0.82**，OOS sharpe **0.94**
- `zhixing_b2` 当前最佳改进：fly 8%/5% (v1 EXP10, commit `ce12c1c` on `autoresearch/may7-zhixingb2`)，IS sharpe **-0.52**, OOS sharpe **0.85**

### LOOP 协议踩过的坑

- v1 IS+OOS 切分让 99% 实验自动 discard，因为两段市场结构差异太大 → v2 改 walk-forward
- v1 单点回测决策噪声大 → v2 跨窗口中位数 + min/max
- v1 `git push` 在 Windows schannel 下偶尔失败 → 用后台 retry loop（`scripts/ops/bg_push.sh` 模式）
- v1 `subagent` 没 Bash 权限，无法替主进程 push → 用 `Bash run_in_background=true` + 内嵌 retry 循环

## 12. 诊断工具与命名约定

- 临时诊断脚本统一放 `scripts/research/`，用 `diagnose_<topic>.py` 命名
- 诊断脚本只读，不入主线 commit；用完即删（git clean）
- 复用模板：参考 v1 中的 `diagnose_b1_filters.py`（已删）—— 加载 kline_data + 用因子直接调 + 输出统计

## 13. mytrading 特定坑（不踩）

- **配置 vs 代码默认参数不一致**：诊断 0 命中策略时优先核对 `configs/strategies.json`。
- **kline 日期类型**：可能是 `datetime64` 也可能是 string。新代码用 `pd.to_datetime(df["date"])` 防御。
- **ZX 黄线需要 ≥ 114 期数据**才有非 NaN 值。
- **红/蓝/黄三层因子**：因子可独立选股，**策略层负责组合**。新加因子不要内嵌跨层逻辑。
- **预计算路径**：`super_b1` 和 `bbi_kdj` 都有 `*_precompute.py`。改本体后必须保证等价（已有测试覆盖）。
- **Windows + Git LF/CRLF 警告**：可以忽略。

## 示例 results.tsv (v2 格式)

```
commit	sharpe_med	sharpe_min	return_med	dd_max	pf_med	win_rate_med	trades_total	holdout_sharpe	status	description
a1b2c3d	-0.40	-0.55	8.5	0.28	1.42	0.42	750	0.85	keep	baseline zhixing_b2
b2c3d4e	-0.35	-0.50	9.2	0.27	1.45	0.43	720	0.82	keep	fly 8%/5%
c3d4e5f	-0.20	0.05	22	0.42	1.55	0.45	680	-	discard	tighten max_j 55->45 — DD blew over 1.5x
d4e5f6g	-0.42	-0.60	7.8	0.29	1.40	0.41	710	-	discard	patience 2->4 only — no signal (delta < 0.03)
e5f6g7h	0.0	0.0	0.0	0.0	0.0	0.0	0	-	crash	import error in factor module
```

## 永不停止（with limits）

人可能在睡觉、出门，期待你**自主**地一直跑。不要问 "要不要继续"。

但务必尊重：
- §10 失败保险（3 次连续 discard 触发反思）
- §11 lessons-learned（不重复已知无效尝试）
- §6 黑名单边界

只有人手动中断或所有可探索维度均已穷尽时（极少见）才真正停。
