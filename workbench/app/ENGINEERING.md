# Engineering

每日研究将 `artifacts/automation/daily/YYYYMMDD/state.json` 的实际阶段与 `automation/sync` 下同日的验收和报告分开读取。`automation.ts` 按选股批次校验 `signal_evidence.json` 文件和逐条日期，`research-documents.ts` 只读取已知目录下 Markdown 的前 2 KiB，文件名或日期目录提供事实日期。`paper-account.ts` 只读 `artifacts/portfolio/paper` 和独立的 `artifacts/paper-check-*/account/paper`；按文件名取最新，核对日期及结构，不执行 Python 账本签名与参数校验，不替代结算。`settled` 为实际，`plan.resulting_state` 为目标。并发视图共享正在进行的扫描，刷新后重读。

工作台根目录是本目录；业务事实仍在上一级仓库。`src/server/repository.ts` 只读扫描文件和 Git 状态，`src/server/daily.ts` 按 `daily-run.yml` 的目标日读取选股与研究产物，包含策略 JSON/HTML 配对报告、实验矩阵 `summary.json`、统一窗口 CSV 和嵌套交易图集 HTML 元数据；`src/server/cockpit.ts` 与 `src/server/daily-cockpit.ts` 计算质量门、每日状态、回测指标、策略继续研究建议和过期状态并写入 SQLite 索引，`src/server/app-route.ts` 暴露稳定的 JSON 契约以及通过相对路径校验的 HTML 报告读取路由。React 通过 `page.fetch` 读取这些契约，绝不导入 Node、SQLite 或 Python 模块。

- `src/contracts/`：跨端类型和响应校验。
- `src/server/`：服务组装、参数化 SQL、扫描器适配和路由。
- `src/ui/`：导航、总览、每日研究、数据健康、回测实验室、研究与卫生视图。
- `migrations/`：追加式运行账本和产物索引表。
- `tests/`：纯契约与扫描规则测试，不使用正式预览数据库。

Phase 0 只读仓库，不启动 `uv` 命令，不写 `data/`、`artifacts/` 或 `research/`；SQLite 只保存扫描索引和时间戳。回测 HTML 路由只允许 `artifacts/backtest` 内的 `.html` 文件，并用规范化相对路径拒绝路径穿越和其他文件类型。验证命令为 `node 22.x tooling/cli.mjs check`、`node 22.x tooling/cli.mjs test`、`node 22.x tooling/cli.mjs preview --no-watch`。
