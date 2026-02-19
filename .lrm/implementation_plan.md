# 实施计划：Iteration 24 — 最终冲刺 (#87-92, #100-103)

## 概述

**当前进度**：97/107 (91%)
**目标**：97/107 → 107/107 (100%)

剩余 10 个功能分为两组：
- **数据同步交互组** (#87-92)：前端数据管理页面的同步进度、自动刷新、跨页面禁用、非阻塞 UI、错误显示、状态恢复
- **E2E 集成测试组** (#100-103)：完整回测流程、策略配置持久化、数据同步流程、回测对比

## 关键背景（来自 Iteration 23 的教训）

### 上一轮的情况

Iteration 23 已经完成了完整的代码实现和 E2E 测试编写，Implementer 的自审报告确认所有 25 个目标 E2E 测试均通过。但 **Reviewer 给出了 FAIL 判定**，原因是：

1. **CRITICAL (C1)**: 6 个文件变更未提交到 git
   - `src/mytrading/indicators/kdj.py` — KDJ lfilter 向量化重构
   - `src/mytrading/market_data/scheduler.py` — 代理禁用函数提取
   - `src/mytrading/strategies/base.py` — 修复 precompute_signals 基类缺失 bug
   - `src/mytrading/market_data/network.py` — 新文件（代理禁用）
   - `交易策略.md` — 文档更新
   - `implementation_plan.json` — 已删除的旧文件

2. **WARNING (W3)**: `backtest-full-flow.spec.ts` 中 `.catch(() => {})` 吞掉断言 — Feature #100 核心测试可能永远通过
3. **WARNING**: `strategy-persist.spec.ts` 缺少真实用户操作，无法验证"持久化"功能

### Verifier 未运行

由于 Reviewer 判定 FAIL，流水线未进入 Verifier 阶段。因此这 10 个功能在 `feature_list.json` 中仍然是 `passes: false`。

### 本轮需要做的事情

1. **提交未提交的代码** — 解决 C1
2. **修复 E2E 测试质量问题** — 解决 W3（backtest-full-flow.spec.ts 的 .catch 吞掉断言）
3. **增强 strategy-persist.spec.ts** — 添加真实用户操作验证持久化
4. **运行全量验证** — 确保所有测试通过

## 功能清单

| ID  | 模块 | 描述 | 依赖 | E2E 文件 |
|-----|------|------|------|----------|
| #87 | data-management | 同步进度显示（阶段+耗时+按钮禁用） | #86✓ | data-sync-progress.spec.ts |
| #88 | data-management | 同步完成后自动刷新数据卡片 | #86✓ | data-sync-progress.spec.ts |
| #89 | data-management | 同步期间选股/回测按钮禁用 | #86✓,#24✓,#49✓ | data-sync-cross-page.spec.ts |
| #90 | data-management | 同步期间不阻塞 UI | #86✓ | data-sync-progress.spec.ts |
| #91 | data-management | 同步失败显示错误信息 | #86✓ | data-sync-progress.spec.ts |
| #92 | data-management | 关闭重开后恢复同步状态 | #86✓ | data-sync-progress.spec.ts |
| #100 | frontend-e2e | 完整回测流程 E2E | #62✓ | backtest-full-flow.spec.ts |
| #101 | frontend-e2e | 策略配置持久化 E2E | #78✓ | strategy-persist.spec.ts |
| #102 | frontend-e2e | 数据同步流程 E2E | #86✓ | data-sync-flow.spec.ts |
| #103 | frontend-e2e | 回测对比 E2E | #69✓ | backtest-compare.spec.ts |

## 当前代码分析

### 已有实现（代码完备）

1. **DataManagementPage.tsx** — 完整实现 #87-92：
   - `data-testid="sync-progress"` 进度容器 ✓
   - `data-testid="sync-stage"` 阶段显示 ✓
   - `data-testid="sync-elapsed"` 耗时显示 ✓
   - `data-testid="start-sync-btn"` 按钮禁用 ✓
   - `data-testid="sync-error-alert"` 错误提示 ✓
   - 2s 轮询 + 自动刷新 + 状态恢复 ✓

2. **SelectionPage.tsx** — `sync-in-progress-alert` + `run-selection-button` 禁用 ✓
3. **BacktestPage.tsx** — `sync-disabled-tip` + `run-backtest-btn` 禁用 ✓
4. **后端 data_service.py** — sync-status API、错误分类、文件锁恢复 ✓

### 需要修复的问题

| 文件 | 问题 | 严重程度 |
|------|------|---------|
| Git 工作区 | 6 个文件未提交（含 base.py bug fix） | P0 |
| `backtest-full-flow.spec.ts:95-101` | `.catch(() => {})` 吞掉断言，测试永远通过 | P1 |
| `strategy-persist.spec.ts:36-94` | 缺少真实用户操作，无法验证持久化 | P1 |

## 实施步骤

### Step 1: 提交未提交的代码（解决 C1）

**目标**：将工作区的 6 个文件变更正式提交到 git。

**操作**：
```bash
git add src/mytrading/indicators/kdj.py
git add src/mytrading/market_data/scheduler.py
git add src/mytrading/strategies/base.py
git add src/mytrading/market_data/network.py
git add "交易策略.md"
git rm implementation_plan.json  # 如果还在跟踪的话
git commit -m "fix: add precompute_signals to StrategyBase, vectorize KDJ, extract network module"
```

**文件清单**：
- `src/mytrading/indicators/kdj.py` — KDJ lfilter 向量化重构
- `src/mytrading/market_data/scheduler.py` — `_force_disable_proxies` 提取到 network.py
- `src/mytrading/strategies/base.py` — 添加 `precompute_signals()` 基类默认方法
- `src/mytrading/market_data/network.py` — 新文件
- `交易策略.md` — 文档补全
- `implementation_plan.json` — 删除旧文件

### Step 2: 修复 `backtest-full-flow.spec.ts` 的 `.catch` 问题（解决 W3）

**文件**：`web/frontend/e2e/backtest-full-flow.spec.ts`

**问题**：第 95-101 行的测试用 `.catch(() => {})` 吞掉了断言错误，导致测试永远通过，不能真正验证 Feature #100 的核心功能。

**修复方案**：
1. 移除 `.catch(() => {})` 包装
2. 确保回测结果页面有正确的 `data-testid="backtest-result-page"` 属性
3. 如果 BacktestResultPage 没有这个 testid，需要添加
4. 验证 `"总收益率"` 文本确实在页面上显示

**需要检查和可能修改的文件**：
- `web/frontend/e2e/backtest-full-flow.spec.ts` — 移除 .catch，修复断言
- `web/frontend/src/pages/BacktestResultPage.tsx` — 确保 `data-testid="backtest-result-page"` 存在

**修复后的测试代码应类似**：
```typescript
test('回测结果页面展示指标和图表', async ({ page }) => {
  await setupMocks(page)
  await page.goto(`/backtest/result/${MOCK_RESULT.result_id}`)

  // 验证结果页面加载
  await expect(page.locator('[data-testid="backtest-result-page"]')).toBeVisible({ timeout: 5000 })

  // 验证指标卡片显示
  await expect(page.getByText('总收益率')).toBeVisible({ timeout: 5000 })
})
```

**关键注意**：移除 .catch 后，如果 BacktestResultPage 没有 `data-testid="backtest-result-page"`，需要添加。检查步骤：
1. 读取 `web/frontend/src/pages/BacktestResultPage.tsx`
2. 查找根容器是否有 `data-testid="backtest-result-page"`
3. 如果没有，在根 div 上添加此属性
4. 确认 Mock 的 `/api/backtest/*/result` 路由正确匹配 result_id

### Step 3: 增强 `strategy-persist.spec.ts` 的持久化验证

**文件**：`web/frontend/e2e/strategy-persist.spec.ts`

**问题**：测试只是加载页面和刷新，没有真正执行"修改参数→保存→刷新→验证"的用户操作流。

**修复方案**：
增强第二个和第三个测试，加入真实的用户交互。

**测试 "修改策略参数后刷新页面验证持久化" 应有的流程**：
1. 加载页面，验证 bbi_kdj 显示
2. 找到 bbi_kdj 策略的编辑入口（可能是卡片上的按钮）
3. Mock PUT `/api/strategies/bbi_kdj` 返回成功
4. 触发某种修改操作（如点击编辑按钮、修改参数等）
5. 等待 PUT 请求发送（使用 `page.waitForRequest`）
6. 刷新页面（此时 GET 返回更新后的数据 MOCK_STRATEGIES_UPDATED）
7. 验证更新后的数据正确显示（如 period=30）

**测试 "禁用策略后刷新验证" 应有的流程**：
1. 加载页面
2. 找到 big_bullish 的启用/禁用 Switch
3. 点击 Switch 切换状态
4. Mock PUT 返回成功（使用 `page.waitForRequest` 确认 PUT 发送）
5. 刷新页面（GET 返回更新后数据 MOCK_STRATEGIES_TOGGLED）
6. 验证 Switch 状态反映更新后的值

**需要检查和可能修改的文件**：
- `web/frontend/e2e/strategy-persist.spec.ts` — 增强测试
- `web/frontend/src/pages/StrategyConfigPage.tsx` — 确认 data-testid 属性
- `web/frontend/src/components/strategy/StrategyCard.tsx` — 确认编辑/保存按钮的 testid

**关键 data-testid 需要确认**：
- `[data-testid="strategy-card-bbi_kdj"]` — 策略卡片
- `[data-testid="edit-params-btn-bbi_kdj"]` — 编辑按钮
- `[data-testid="enable-switch-bbi_kdj"]` 或类似 — 启用/禁用 Switch
- `[data-testid="save-params-btn-bbi_kdj"]` — 保存按钮
- `[data-testid="param-input-period"]` — 参数输入框

### Step 4: 验证所有目标 E2E 测试通过

**操作**：运行所有 6 个目标 E2E spec 文件
```bash
cd web/frontend && pnpm exec playwright test \
  e2e/data-sync-progress.spec.ts \
  e2e/data-sync-cross-page.spec.ts \
  e2e/data-sync-flow.spec.ts \
  e2e/backtest-full-flow.spec.ts \
  e2e/strategy-persist.spec.ts \
  e2e/backtest-compare.spec.ts
```

**预期结果**：25+ 个测试全部通过

### Step 5: 确保构建通过

```bash
cd web/frontend && pnpm install && pnpm build
```

### Step 6: 运行全量单元测试

```bash
uv run pytest tests/ -v
uv run pytest web/backend/tests/ -v
```

### Step 7: 全量 E2E 回归测试

```bash
cd web/frontend && pnpm exec playwright test
```

**已知预期**：selection-trading-day.spec.ts 的 #29 测试可能因选股 API 并发超时而超时，这是预存在的已知问题，不影响功能验证。

## TDD 测试策略

本轮的核心工作是 **Test-Fix** 策略：
1. 提交已有代码
2. 修复测试质量问题（.catch 吞掉断言、缺少真实用户操作）
3. 运行测试验证
4. 如有失败则修复前端代码使其通过

## 编码规范检查清单

- [ ] 修改交互细节后有对应 E2E 测试验证（已有）
- [ ] Python 文件使用 `from __future__ import annotations`
- [ ] TypeScript 组件使用 `data-testid` 属性便于 E2E 测试
- [ ] 函数签名有类型标注
- [ ] 中文注释和提示文本
- [ ] 文件行数合理（单文件不超过 300 行）
- [ ] snake_case (Python) / camelCase (TypeScript)
- [ ] 不引入新的 npm/pypi 依赖

## i18n

本项目不使用 i18n，中文文本硬编码。关键文本与 E2E 预期匹配表：

| 文本 | 位置 | E2E 验证文件 |
|------|------|-------------|
| `"数据同步完成"` | DataManagementPage message.success | data-sync-progress.spec.ts, data-sync-flow.spec.ts |
| `"数据同步已启动"` | DataManagementPage message.success | data-sync-flow.spec.ts |
| `"网络连接失败"` | sync-error-alert description | data-sync-progress.spec.ts, data-sync-flow.spec.ts |
| `"总收益率"` | BacktestResultPage 指标标签 | backtest-full-flow.spec.ts |

## 回归风险评估

### 可能受影响的已有功能

| 功能组 | 风险原因 | 回归测试 |
|--------|---------|---------|
| #44-55 回测 | 修复 backtest-full-flow.spec.ts 可能涉及 BacktestResultPage | backtest.spec.ts, backtest-api.spec.ts |
| #74-81 策略配置 | 增强 strategy-persist.spec.ts 可能涉及 StrategyConfigPage | strategy-config.spec.ts |
| #69-73 回测对比 | backtest-compare.spec.ts 已包含 #103 验证 | backtest-compare.spec.ts |
| #83-92 数据管理 | 提交 network.py 新文件 | data-sync-*.spec.ts |
| 核心策略/指标 | 提交 KDJ 向量化和 base.py bug fix | tests/ 单元测试 |

### 需要回归验证的关键测试

- 全量后端单元测试（`tests/` + `web/backend/tests/`）
- 全量 E2E 测试（`web/frontend/e2e/`）
- 特别关注：backtest-*.spec.ts, strategy-*.spec.ts, data-*.spec.ts

## 技术决策

1. **优先提交代码**：解决 Reviewer 的 CRITICAL 问题
2. **修复测试质量而非新增测试**：移除 .catch 让断言生效、补充真实用户操作
3. **最小化修改原则**：只修改让 E2E 测试正确通过的最小代码
4. **保持现有架构**：不改动轮询、Mock 策略等基础设施
5. **可能需要 import 调整**：如果 `kdj.py` 的函数内部 import 被要求改为顶部，可移动（解决 W1）
