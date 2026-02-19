# 实施计划：Iteration 23 — 最终 10 个功能 (#87-92, #100-103)

## 概述

本轮是项目的最终冲刺，目标是让 97/107 → 107/107 功能全部通过（100%）。
剩余 10 个功能分为两组：
- **数据同步交互组** (#87-92)：前端数据管理页面的同步进度、自动刷新、跨页面禁用、非阻塞 UI、错误显示、状态恢复
- **E2E 集成测试组** (#100-103)：完整回测流程、策略配置持久化、数据同步流程、回测对比

## 功能清单

| ID  | 模块 | 描述 | 依赖 | 状态 |
|-----|------|------|------|------|
| #87 | data-management | 同步进度显示（阶段+耗时+按钮禁用） | #86✓ | 未通过 |
| #88 | data-management | 同步完成后自动刷新数据卡片 | #86✓ | 未通过 |
| #89 | data-management | 同步期间选股/回测按钮禁用 | #86✓,#24✓,#49✓ | 未通过 |
| #90 | data-management | 同步期间不阻塞 UI | #86✓ | 未通过 |
| #91 | data-management | 同步失败显示错误信息 | #86✓ | 未通过 |
| #92 | data-management | 关闭重开后恢复同步状态 | #86✓ | 未通过 |
| #100 | frontend-e2e | 完整回测流程 E2E | #62✓ | 未通过 |
| #101 | frontend-e2e | 策略配置持久化 E2E | #78✓ | 未通过 |
| #102 | frontend-e2e | 数据同步流程 E2E | #86✓ | 未通过 |
| #103 | frontend-e2e | 回测对比 E2E | #69✓ | 未通过 |

## 当前代码分析

### 已有实现

1. **DataManagementPage.tsx** — 已包含所有 #87-92 相关的 UI 元素：
   - `data-testid="sync-progress"` — 同步进度容器 ✓
   - `data-testid="sync-stage"` — 阶段显示 ✓
   - `data-testid="sync-elapsed"` — 耗时显示 ✓
   - `data-testid="start-sync-btn"` — 同步按钮（disabled={syncing}） ✓
   - `data-testid="sync-error-alert"` — 错误提示 ✓
   - 轮询机制（2s 间隔 fetchSyncStatus） ✓
   - 同步完成后自动刷新（loadDataOnly） ✓
   - 初始化时检测同步状态恢复轮询 ✓

2. **SelectionPage.tsx** — 已包含 `data-testid="sync-in-progress-alert"` (line 175) 和 `data-testid="run-selection-button"` (line 249) ✓
3. **BacktestPage.tsx** — 已包含 `data-testid="sync-disabled-tip"` (line 208) 和 `data-testid="run-backtest-btn"` (line 377) ✓

4. **后端 data_service.py** — 已实现：
   - `get_sync_status_detail()` 返回 stage、elapsed_seconds、error、failed_reason ✓
   - `_classify_error()` 网络错误分类 ✓
   - 文件锁状态恢复 ✓
   - `_background_sync()` 后台执行 ✓

5. **E2E 测试文件** — 全部已编写：
   - `data-sync-progress.spec.ts` (6 tests) — #87, #88, #90, #91, #92
   - `data-sync-cross-page.spec.ts` (2 tests) — #89
   - `data-sync-flow.spec.ts` (2 tests) — #102
   - `backtest-full-flow.spec.ts` (3 tests) — #100
   - `strategy-persist.spec.ts` (3 tests) — #101
   - `backtest-compare.spec.ts` (8 tests) — #103 (含 #69-73 已通过的测试)

### 分析：为什么还没通过？

根据 Iteration 17 的进度日志（97/107 已通过），这 10 个功能被标记为 `passes: false` 的原因：
- **#87-92**：虽然代码基本就绪，但 Verifier 之前的运行中可能因 E2E 测试未覆盖到这些功能点，或 E2E 测试文件在后续迭代中才添加
- **#100-103**：E2E 集成测试在 Iteration 22 Scout 才定义了 test_spec，之前没有被 Verifier 验证过

**核心判断：代码实现已基本就绪，Implementer 的主要工作是运行 E2E 测试、找到并修复任何失败项、确保所有测试通过。**

## 实施步骤

### Step 1: 验证现有 E2E 测试可运行性（诊断阶段）

**目标**：先运行所有 6 个目标 E2E 测试文件，记录哪些通过、哪些失败。

**操作**：
```bash
cd web/frontend && pnpm exec playwright test \
  e2e/data-sync-progress.spec.ts \
  e2e/data-sync-cross-page.spec.ts \
  e2e/data-sync-flow.spec.ts \
  e2e/backtest-full-flow.spec.ts \
  e2e/strategy-persist.spec.ts \
  e2e/backtest-compare.spec.ts
```

**文件**：无需修改，仅运行验证

### Step 2: 修复 #87-92 数据同步组（如有失败）

**E2E 测试文件与验证点对照**：

#### #87 同步进度显示 — `data-sync-progress.spec.ts`
- `[data-testid="sync-progress"]` 可见（当 sync-status 返回 is_syncing: true）
- `[data-testid="sync-stage"]` 含 `"正在同步数据"` 文本
- `[data-testid="sync-elapsed"]` 可见
- `[data-testid="start-sync-btn"]` 禁用

#### #88 同步完成自动刷新 — `data-sync-progress.spec.ts`
- 点击同步 → 轮询 sync-status → 检测到 is_syncing: false → 显示 `"数据同步完成"` 文本

#### #89 跨页面禁用 — `data-sync-cross-page.spec.ts`
- `/selection`: `[data-testid="sync-in-progress-alert"]` 可见 + `[data-testid="run-selection-button"]` 禁用
- `/backtest`: `[data-testid="sync-disabled-tip"]` 可见 + `[data-testid="run-backtest-btn"]` 禁用

#### #90 非阻塞 UI — `data-sync-progress.spec.ts`
- 同步中导航到 `/dashboard` → URL 匹配 `/dashboard/`

#### #91 错误显示 — `data-sync-progress.spec.ts`
- `[data-testid="sync-error-alert"]` 可见且含 `"网络连接失败"` 文本

#### #92 状态恢复 — `data-sync-progress.spec.ts`
- 页面加载时 sync-status 返回 is_syncing: true → `start-sync-btn` 禁用 + `sync-progress` 可见

**可能需要修改的文件**：

| 文件 | 修改原因 |
|------|---------|
| `web/frontend/src/pages/DataManagementPage.tsx` | 确保 data-testid 完全匹配、条件渲染正确 |
| `web/frontend/src/pages/SelectionPage.tsx` | 确保同步中时 sync-in-progress-alert 可见、run-selection-button 禁用 |
| `web/frontend/src/pages/BacktestPage.tsx` | 确保同步中时 sync-disabled-tip 可见、run-backtest-btn 禁用 |
| `web/frontend/src/api/data.ts` | 确保 SyncStatusResponse 类型完整 |
| `web/frontend/src/types/data.ts` | 确保类型定义匹配后端响应 |
| `web/backend/routers/data.py` | 确保 /api/data/sync-status 返回所有字段 |
| `web/backend/schemas/data.py` | 确保 SyncStatusResponse schema 完整 |
| `web/backend/services/data_service.py` | 确保状态跟踪逻辑正确 |

### Step 3: 修复 #100 完整回测流程 E2E

**文件**：`web/frontend/e2e/backtest-full-flow.spec.ts`

**验证点**：
- `[data-testid="backtest-page"]` 可见 — 确保 BacktestPage 有此 testid
- `[data-testid="strategy-select"]` 可见 — 确保策略选择器有此 testid
- 回测结果页面有 `[data-testid="backtest-result-page"]` 或 `"总收益率"` 文本
- 参数校验：初始资金=0 时 `[data-testid="run-backtest-btn"]` 禁用

**可能需要修改的文件**：
- `web/frontend/src/pages/BacktestPage.tsx` — 确保 `data-testid="backtest-page"` 在根元素
- `web/frontend/src/pages/BacktestResultPage.tsx` — 确保 `data-testid="backtest-result-page"` 存在

### Step 4: 修复 #101 策略配置持久化 E2E

**文件**：`web/frontend/e2e/strategy-persist.spec.ts`

**验证点**：
- `/strategy-config` 页面加载后显示 `"bbi_kdj"` 和 `"big_bullish"` 文本
- 刷新后数据仍然可见（Mock API 模拟）

**可能需要修改的文件**：
- `web/frontend/src/pages/StrategyConfigPage.tsx` — 确保正确加载和渲染策略名称
- `web/frontend/src/App.tsx` — 确保 `/strategy-config` 路由注册

### Step 5: 修复 #102 数据同步流程 E2E

**文件**：`web/frontend/e2e/data-sync-flow.spec.ts`

**验证点**：
- 点击同步后显示 `"数据同步已启动"` 提示（message.success 或 Toast）
- `[data-testid="sync-progress"]` 出现（轮询检测到同步中）
- 轮询完成后显示 `"数据同步完成"` 文本
- 失败场景：`[data-testid="sync-error-alert"]` 含 `"网络连接失败"`

### Step 6: 修复 #103 回测对比 E2E（已有大部分通过）

**文件**：`web/frontend/e2e/backtest-compare.spec.ts`

此文件在 Iteration 17 中 8/8 tests 全部通过（#69-73 已标记 PASS）。
#103 的额外测试可能已经覆盖在同一个 spec 文件中。
需要确认 Verifier 是否能正确关联 #103 到 backtest-compare.spec.ts。

**验证点**（与 #69-73 共用）：
- `[data-testid="comparison-page"]` 可见
- `[data-testid="comparison-equity-chart"]` 含 canvas
- `[data-testid="comparison-metrics-table"]` 含 11 行
- `[data-testid="comparison-best-total_return"]` 颜色为 `rgb(82, 196, 26)`
- 返回按钮导航到 `/backtest`

### Step 7: 全量回归验证

运行所有 E2E 测试确保无回归：
```bash
cd web/frontend && pnpm exec playwright test
```

运行所有单元测试确保无回归：
```bash
uv run pytest tests/ -v
uv run pytest web/backend/tests/ -v
```

确保构建通过：
```bash
cd web/frontend && pnpm install && pnpm build
```

## TDD 测试策略

由于所有 E2E 测试已预先编写好，本轮采用 **Test-First 验证** 策略：

1. **先运行测试**：执行 6 个 E2E spec 文件，记录失败项
2. **逐一修复**：根据失败信息修改前端/后端代码
3. **增量验证**：每修复一个功能后重新运行对应 spec 文件
4. **全量回归**：所有测试通过后运行完整 E2E 和单元测试套件

## 编码规范检查清单

- [ ] 修改交互细节后有对应 E2E 测试验证（E2E 已预写好）
- [ ] Python 文件使用 `from __future__ import annotations`
- [ ] TypeScript 组件使用 `data-testid` 属性便于 E2E 测试
- [ ] 函数签名有类型标注
- [ ] 中文注释和提示文本
- [ ] 文件行数合理（单文件不超过 300 行）
- [ ] snake_case (Python) / camelCase (TypeScript)
- [ ] 不引入新的 npm/pypi 依赖（使用现有包）

## i18n

本项目不使用 i18n 框架，中文文本硬编码在组件中。需确保以下中文文本与 E2E 测试预期一致：

| 文本 | 位置 | E2E 验证 |
|------|------|---------|
| `"数据同步完成"` | DataManagementPage → message.success | data-sync-progress.spec.ts, data-sync-flow.spec.ts |
| `"数据同步已启动"` | DataManagementPage → message.success | data-sync-flow.spec.ts |
| `"网络连接失败"` | sync-error-alert description | data-sync-progress.spec.ts, data-sync-flow.spec.ts |
| `"数据同步中，请等待同步完成后再执行选股"` | SelectionPage alert | data-sync-cross-page.spec.ts (隐式) |
| `"最多选择 4 个回测记录进行对比"` | BacktestPage Toast | backtest-compare.spec.ts |

## 回归风险评估

### 可能受影响的已有功能

| 功能组 | 风险原因 | 回归测试文件 |
|--------|---------|-------------|
| #86 同步触发 | 修改 DataManagementPage 可能影响按钮 | data-management.spec.ts |
| #83-85 数据展示 | 修改 DataManagementPage 可能影响卡片 | data-management.spec.ts |
| #44-55 回测功能 | 修改 BacktestPage 可能影响表单 | backtest.spec.ts, backtest-api.spec.ts |
| #20-29 选股功能 | 修改 SelectionPage 可能影响流程 | selection.spec.ts |
| #69-73 回测对比 | 修改 ComparisonPage 可能影响 | backtest-compare.spec.ts |
| #74-81 策略配置 | 修改 StrategyConfigPage 可能影响 | strategy-config.spec.ts |

### 需要回归验证的关键测试文件

- `data-management.spec.ts` — 数据管理基础功能
- `dashboard-api.spec.ts` — 仪表板 API
- `selection.spec.ts` — 选股核心功能
- `backtest.spec.ts` — 回测核心功能
- `backtest-compare.spec.ts` — 对比功能
- `strategy-config.spec.ts` — 策略配置
- `web-server.spec.ts` — Web 服务器基础
- 所有后端单元测试（`tests/` + `web/backend/tests/`）

## 技术决策

1. **不创建新文件**：所有代码和测试文件已存在，仅需确认和修复
2. **Mock API 策略**：E2E 测试使用 `page.route()` Mock 后端 API，不需要真实数据
3. **最小化修改原则**：只修改让 E2E 测试通过所需的最小代码改动
4. **保持轮询机制**：不改为 SSE/WebSocket（保持现有 2s 轮询方案）
5. **保持并发稳定性**：已知并发运行时 selection API 耗时 ~180s 可能导致超时，单独重跑可通过
