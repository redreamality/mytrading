# autoresearch — 自主迭代量化策略

LLM 自驱动的策略研究循环。改编自 [karpathy/autoresearch](https://github.com/karpathy/autoresearch)，把 "5 分钟训练 LLM 刷 val_bpb" 换成 "几分钟回测刷 sharpe_ratio"。

## 核心目标

**最大化 sharpe_ratio**，副指标 **total_return**，约束 **max_drawdown 不得显著恶化**（不超过 baseline 的 1.5×）。

## 启动设置

由 LLM 与人类合作完成：

1. **选目标策略**：从 `bbi_kdj`/`peak_kdj`/`bbi_short_long`/`breakout_volume`/`big_bullish`/`super_b1`/`inst_accumulation`/`zhixing_b2`/`zhixing_b3_basic`/`zhixing_pull_ticket`/`zhixing_brick_turn` 任选一个作为本轮迭代对象。
2. **约定 run tag**：基于日期（如 `apr30-bbikdj`）。分支 `autoresearch/<tag>` 必须不存在。
3. **建分支**：`git checkout -b autoresearch/<tag>` 自当前 main。
4. **读必读文件**：
   - `README.md` / `CLAUDE.md` — 仓库约束与编码原则。
   - `docs/strategies.md` — 策略说明。
   - `docs/domain/战法笔记/` — 对应战法的领域知识（迭代灵感来源）。
   - 目标策略源码 + 它依赖的因子源码（白名单见下文）。
5. **数据就绪**：`uv run python -m mytrading data sync --daily` 至少完成过一次，`data/kline/cn-equity/day/qfq/` 有 ≥ 3000 只股票数据。
6. **初始化 results.tsv**：在 root 创建带 header 的空 `results.tsv`（**不要 commit，加到 .gitignore**）。
7. **跑 baseline**：用当前未改动的策略跑一次完整 in-sample 回测，作为表头记录。

## 评估协议（固定，不可改）

每次实验跑两段回测，命令固定：

```bash
# In-sample（开发集）— 每次实验都跑，用于 keep/discard 决策
uv run python -m mytrading backtest \
  --strategy <NAME> --start 2024-01-01 --end 2024-12-31 \
  --initial-capital 80000 \
  > run.log 2>&1

# Out-of-sample（保留集）— 仅在 in-sample 改进、决定 keep 时跑一次
uv run python -m mytrading backtest \
  --strategy <NAME> --start 2025-01-01 --end 2025-12-31 \
  --initial-capital 80000 \
  > run_oos.log 2>&1
```

回测固定参数（除资本外用默认，不要再覆盖其它项）：
- `initial_capital=80000` / `max_positions=5` / `position_size=0.2` / `holding_days=5`
- `adjust=qfq` / 全市场 universe（不加 `--limit`）

读出关键指标：

```bash
grep -E "Sharpe Ratio|Total Return|Max Drawdown|Total Trades" run.log
```

## 可改 / 不可改边界

### 可以改（白名单）

针对 `bbi_kdj` 为例，可改：

- `src/mytrading/strategies/bbi_kdj.py` — 策略本体（过滤逻辑、卖出信号、entry context）。
- `src/mytrading/strategies/bbi_kdj_precompute.py` — 预计算实现（须与本体保持等价）。
- `src/mytrading/factors/b1_setup.py` — 该策略依赖的因子。
- `configs/strategies.json` 中 `bbi_kdj` 的 `params` 块。

其它策略类比。**只能改本轮选定策略涉及的文件**，不要顺手改别的策略。

### 不能改（黑名单）

回测引擎与评估底座：
- `src/mytrading/backtest/**` — 收益/夏普/回撤计算的 ground truth。
- `src/mytrading/cli/backtest.py` / `cli/select.py` — 评估命令的入口。
- `src/mytrading/portfolio/**` / `stoploss/**` — 组合与止损的统一框架。

数据与底层：
- `data/**` — 原始市场数据。
- `src/mytrading/market_data/**` — 数据加载与同步。
- `src/mytrading/indicators/**` — BBI/KDJ/MACD 等底层指标，必须与教科书定义一致。

测试硬约束：
- `tests/**` — 测试是策略与因子的契约定义。如果你的改动让测试挂掉，说明改动违背了已有契约，必须先修复测试或放弃改动。**每次 commit 前必须 `uv run pytest -q` 全绿**。

依赖：
- `pyproject.toml` / `uv.lock` — 不引新包。

## 项目编码硬约束

CLAUDE.md 已规定且必须遵守：

- **源文件 ≤ 200 行硬上限**，测试文件 ≤ 400 行。接近上限时按 SRP 拆分。
- **不写 docstring/注释解释 what**；只解释 why（业务约束、跨模块契约、 workaround）。
- **文件名要具体**，不用 `helpers/utils/common`。
- **中文沟通**。

## 简洁性

- 同等 sharpe，**简单为先**。
- 删代码达到等同或更好结果是大胜，必须保留。
- 0.05 sharpe 改进却引入 50 行丑代码？不值得。
- 0.05 sharpe 改进来自删代码？必保留。

## 实验循环

LOOP FOREVER:

1. 看 git 状态（当前分支/commit）。
2. 在白名单文件里改一个**有想法**的实验（参数调整、因子重组、过滤条件加减、止损规则…）。
3. `uv run pytest -q` —— 必须全绿。如果失败，先修测试或放弃改动。
4. `git commit -am "<short description>"`（commit 信息说清楚改了什么、为什么）。
5. 跑 in-sample：`uv run python -m mytrading backtest --strategy <NAME> --start 2024-01-01 --end 2024-12-31 --initial-capital 80000 > run.log 2>&1`
6. 读结果：`grep -E "Sharpe Ratio|Total Return|Max Drawdown|Total Trades" run.log`
7. 如果 grep 输出为空，回测崩了。`tail -n 80 run.log` 看 stack trace 修复，或放弃。
8. 决策：
   - **keep 候选**：sharpe 改进 ≥ 0.05 且 max_drawdown ≤ baseline 的 1.5×
   - **discard**：sharpe 没改进或回撤恶化超阈值 → `git reset --hard HEAD~1`
   - **crash**：跑挂了 → `git reset --hard HEAD~1`
9. 如果是 keep 候选，跑 out-of-sample：`uv run python -m mytrading backtest ... --start 2025-01-01 --end 2025-12-31 --initial-capital 80000 > run_oos.log 2>&1`
10. 把 in-sample + out-of-sample 指标都填入 `results.tsv`：
    ```
    commit  sharpe_is  return_is  drawdown_is  trades_is  sharpe_oos  return_oos  drawdown_oos  trades_oos  status  description
    ```
    - 如果 OOS sharpe 也 ≥ baseline OOS sharpe（不要求改进，但不能恶化），状态 = `keep`，分支推进。
    - 如果 OOS 比 baseline 差很多（明显过拟合），状态 = `discard`，`git reset --hard HEAD~1`。
11. **每轮实验结束后必须 `git push`**（无论 keep 还是 discard）：
    - keep：commit 已推进，`git push` 即可。
    - discard / crash：reset 之后 `git push --force-with-lease` 把 reset 后的状态推上去（保证远端 = 本地）。
    这样人随时打开 GitHub 都能看到最新状态。

## 终止条件

**永不主动停止**。一旦循环开始，**不要**问"要不要继续"。人可能在睡觉、在出门，期待你**自主**地一直跑。

如果灵感枯竭：
- 重读 `docs/domain/战法笔记/` 找新角度；
- 看 git log 中"近似改进但未通过"的 commit，尝试组合；
- 试更激进的结构变动（换因子组合、加红层 gate、调动作类型）；
- 借鉴其它已有策略的过滤条件交叉移植。

只有人手动中断才停。

## 常见坑（mytrading 特定）

- **配置 vs 代码默认参数不一致**：诊断 0 命中策略时优先核对 `configs/strategies.json`。CLI 用配置参数，测试用代码默认。
- **kline 数据日期类型**：可能是 `datetime64` 也可能是 string。`base_select` 已做兼容，但你写新代码时记得 `pd.to_datetime(df["date"])` 防御。
- **ZX 黄线需要 ≥ 114 期数据**才有非 NaN 值。短窗回测/单测 fixture 长度要够。
- **红/蓝/黄三层因子**：因子可独立选股，**策略层负责组合**。新加因子不要内嵌跨层逻辑。
- **预计算路径**：`super_b1` 和 `bbi_kdj` 都有 `*_precompute.py` 提供回测时的 `signal_cache`。改本体后必须保证等价（已有测试覆盖）。
- **windows + Git LF/CRLF 警告**：可以忽略，不影响功能。

## 示例 results.tsv

```
commit	sharpe_is	return_is	drawdown_is	trades_is	sharpe_oos	return_oos	drawdown_oos	trades_oos	status	description
a1b2c3d	0.74	2.21	0.088	214	0.62	1.55	0.092	189	keep	baseline zhixing_b2
b2c3d4e	0.81	1.89	0.071	178	0.69	1.42	0.078	165	keep	tighten min_volume_ratio 1.0->1.2
c3d4e5f	0.78	2.05	0.135	221	0.55	1.21	0.181	202	discard	loosen J<55 to J<65, drawdown blew up
d4e5f6g	0.0	0.0	0.0	0	0.0	0.0	0.0	0	crash	add new factor with circular import
```
