## 1. Canonical Layout Definition
- [x] 1.1 定义目标顶层结构：`src/`、`tests/`、`configs/`、`scripts/`、`docs/`、`research/`、`data/`、`artifacts/`
- [x] 1.2 明确哪些目录保持不动（`src/mytrading`、`src/rq1`、`third_party`、`data`）
- [x] 1.3 更新架构文档，说明各顶层目录职责与迁移后的默认位置

## 2. Domain Docs And Notes Migration
- [x] 2.1 将根目录的 `交易策略.md`、`交易系统规划.md`、`网页展示原则.md` 迁移到 `docs/domain/`
- [x] 2.2 将 `交易系统/` 下的战法与笔记归档到 `docs/domain/战法笔记/`
- [x] 2.3 更新所有文档中的交叉引用，确保迁移后路径可用

## 3. Script Entry Consolidation
- [x] 3.1 将根目录入口脚本迁移到 `scripts/ops/`、`scripts/backtest/`、`scripts/research/`
- [x] 3.2 更新 README 和命令示例，统一使用新脚本路径
- [x] 3.3 清理根目录中不再需要的运行入口文件

## 4. Research Workspace Unification
- [x] 4.1 将 `RQ/RQ1` 工作区迁移到 `research/rq1/`
- [x] 4.2 更新 `src/rq1/cli.py`、`scripts/research/run_rq1.ps1`、`scripts/research/smoke_rq1.ps1` 与相关文档默认路径
- [x] 4.3 确保 `src/rq1` 作为 Python 包保持不变，避免源码与工作区继续混名

## 5. Generated Artifact Consolidation
- [x] 5.1 将非市场数据类生成产物统一到 `artifacts/`
- [x] 5.2 更新 `src/mytrading/cli_main.py`、回测脚本和文档中的默认输出目录
- [x] 5.3 更新 `.gitignore`，统一忽略 `artifacts/` 和研究输出

## 6. Broken Reference Cleanup
- [x] 6.1 审计并清理所有指向不存在 `web/` 目录的 README、脚本、测试和打包引用
- [x] 6.2 处理 `mytrading web` 入口的仓库内一致性问题，使 CLI 行为与实际代码树一致
- [x] 6.3 修正 `pyproject.toml` 中与实际目录不符的测试路径和打包配置

## 7. Validation
- [x] 7.1 运行关键 CLI smoke test，确认数据同步、选股、回测、RQ1 入口在新路径下可用
- [x] 7.2 验证 README 与文档中的所有核心路径示例都指向真实目录
- [x] 7.3 验证生成产物和研究工作区默认不会进入 Git 跟踪
