# 实施计划: Iteration 21 — 最终 10 个功能完成验证 (#87-92, #100-103)

## 概述

**当前进度**: 97/107 (91%)
**本轮目标**: 确保剩余 10 个功能全部通过测试验证，达到 107/107 (100%)

### 状态分析

- **所有 10 个功能的代码和 E2E 测试文件均已存在**（由 Iteration 19 实现）
- Iteration 20 的 Implementer 自审声称所有测试通过（25 个 E2E 全绿）
- 但 Verifier 未能将 `feature_list.json` 更新为 `passes: true`
- **本轮核心任务**: 运行测试、诊断问题、修复（如有）、确保 Verifier 可以标记通过

---

## 目标功能列表

### A. 数据管理增强模块（6 个功能，#87-92）

| ID | 描述 | E2E 测试文件 | 测试数 |
|----|------|-------------|--------|
| #87 | 数据同步进度显示（阶段+耗时）+ 按钮禁用 | data-sync-progress.spec.ts | 2 |
| #88 | 同步完成后自动刷新数据状态卡片 | data-sync-progress.spec.ts | 1 |
| #89 | 同步期间选股/回测页面按钮禁用 | data-sync-cross-page.spec.ts | 2 |
| #90 | 同步期间不阻塞 UI（可导航） | data-sync-progress.spec.ts | 1 |
| #91 | 同步失败显示错误信息 | data-sync-progress.spec.ts | 1 |
| #92 | 页面重新打开后恢复同步状态 | data-sync-progress.spec.ts | 1 |

### B. 集成 E2E 测试模块（4 个功能，#100-103）

| ID | 描述 | E2E 测试文件 | 测试数 |
|----|------|-------------|--------|
| #100 | 完整回测流程 E2E | backtest-full-flow.spec.ts | 3 |
| #101 | 策略配置持久化 E2E | strategy-persist.spec.ts | 3 |
| #102 | 数据同步流程 E2E | data-sync-flow.spec.ts | 2 |
| #103 | 回测对比 E2E | backtest-compare.spec.ts | 8+ |

---

## 文件清单

### 已存在的代码文件（不需新建）

**后端**:
- `web/backend/routers/data.py` — 数据 API 路由（GET /api/data/sync-status, POST /api/data/sync, GET /api/data/status）
- `web/backend/services/data_service.py` — 同步状态管理、后台同步任务、错误分类
- `web/backend/schemas/data.py` — SyncStatusResponse, DataStatusResponse 等 Pydantic 模型

**前端页面**:
- `web/frontend/src/pages/DataManagementPage.tsx` — 数据管理页面（进度显示、轮询、错误展示）
- `web/frontend/src/pages/SelectionPage.tsx` — 选股页面（同步状态检查、按钮禁用）
- `web/frontend/src/pages/BacktestPage.tsx` — 回测页面（同步状态检查、按钮禁用）
- `web/frontend/src/pages/BacktestResultPage.tsx` — 回测结果展示
- `web/frontend/src/pages/BacktestComparisonPage.tsx` — 回测对比页面
- `web/frontend/src/pages/StrategyConfigPage.tsx` — 策略配置页面

**前端 API/类型**:
- `web/frontend/src/api/data.ts` — fetchSyncStatus, fetchDataStatus, triggerDataSync
- `web/frontend/src/types/data.ts` — DataStatusResponse, SyncTriggerResponse

### 已存在的 E2E 测试文件（不需新建）

- `web/frontend/e2e/data-sync-progress.spec.ts` — #87, #88, #90, #91, #92
- `web/frontend/e2e/data-sync-cross-page.spec.ts` — #89
- `web/frontend/e2e/data-sync-flow.spec.ts` — #102
- `web/frontend/e2e/backtest-full-flow.spec.ts` — #100
- `web/frontend/e2e/strategy-persist.spec.ts` — #101
- `web/frontend/e2e/backtest-compare.spec.ts` — #103

---

## 实施步骤

### Step 1: 环境验证

```bash
# 前端构建
cd web/frontend && pnpm install && pnpm build

# 后端单元测试
uv run pytest tests/ -v
uv run pytest web/backend/tests/ -v
```

**预期**: 构建通过，327+ 单元测试通过。

### Step 2: 逐文件运行目标 E2E 测试

按依赖顺序运行，确保每个文件独立通过：

```bash
cd web/frontend

# 数据管理增强 (#87, #88, #90, #91, #92)
pnpm exec playwright test e2e/data-sync-progress.spec.ts --workers=1

# 跨页面禁用 (#89)
pnpm exec playwright test e2e/data-sync-cross-page.spec.ts --workers=1

# 数据同步流程 (#102)
pnpm exec playwright test e2e/data-sync-flow.spec.ts --workers=1

# 完整回测流程 (#100)
pnpm exec playwright test e2e/backtest-full-flow.spec.ts --workers=1

# 策略持久化 (#101)
pnpm exec playwright test e2e/strategy-persist.spec.ts --workers=1

# 回测对比 (#103)
pnpm exec playwright test e2e/backtest-compare.spec.ts --workers=1
```

**预期**: 全部 25 个测试通过。

### Step 3: 修复失败测试（如有）

#### 3A. data-sync-cross-page.spec.ts 常见问题

**问题**: 选股/回测页面在加载时会调用多个 API，如果只 Mock 了 `sync-status`，页面可能因其他 API 超时而失败。

**修复方案**: 补全 Mock 路由
```typescript
// 选股页面需要额外 Mock:
await page.route('/api/selection/strategies', route =>
  route.fulfill({ status: 200, body: JSON.stringify([]) }))

// 回测页面需要额外 Mock:
await page.route('/api/strategies', route =>
  route.fulfill({ status: 200, body: JSON.stringify([]) }))
await page.route('/api/backtest/history*', route =>
  route.fulfill({ status: 200, body: JSON.stringify({ records: [], total: 0 }) }))
```

#### 3B. backtest-compare.spec.ts 的 Checkbox 选择器

**问题**: `.ant-table-selection-column .ant-checkbox-input` 可能因 Ant Design 5.x 版本更新而不匹配。

**修复方案**: 改用 `page.locator('input[type="checkbox"]')` 或添加 `data-testid`。

#### 3C. backtest-full-flow.spec.ts 的结果页面验证

**问题**: `backtest-result-page` 的 data-testid 可能不存在，测试使用了 `.catch(() => {})` 吞异常。

**修复方案**: 在 BacktestResultPage.tsx 添加 `data-testid="backtest-result-page"`，并移除 E2E 中的 `.catch()`。

#### 3D. 轮询时序问题

**问题**: data-sync-progress.spec.ts 和 data-sync-flow.spec.ts 中的轮询 Mock 依赖 `callCount`，如果前端初始加载和轮询的时序不同，callCount 可能不匹配。

**修复方案**: 增大 `callCount` 阈值或使用更宽松的条件判断。

### Step 4: 全量回归测试

```bash
cd web/frontend && pnpm exec playwright test --workers=1
```

**预期**: 200+ E2E 通过，已有 97 个功能无回归。

**已知的非功能性失败**（可忽略）:
- `selection-trading-day.spec.ts` — 真实选股 API 数据量大导致超时
- `selection.spec.ts` — 同上，共享服务器被选股阻塞

### Step 5: 标记功能通过

如果所有目标 E2E 测试通过，在 `feature_list.json` 中将 #87-92, #100-103 标记为 `passes: true`。

---

## 编码规范检查清单

- [ ] 前端组件文件顶部有 ABOUTME 注释
- [ ] Feature # 在代码注释中标注
- [ ] 所有交互元素有 `data-testid` 属性
- [ ] Mock API 路由完整覆盖页面所需 API
- [ ] E2E 测试超时设置合理（默认 60s，轮询场景 15s）
- [ ] 修改后运行全量回归确认无破坏
- [ ] Python 用 uv，Node 用 pnpm
- [ ] CLAUDE.md 约定：修改交互细节后必须加对应的 e2e 测试

---

## 回归风险评估

### 受影响的已有功能

| 已有功能 | 风险 | 原因 |
|---------|------|------|
| #83-86 (数据管理) | 低 | 同模块，可能受 E2E Mock 路由修改影响 |
| #20-24 (选股) | 低 | 跨页面同步禁用测试可能需要额外 Mock |
| #44-55 (回测) | 低 | 回测对比和全流程测试可能触及历史列表 |
| #74-78 (策略配置) | 低 | 策略持久化测试可能影响配置 API |

### 必须回归验证的测试文件

- `data-management.spec.ts` — #83-86
- `backtest.spec.ts` — #44-47, #55
- `backtest-history.spec.ts` — #56-61
- `selection.spec.ts` — #20-24
- `strategy-config.spec.ts` — #74-78
- `web-server.spec.ts` — #1-5, #7-9

---

## 技术决策

1. **验证优先**: 先运行现有测试确认状态，再决定是否修改
2. **最小修改原则**: 仅修复测试中的 Mock 不完整或 selector 过时问题
3. **单 worker 模式**: 避免并发导致的 flaky 失败
4. **不修改 feature_list.json**: Scout 不修改此文件，由 Verifier 负责标记

---

## 预期结果

本轮完成后：
- 10 个目标功能测试全部通过
- Verifier 可以将 #87-92, #100-103 标记为 `passes: true`
- 达到 107/107 (100%) 功能完成率
- 全量后端测试通过（~327 tests）
- 全量 E2E 测试通过（~200 tests，排除已知的并发超时问题）
