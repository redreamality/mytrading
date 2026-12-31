# Engineering

默认首页由 `home.ts` 和已有 `/api/overview` 组装三块只读视图。`market-snapshot.ts` 从 `data/active_market_value/0amv_daily.csv` 取最近两个不同有效日期的收盘值，同日采用最后一条有效记录。行情根 `MYTRADING_DATA_ROOT` 可直接指向 `data/`，也兼容旧的仓库根。仅当日期和收盘值匹配时引用 `0amv_regime_state.json`，开仓结论仍来自选股记录，错日单独标注。持仓只使用 `scanAccounts` 返回的非验证默认账户 `settled`，没有授权实时行情时不复用计划动作。日终状态按 Asia/Shanghai 的时间边界计算。

`src/ui/Navigation.tsx` 在应用页内通过 URL 片段切换视图，保留浏览器历史。原标签 ID 支持 `#daily`、`#/daily`、`?tab=daily` 或 `?view=daily`，用 `replaceState` 规范化。以下片段针对应用地址；`pnpm dev` 的预览外壳另有独立地址。`App.tsx` 在同一会话中保留候选筛选、策略版本和账户来源。

| 原标签 | 应用页片段 | 位置 |
| --- | --- | --- |
| `overview` | `#home` | 首页展开收盘明细 |
| `workspace` | `#data/workspace` | 数据 → 工作区卫生 |
| `daily` | `#research/daily` | 研究 → 每日研究 |
| `backtests` | `#research/backtests` | 研究 → 回测实验室 |
| `holdings` | `#trading/holdings` | 交易 → 共享持仓；研究也可从 `#research/holdings` 进入同一组件 |

每日研究将 `artifacts/automation/daily/YYYYMMDD/state.json` 的实际阶段与 `automation/sync` 下同日的验收和报告分开读取。`automation.ts` 按选股批次校验 `signal_evidence.json` 文件和逐条日期，`research-documents.ts` 只读取已知目录下 Markdown 的前 2 KiB，文件名或日期目录提供事实日期。`paper-account.ts` 只读 `artifacts/portfolio/paper` 和独立的 `artifacts/paper-check-*/account/paper`；按日期核对账本 SHA-256、前序计划、账户参数、交易日历与实际成交；不执行结算。`settled` 为实际，`plan.resulting_state` 为目标。并发视图共享正在进行的扫描，刷新后重读。

工作台根目录是本目录；业务事实仍在上一级仓库。`src/server/repository.ts` 只读扫描文件和 Git 状态，`src/server/daily.ts` 按 `daily-run.yml` 的目标日读取选股与研究产物，包含策略 JSON/HTML 配对报告、实验矩阵 `summary.json`、统一窗口 CSV 和嵌套交易图集 HTML 元数据；`src/server/cockpit.ts` 与 `src/server/daily-cockpit.ts` 计算质量门、每日状态、回测指标、策略继续研究建议和过期状态并写入 SQLite 索引，`src/server/app-route.ts` 暴露稳定的 JSON 契约以及通过相对路径校验的 HTML 报告读取路由。React 通过 `page.fetch` 读取这些契约，绝不导入 Node、SQLite 或 Python 模块。

- `src/contracts/`：跨端类型和响应校验。
- `src/server/`：服务组装、参数化 SQL、扫描器适配和路由。
- `src/ui/`：导航、总览、每日研究、数据健康、回测实验室、研究与卫生视图。
- `migrations/`：追加式运行账本和产物索引表。
- `tests/`：纯契约与扫描规则测试，不使用正式预览数据库。

Phase 0 只读仓库，不启动 `uv` 命令，不写 `data/`、`artifacts/` 或 `research/`；SQLite 只保存扫描索引和时间戳。回测 HTML 路由只允许 `artifacts/backtest` 内的 `.html` 文件，并用规范化相对路径拒绝路径穿越和其他文件类型。验证命令为 `node 22.x tooling/cli.mjs check`、`node 22.x tooling/cli.mjs test`、`node 22.x tooling/cli.mjs preview --no-watch`。

## 策略晋级输入契约

`daily.ts` 将 `scanAccounts` 的同一次投影传给 `promotion-scan.ts`。两者均只读。只从仓库固定目录枚举普通文件；清单中的账户和报告名仅用于匹配，不能指定外部路径。工作台扫描 `strategies/__init__.py` 显式导入模块中的字面量 `@register` 声明，不执行 Python；动态注册无法确认时保持待核。所有日期使用 `YYYY-MM-DD`，JSON 采用 UTF-8 无 BOM。完整隔离样例见 [promotion.test.ts](tests/promotion.test.ts)。

1. 在独立版本评审流程准备 `configs/strategy-promotion.json`。`owners` 是审批人 ID 数组；`rules` 按规则版本索引，值包含 `version`、提前冻结日 `frozen`、各窗口最低交易数 `min_trades`、最低模拟日数 `paper_sessions`、最大回撤正比例 `max_drawdown` 和最低独立窗口数 `oos_windows`。`runs` 按运行 ID 索引，独立登记 `strategy`、`version`、`params`、`snapshot`、`report_sha256`、`mode`、`account` 和 `first_plan`。没有默认门槛或审批人。
2. 每个版本在 `artifacts/strategy-promotion/<id>.evidence.json` 提供上述运行字段，另含 `run`、`run_date`、`hypothesis`、原样 `rules`、`report`、`checks`、`windows` 和 `last_plan`。`version` 是注册模块源码统一 LF 后的 SHA-256；`params` 是当前配置 params 按原字段顺序 `JSON.stringify` 后的 SHA-256。两值可在工作台版本详情核对。`report` 为 `artifacts/backtest/` 根下有实际交易的 JSON 文件名，`report_sha256` 为原文摘要。模式必须是 `execution`。
3. `checks` 中 `disclosure`、`no_lookahead`、`first_tradable`、`coverage`、`no_signal_control`、`precompute_parity`、`next_open`、`fees`、`limits`、`suspension`、`capacity` 均需明确为 true。`windows` 每行含 `start/end/oos/trades/gain/drawdown`，收益和回撤是比例。工作台检查冻结规则、跨年和独立 OOS；研究方负责提供可复现的实验与核验事实，工作台不重跑实验。
4. `account` 指向观察截止日的 `artifacts/portfolio/paper/YYYY-MM-DD.json` 或 `artifacts/portfolio/accounts/<id>/paper/YYYY-MM-DD.json`。只接受单策略独立账户；首尾 `plan_id` 分别对应 `first_plan`、`last_plan`。按 `data/index/sh000001.csv` 检查交易日连续性，校验 Python 序列化摘要和前序计划。后续结算继续检查回撤。验证账户和历史无签名快照不授予晋级资格。
5. `artifacts/strategy-promotion/<id>.reviews.json` 的 `history` 按时间升序，每项含 `digest`（清单原文 SHA-256）、`owner`、`at`（ISO 时间）、`decision`（批准、驳回、暂停或回退）、`reason` 和 `previous`（回退必填）。文件由独立评审流程维护，身份信任来自该流程，不由本地页面认证。审批不改配置，回退需要独立评审变更。配置、清单或报告缺失、版本冲突时不能推断已通过。

回退工作台时恢复前一版本的应用代码即可；本次无 SQLite 迁移，不需要修改市场数据、研究产物或历史结算。在 `workbench/` 使用 Node 22 执行 `pnpm workbench:check`、`pnpm test` 和 `pnpm dev`，将打印地址放入 `MYTRADING_PREVIEW_URL` 后在仓库根运行 `uv run --group e2e pytest -q tests/test_workbench_default_home_e2e.py tests/test_research_desk_e2e.py tests/test_workbench_modules_e2e.py`。
