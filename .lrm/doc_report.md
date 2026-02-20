# Documentation Report — Iteration 21

## 变更范围
- 涉及文件（共 17 个，含 .lrm/implementation_plan.md）:
  - `scripts/migrate_backtest_results.py` — 新增，回测结果迁移脚本
  - `web/backend/tests/test_backtest_migration.py` — 新增，迁移脚本单元测试
  - `web/backend/tests/test_path_security.py` — 新增，路径安全单元测试
  - `web/backend/tests/test_data.py` — 修改，追加数据损坏容错测试
  - `.github/workflows/test.yml` — 新增，CI 工作流配置
  - `web/frontend/e2e/backtest-perf.spec.ts` — 新增，回测图表渲染性能 E2E
  - `web/frontend/e2e/backtest-persist.spec.ts` — 新增，localStorage 持久化 SSE 恢复 E2E (#130)
  - `web/frontend/e2e/backtest-result-robust.spec.ts` — 修改，扩展健壮性 E2E
  - `web/frontend/e2e/dashboard-perf.spec.ts` — 修改，追加无缓存加载测试
  - `web/frontend/e2e/data-corruption.spec.ts` — 新增，数据损坏容错 E2E
  - `web/frontend/e2e/i18n-chinese.spec.ts` — 新增，全中文界面验证 E2E
  - `web/frontend/e2e/kline-perf.spec.ts` — 新增，K 线交互性能 E2E
  - `web/frontend/e2e/offline-build.spec.ts` — 新增，离线可用验证 E2E
  - `web/frontend/e2e/selection-perf.spec.ts` — 新增，选股性能 E2E
  - `web/frontend/e2e/strategy-refresh.spec.ts` — 新增，策略刷新 E2E
  - `web/frontend/e2e/web-server.spec.ts` — 修改，追加自动打开浏览器和 127.0.0.1 测试

## 代码级文档

### Python 文件
- [x] `scripts/migrate_backtest_results.py`: ABOUTME ✓、模块 docstring ✓、`migrate_backtest_json()` Google style docstring ✓、`migrate_all()` docstring ✓、`main()` docstring ✓、类型注解 ✓ — **已完善，无需修改**
- [x] `web/backend/tests/test_backtest_migration.py`: ABOUTME ✓、模块 docstring ✓、类 docstring ✓、所有测试方法 docstring ✓ — **已完善，无需修改**
- [x] `web/backend/tests/test_path_security.py`: ABOUTME ✓、模块 docstring ✓、类 docstring ✓、所有测试方法 docstring ✓ — **已完善，无需修改**
- [x] `web/backend/tests/test_data.py`: ABOUTME ✓、新增 `TestDataCorruptionTolerance` 类 docstring ✓、测试方法 docstring ✓ — **已完善，无需修改**

### TypeScript E2E 文件
- [x] `backtest-perf.spec.ts`: ABOUTME ✓、`generateLargeResult()` JSDoc ✓ — **已完善，无需修改**
- [x] `backtest-result-robust.spec.ts`: ABOUTME ✓、`MOCK_FULL_RESULT` JSDoc ✓、`mockResultApi()` JSDoc ✓、`mockResultApi404()` JSDoc ✓ — **已完善，无需修改**
- [x] `dashboard-perf.spec.ts`: ABOUTME ✓、Feature 注释 ✓ — **已完善，无需修改**
- [x] `data-corruption.spec.ts`: ABOUTME ✓、`MOCK_DATA_STATUS_PARTIAL` JSDoc ✓ — **已完善，无需修改**
- [x] `i18n-chinese.spec.ts`: ABOUTME ✓ — **已完善，无需修改**
- [x] `kline-perf.spec.ts`: ABOUTME ✓、`generateMockKlineData()` JSDoc ✓ — **已完善，无需修改**
- [x] `offline-build.spec.ts`: ABOUTME ✓、`CDN_PATTERNS` JSDoc ✓ — **已完善，无需修改**
- [x] `selection-perf.spec.ts`: ABOUTME ✓、`generateMockSelectionResult()` JSDoc ✓ — **已完善，无需修改**
- [x] `strategy-refresh.spec.ts`: ABOUTME ✓、`MOCK_STRATEGIES_V1`/`V2` JSDoc ✓ — **已完善，无需修改**
- [x] `backtest-persist.spec.ts`: ABOUTME ✓、`MOCK_STRATEGIES` JSDoc ✓ — **已完善，无需修改**
- [x] `web-server.spec.ts`: ABOUTME ✓ — **已完善，无需修改**

### CI 配置文件
- [x] `.github/workflows/test.yml`: **添加了注释文档**
  - 顶部添加工作流概述注释（3 个 Job 的功能和依赖关系说明）
  - 每个 Job 添加分隔注释（Job 1/2/3 标题）
  - 关键步骤添加行内注释（核心库测试 vs Web 后端测试、Python/Node 环境用途、Playwright 安装说明）

## 项目级文档
- [x] `docs/backtest.md`: 新增「历史数据迁移」章节
  - 迁移脚本用法（默认目录和 `--dir` 参数）
  - 迁移逻辑说明（`result_id`、`start_date`/`end_date`、`equity_curve` 的补充规则）
  - 防御性兼容说明（即使不执行迁移，后端也能自动兼容旧格式）
- [x] `docs/index.md`: 在项目结构树中追加 `scripts/` 目录和 `.github/workflows/` 目录
- [ ] `README.md`: 项目根目录无此文件，跳过
- [ ] `CHANGELOG.md`: 项目无此文件，跳过

## 本轮文档变更摘要

本轮共涉及 17 个文件（Iteration 21 实现 + 补充提交），文档工作如下：

1. **代码级文档审查**：所有 4 个 Python 文件和 11 个 TypeScript E2E 文件在实现时已包含完善的 ABOUTME 注释、docstring/JSDoc、类型注解，无需额外补充
2. **CI 配置注释**：为 `.github/workflows/test.yml` 添加了工作流概述、Job 分隔标题和关键步骤注释，提升可读性
3. **项目文档更新**：
   - `docs/backtest.md` 新增「历史数据迁移」章节（#114 迁移脚本用法和规则）
   - `docs/index.md` 在项目结构树中补充 `scripts/` 和 `.github/workflows/` 目录

## 备注
- Iteration 21 的代码实现质量较高，所有新增文件在创建时已包含完整的文档注释
- NFR E2E 测试文件（#126-#142）属于验证性测试，不需要在用户文档中单独记录
- CI 工作流是本轮关键的基础设施变更，添加注释帮助后续维护者理解 Job 依赖关系
- `backtest-persist.spec.ts` (#130) 为补充提交，文档已完善（ABOUTME + JSDoc）
- `docs/backtest.md` 中 #130 localStorage 持久化的用户文档已在上一轮 docs 提交中覆盖
