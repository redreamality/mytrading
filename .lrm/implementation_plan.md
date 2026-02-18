# 实施计划: Iteration 17 — 回测完整链 + 数据管理基础 + 集成测试 + E2E 闭环

## 概述

**当前进度**: 56/107 (52%)
**本轮目标**: 验证通过 21 个功能，预计完成后达到 77/107 (72%)
**核心策略**: 大部分代码和 E2E 测试已由前几轮实现，本轮重点是排查测试失败原因、修复代码/测试缺陷、确保 Verifier 能标记通过

**三大模块**:
1. **回测完整链** (#48, #51, #53, #54) — 解除下游 30+ 个功能的阻塞
2. **回测历史** (#56-61) — 依赖 #53，已有代码和 E2E
3. **数据管理基础 + 集成测试 + E2E** (#83-86, #93, #94-98, #99, #104) — 已有代码和 E2E，需确保通过

---

## 目标功能列表

### A. 回测完整链（4 个，解除大量阻塞）

| ID | 描述 | 依赖 | 现有代码 | 现有 E2E |
|----|------|------|---------|---------|
| #48 | 高级参数折叠面板展示所选策略的参数 schema | #44✓ | AdvancedParamsPanel.tsx | backtest-advanced.spec.ts (3 tests) |
| #51 | 回测执行 spinner + 计时器 + 按钮禁用 | #50✓ | BacktestPage.tsx (BacktestProgress) | backtest-execution.spec.ts (3 tests) |
| #53 | 回测完成后结果自动保存并展示 | #50✓ | backtest_service._save_backtest_result() | backtest-save.spec.ts (1 test) |
| #54 | 策略参数临时覆盖通过 strategy_params | #48, #49✓ | AdvancedParamsPanel + request body | backtest-advanced.spec.ts (2 tests) |

### B. 回测历史（6 个，依赖 #53）

| ID | 描述 | 依赖 | 现有代码 | 现有 E2E |
|----|------|------|---------|---------|
| #56 | GET /api/backtest/history 历史列表 | #53 | backtest_service.get_backtest_history() | backtest-history.spec.ts (2 tests) |
| #57 | 按策略名称筛选 | #56 | BacktestHistoryList (filter Select) | backtest-history.spec.ts (1 test) |
| #58 | 按执行时间排序 | #56 | BacktestHistoryList (Table sorter) | backtest-history.spec.ts (1 test) |
| #59 | DELETE 删除 + 二次确认 | #56 | DELETE endpoint + Modal.confirm | backtest-history.spec.ts (2 tests) |
| #60 | 空列表提示 | #56 | Empty 组件 | backtest-history.spec.ts (1 test) |
| #61 | 损坏文件标记 | #56 | is_corrupted Tag | backtest-history.spec.ts (2 tests) |

### C. 数据管理基础（5 个，依赖 #82✓）

| ID | 描述 | 依赖 | 现有代码 | 现有 E2E |
|----|------|------|---------|---------|
| #83 | 数据管理页面展示各数据类型统计 | #82✓ | DataManagementPage.tsx + DataTypeCard | data-management.spec.ts (3 tests) |
| #84 | data/ 不存在时显示「未初始化」 | #82✓ | 条件渲染 | data-management.spec.ts (1 test) |
| #85 | data_status.json 缓存不存在时触发扫描 | #82✓ | data_service + API | data-status-api.spec.ts |
| #86 | POST /api/data/sync 同步触发 | #82✓ | data_service.start_data_sync() | data-management.spec.ts (3 tests) |
| #93 | 数据管理卡片排列 + 同步进度 UI | #83 | Card Row/Col 布局 | data-management.spec.ts (共用) |

### D. 后端集成测试（5 个，无阻塞依赖）

| ID | 描述 | 依赖 | 现有测试文件 |
|----|------|------|------------|
| #94 | 仪表板 API 集成测试 | #10✓ | web/backend/tests/test_dashboard.py |
| #95 | 选股 API 集成测试 | #24✓ | web/backend/tests/test_selection.py |
| #96 | 回测 API 集成测试 | #49✓ | web/backend/tests/test_backtest.py |
| #97 | 策略 API 集成测试 | #74✓ | web/backend/tests/test_strategy.py |
| #98 | 数据管理 API 集成测试 | #82✓ | web/backend/tests/test_data.py |

### E. 前端 E2E 流程测试（2 个）

| ID | 描述 | 依赖 | 现有 E2E |
|----|------|------|---------|
| #99 | 完整选股流程 E2E | #34✓ | selection-full-flow.spec.ts (2 tests) |
| #104 | 导航切换验证 | #1✓ | navigation.spec.ts (6 tests) |

---

## 需要修改/创建的文件列表

### 现有文件（需审查并可能修复）

| 文件路径 | 功能覆盖 | 审查重点 |
|---------|---------|---------|
| `web/frontend/src/components/backtest/AdvancedParamsPanel.tsx` | #48, #54 | schema 加载、data-testid 属性、参数差异追踪 |
| `web/frontend/src/pages/BacktestPage.tsx` | #48, #51, #53, #54, #56 | Spinner/计时器/按钮禁用逻辑、SSE 完成后跳转、历史列表加载 |
| `web/frontend/src/components/backtest/BacktestHistoryList.tsx` | #56-61 | data-testid、筛选/排序/删除/空提示/损坏标记 |
| `web/frontend/src/pages/DataManagementPage.tsx` | #83-86, #93 | data-testid、卡片展示、同步按钮、未初始化状态 |
| `web/backend/services/backtest_service.py` | #53, #56-61, #96 | 结果保存逻辑、历史列表、删除功能 |
| `web/backend/services/data_service.py` | #85, #86, #98 | 缓存扫描触发、同步逻辑 |
| `web/backend/routers/backtest.py` | #53, #56, #59, #96 | 路由注册顺序、API 响应格式 |
| `web/backend/routers/data.py` | #85, #86, #98 | API 端点 |
| `web/backend/tests/test_backtest.py` | #96 | 确保覆盖任务创建、状态查询、结果获取 |
| `web/backend/tests/test_dashboard.py` | #94 | 确保覆盖正常响应和无数据响应 |
| `web/backend/tests/test_selection.py` | #95 | 确保覆盖参数校验、正常执行、无数据错误 |
| `web/backend/tests/test_strategy.py` | #97 | 确保覆盖 GET 列表、GET schema、PUT 更新、校验失败 |
| `web/backend/tests/test_data.py` | #98 | 确保覆盖 GET 状态、POST 同步、状态查询 |

### E2E 测试文件（需审查并可能修复）

| 文件路径 | 功能覆盖 | 审查重点 |
|---------|---------|---------|
| `web/frontend/e2e/backtest-advanced.spec.ts` | #48, #54 | 3+2=5 tests 是否稳定通过 |
| `web/frontend/e2e/backtest-execution.spec.ts` | #51 | 3 tests, SSE mock 是否正确 |
| `web/frontend/e2e/backtest-save.spec.ts` | #53 | 1 test, 可能需要更强的验证（补充测试） |
| `web/frontend/e2e/backtest-history.spec.ts` | #56-61 | 9 tests, mock API 匹配前端实现 |
| `web/frontend/e2e/data-management.spec.ts` | #83-86 | 7 tests, 页面 data-testid 匹配 |
| `web/frontend/e2e/data-status-api.spec.ts` | #85 | 缓存扫描测试 |
| `web/frontend/e2e/selection-full-flow.spec.ts` | #99 | 2 tests, 流程完整性 |
| `web/frontend/e2e/navigation.spec.ts` | #104 | 6 tests, 页面加载验证 |

---

## 具体实现方案

### Phase 0: 诊断（优先级最高）

在修改任何代码之前，先运行现有测试，记录失败原因：

```bash
# 后端测试
uv run pytest web/backend/tests/ -v 2>&1 | tee /tmp/backend-test-result.txt

# 前端构建
cd web/frontend && pnpm install && pnpm build

# 目标 E2E 测试（逐个运行以隔离问题）
cd web/frontend && pnpm exec playwright test backtest-advanced.spec.ts --reporter=list
cd web/frontend && pnpm exec playwright test backtest-execution.spec.ts --reporter=list
cd web/frontend && pnpm exec playwright test backtest-save.spec.ts --reporter=list
cd web/frontend && pnpm exec playwright test backtest-history.spec.ts --reporter=list
cd web/frontend && pnpm exec playwright test data-management.spec.ts --reporter=list
cd web/frontend && pnpm exec playwright test data-status-api.spec.ts --reporter=list
cd web/frontend && pnpm exec playwright test selection-full-flow.spec.ts --reporter=list
cd web/frontend && pnpm exec playwright test navigation.spec.ts --reporter=list
```

根据诊断结果，逐个修复问题。

### Phase 1: 回测完整链修复 (#48, #51, #53, #54)

#### 1.1 Feature #48: 高级参数面板

**已有代码**: `AdvancedParamsPanel.tsx` 组件
**已有测试**: `backtest-advanced.spec.ts` 3 个测试

**关键检查点**:
- `[data-testid="advanced-params-panel"]` 容器在策略选择后可见
- `[data-testid="advanced-params-header"]` 可点击展开
- `[data-testid="param-{name}"]` 每个参数控件可见
- schema API `GET /api/strategies/{name}/schema` 被正确调用

**常见失败原因**:
1. data-testid 命名不匹配（代码 vs 测试）
2. schema API 返回的参数名与测试期望不匹配
3. Collapse 组件默认展开/折叠状态与测试预期不同
4. API 响应延迟导致 waitForSelector 超时

**修复策略**:
- 对比 `AdvancedParamsPanel.tsx` 中实际的 data-testid 与 E2E 测试中使用的选择器
- 确保 `GET /api/strategies/{name}/schema` 返回正确的 `params` 数组
- 在需要时调整 timeout 或添加 waitFor

#### 1.2 Feature #51: 执行期间 Spinner + 计时器

**已有代码**: `BacktestPage.tsx` 中 BacktestProgress 部分
**已有测试**: `backtest-execution.spec.ts` 3 个测试

**关键检查点**:
- `[data-testid="backtest-spinner"]` 在提交后可见
- `[data-testid="backtest-timer"]` 显示 mm:ss 格式并递增
- `[data-testid="run-backtest-btn"]` 执行期间 disabled

**常见失败原因**:
1. SSE mock 的 text/event-stream 格式不正确
2. Spinner data-testid 不匹配（可能用的是 Spin 组件，没有自定义 testid）
3. 计时器内部 setInterval 逻辑在 mock SSE 环境下不触发
4. 按钮禁用逻辑依赖的状态变量不正确

**修复策略**:
- 确保 BacktestProgress 组件的 spinner 元素有 `data-testid="backtest-spinner"`
- 确保计时器元素有 `data-testid="backtest-timer"`
- 检查 SSE 处理逻辑（EventSource 在 mock 环境下的行为）

#### 1.3 Feature #53: 结果自动保存并展示

**已有代码**: `backtest_service._save_backtest_result()` + SSE completed 事件包含 result_id
**已有测试**: `backtest-save.spec.ts` 1 个测试

**关键检查点**:
- 回测完成后 SSE completed 事件包含 `result_id`
- 结果自动保存到 `output/backtest/{result_id}.json`
- 前端在收到 completed + result_id 后导航到结果页或显示链接

**当前测试问题分析**:
- backtest-save.spec.ts 使用 `request.post` 直接调用 API（非 UI 测试）
- 测试验证 SSE 流中 completed 事件的 result_id
- 在测试环境中，回测引擎可能走 ImportError mock 分支，需确认 mock 数据格式正确
- 测试用 `request.get` 获取 SSE 响应，需确认 Playwright 的 request API 能正确接收 SSE

**修复策略**:
- 如果 API 测试不够稳定，改用 mock API + 前端交互测试
- 补充一个 E2E 测试：提交回测 → mock SSE completed → 验证 result_id 显示/链接
- 确保 `_save_backtest_result()` 在 mock 环境下正确生成文件
- 考虑增加后端单元测试验证保存逻辑

#### 1.4 Feature #54: 策略参数临时覆盖

**已有代码**: AdvancedParamsPanel + BacktestPage 提交逻辑
**已有测试**: `backtest-advanced.spec.ts` 2 个测试

**依赖 #48**: 需要先确保高级参数面板正常工作

**关键检查点**:
- 修改参数后，POST body 包含 `strategy_params: {modified_key: value}`
- 未修改参数时，`strategy_params: null`
- 修改不影响 `configs/strategies.json`

**修复策略**:
- 确保 AdvancedParamsPanel 正确追踪「与默认值的差异」
- 验证提交时 request body 的 strategy_params 字段格式

### Phase 2: 回测历史修复 (#56-61)

**已有代码**:
- 后端: `get_backtest_history()`, `delete_backtest_record()` in backtest_service.py
- 前端: `BacktestHistoryList.tsx`
- E2E: `backtest-history.spec.ts` 9 个测试

**关键检查点**:

| Feature | 测试选择器 | 验证内容 |
|---------|-----------|---------|
| #56 | `[data-testid="backtest-history-list"]` | 列表区域可见 |
| #57 | `[data-testid="history-strategy-filter"]` | 筛选 Select 可见 |
| #58 | `table tbody tr:first-child` | 最新记录在前 |
| #59 | `[data-testid="delete-btn-{id}"]` + `.ant-modal-confirm` | 删除按钮 + 确认框 |
| #60 | `[data-testid="empty-history"]` | 空列表提示 |
| #61 | `[data-testid="corrupted-tag"]` | 损坏标记 Tag |

**常见失败原因**:
1. `BacktestHistoryList` 组件使用的 data-testid 与 E2E 不匹配
2. 历史列表默认折叠（需要点击展开才可见）
3. Mock API 的 URL 匹配问题（`/api/backtest/history*` 的 glob 匹配）
4. Ant Design Table 的 sorter/filter 功能在 E2E 中的交互方式

**修复策略**:
- 逐一对比 `BacktestHistoryList.tsx` 中的 data-testid 属性
- 确保 E2E 的 mock API URL pattern 正确匹配
- 回测历史列表是否在页面加载时即可见（而非需要滚动/展开）

### Phase 3: 数据管理基础修复 (#83-86, #93)

**已有代码**: `DataManagementPage.tsx` + `DataTypeCard` 组件
**已有测试**: `data-management.spec.ts` 7 个测试

**关键检查点**:

| Feature | 测试选择器 | 验证内容 |
|---------|-----------|---------|
| #83 | `[data-testid="data-management-page"]` + `[data-testid="data-type-card-{type}"]` | 6 种卡片可见 + 中文名称 + 文件数量 |
| #84 | `[data-testid="data-type-card-kline"]` contains "未初始化" | mock 全零数据 → 显示未初始化 |
| #85 | API 请求验证 | data_status.json 缺失时触发后台扫描 |
| #86 | `[data-testid="start-sync-btn"]` | 同步按钮 + POST 请求 + 同步中禁用 |
| #93 | Card Row/Col 布局 | 卡片网格排列 |

**修复策略**:
- 确保 `DataManagementPage` 渲染了 `data-testid="data-management-page"` 容器
- 确保每个 `DataTypeCard` 有 `data-testid="data-type-card-{type}"` 属性
- 确保同步按钮有 `data-testid="start-sync-btn"` 属性
- #93 (style): 确保卡片使用 Row/Col 或 CSS Grid 布局

### Phase 4: 后端集成测试确认 (#94-98)

**目标**: 确认已有后端测试已经充分覆盖各模块的集成测试需求

| Feature | 测试文件 | 需要覆盖的测试场景 |
|---------|---------|------------------|
| #94 | test_dashboard.py | GET /api/dashboard/overview 正常响应 + 无数据响应 |
| #95 | test_selection.py | POST /api/selection/run 参数校验 + 正常执行 + 无数据错误 |
| #96 | test_backtest.py | 任务创建 + 状态查询 + 结果获取 |
| #97 | test_strategy.py | GET 列表 + GET schema + PUT 更新 + 参数校验失败 |
| #98 | test_data.py | GET 状态 + POST 同步触发 + 状态查询 |

**修复策略**:
- 审查每个测试文件，确认上述场景都有对应测试用例
- 如果缺少，补充必要的测试
- 确保 `uv run pytest web/backend/tests/ -v` 全部通过

### Phase 5: 前端 E2E 流程测试 (#99, #104)

**#99 完整选股流程**: `selection-full-flow.spec.ts` 2 个测试
- 打开页面 → 选策略 → 执行 → 验证结果
- 使用 mock API

**#104 导航切换**: `navigation.spec.ts` 6 个测试
- 5 个页面直接 URL 访问
- 菜单导航验证

**修复策略**: 这些测试主要验证页面基本可访问和路由正确，通常问题少，直接运行确认即可。

### Phase 6: 构建和全量回归

```bash
# 1. 前端构建
cd web/frontend && pnpm install && pnpm build

# 2. 后端测试
uv run pytest tests/ -v
uv run pytest web/backend/tests/ -v

# 3. 定向 E2E 测试（本轮目标）
cd web/frontend && pnpm exec playwright test \
  backtest-advanced.spec.ts \
  backtest-execution.spec.ts \
  backtest-save.spec.ts \
  backtest-history.spec.ts \
  data-management.spec.ts \
  data-status-api.spec.ts \
  selection-full-flow.spec.ts \
  navigation.spec.ts

# 4. 全量 E2E 回归
cd web/frontend && pnpm exec playwright test
```

---

## TDD 测试策略

### 执行顺序

1. **诊断阶段**: 运行所有现有测试，记录失败列表
2. **后端先行**: 确保后端 API 测试全部通过 (#94-98)
3. **修复代码**: 根据 E2E 失败原因，修复前端组件的 data-testid、逻辑问题
4. **补充测试**: 如果现有 E2E 不够充分，补充额外测试
5. **回测链优先**: 先修复 #48 → #54，再修复 #53 → #56-61
6. **数据管理**: 修复 #83-86, #93
7. **流程测试**: 确认 #99, #104

### 关键测试依赖链

```
#48 (高级参数面板) → #54 (参数覆盖)
#53 (结果保存) → #56 (历史列表) → #57, #58, #59, #60, #61
#83 → #93
```

必须按此顺序修复，先修复上游功能再验证下游。

---

## 编码规范检查清单

- [ ] Python 文件使用 `from __future__ import annotations`
- [ ] 函数签名有完整类型标注和 docstring
- [ ] TypeScript 接口有 JSDoc 注释
- [ ] 前端组件文件顶部有 ABOUTME 注释
- [ ] 新功能对应的 Feature # 在代码注释中标注
- [ ] 所有交互元素有 `data-testid` 属性
- [ ] 文件行数合理（不超过 300 行）
- [ ] 命名规范：Python snake_case / TypeScript camelCase/PascalCase
- [ ] 使用 `web.backend.exceptions` 中的异常类
- [ ] logging.getLogger(__name__) 而非 print
- [ ] 前端交互变更有对应 E2E 测试（CLAUDE.md 约定）
- [ ] Python 用 uv，Node 用 pnpm

---

## 回归风险评估

### 高风险

1. **BacktestPage.tsx 修改** — 可能影响已通过的 #44-47, #49-50, #55
   - 缓解：仅修复 data-testid 和逻辑 bug，不改动已验证的功能
   - 回归验证：backtest.spec.ts, backtest-api.spec.ts

2. **backtest_service.py 修改** — 可能影响已通过的 #49, #50, #52, #55
   - 缓解：只修改未通过功能的代码路径
   - 回归验证：backtest-api.spec.ts, test_backtest.py

### 中风险

3. **DataManagementPage.tsx 修改** — 可能影响页面加载
   - 缓解：主要是 data-testid 属性调整
   - 回归验证：navigation.spec.ts

4. **BacktestHistoryList.tsx 修改** — 新组件，影响范围小
   - 回归验证：backtest.spec.ts

### 低风险

5. **后端测试补充** — 只增加测试，不改功能代码
6. **E2E 测试修复** — 只改测试文件，不影响应用

### 需要回归验证的测试文件

**必须通过**（已有 passes=true 的功能）:
- `web/frontend/e2e/backtest.spec.ts` — #44-47, #55
- `web/frontend/e2e/backtest-api.spec.ts` — #49, #50, #52
- `web/frontend/e2e/dashboard-*.spec.ts` — #10-19 系列
- `web/frontend/e2e/selection*.spec.ts` — #20-33 系列
- `web/frontend/e2e/web-server.spec.ts` — #1-5, #7-9
- `web/frontend/e2e/error-*.spec.ts` — #105-107
- `web/frontend/e2e/kline-api.spec.ts` — #39
- `web/frontend/e2e/selection-kline.spec.ts` — #36-38, #41-43

---

## 技术决策

1. **诊断优先**: 先运行测试了解失败原因，再有针对性地修复，避免盲目重写
2. **最小改动原则**: 代码已大部分实现，只修复 data-testid 不匹配、逻辑 bug 等小问题
3. **Mock API 一致性**: E2E 测试中 mock 的 API 响应格式必须与后端实际响应一致
4. **SSE 测试稳定性**: 回测执行的 SSE mock 需确保 EventSource 格式正确（`event: status\ndata: {json}\n\n`）
5. **后端集成测试**: 使用 httpx.AsyncClient + ASGITransport，与已有测试保持一致

---

## 关键 data-testid 汇总

### 回测页面 (BacktestPage)
- `data-testid="backtest-page"` — 页面容器
- `data-testid="strategy-select"` — 策略下拉框
- `data-testid="start-date"` — 开始日期
- `data-testid="end-date"` — 结束日期
- `data-testid="run-backtest-btn"` — 提交按钮
- `data-testid="advanced-params-panel"` — 高级参数面板容器
- `data-testid="advanced-params-header"` — 面板折叠头部
- `data-testid="param-{name}"` — 参数控件
- `data-testid="backtest-spinner"` — 执行 spinner
- `data-testid="backtest-timer"` — 计时器
- `data-testid="backtest-history-list"` — 历史列表容器
- `data-testid="history-strategy-filter"` — 策略筛选
- `data-testid="delete-btn-{result_id}"` — 删除按钮
- `data-testid="empty-history"` — 空列表提示
- `data-testid="corrupted-tag"` — 损坏标记

### 数据管理页面 (DataManagementPage)
- `data-testid="data-management-page"` — 页面容器
- `data-testid="data-type-card-{type}"` — 数据类型卡片 (kline/weekly/index/financial/sector/mktcap)
- `data-testid="start-sync-btn"` — 同步按钮

### 策略配置页面 (StrategyConfigPage)
- `data-testid="strategy-config-page"` — 页面容器
