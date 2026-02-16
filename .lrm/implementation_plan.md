# 实施计划：最后 10 个功能 — 冲刺 33/33 (100%)

## 0. 背景

### 当前状态
- **23/33 功能在 feature_list.json 中标记为 passes: true**（69.7%）
- **剩余 10 个功能全部代码已实现或部分实现**，但 Verifier 未标记为通过
- 本轮目标：一次冲刺完成全部 10 个功能，达到 33/33 (100%)

### 剩余功能分析

| ID | 模块 | 描述 | 代码状态 | 缺失原因 | depends_on |
|----|------|------|---------|---------|------------|
| #6 | web-server | data 目录不存在时界面正常加载 | 已实现 | 缺少专门 E2E 测试 | [1] ✓ |
| #14 | dashboard | 数据过期警告（超过 2 个交易日） | 已实现 | dashboard-ui.spec.ts 使用条件断言，有数据环境跳过 | [10] ✓ |
| #15 | dashboard | 无数据时仪表板占位提示 | 已实现 | 同上 | [10] ✓ |
| #16 | dashboard | data_status.json 缓存回退 | 已实现 | dashboard-ui.spec.ts 条件断言不够确定性 | [10] ✓ |
| #17 | dashboard | 仪表板首页加载 < 3 秒 | 已实现 | dashboard-ui.spec.ts 性能测试已有 | [10] ✓ |
| #18 | dashboard | 卡片网格布局 | 已实现 | dashboard-ui.spec.ts 条件断言 | [10] ✓ |
| #25 | selection | spinner + 计时器 | 已实现 | selection-run.spec.ts 有测试但超时不稳定 | [24] ✓ |
| #26 | selection | 执行期间按钮禁用 | 已实现 | 同上 | [24] ✓ |
| #28 | selection | 90 天自动清理 | 已实现 | 有单元测试但缺 E2E 覆盖 | [27] ✓ |
| #29 | selection | 非交易日回退 + Toast | 已实现 | 有单元测试但缺 E2E 覆盖 | [24] ✓ |

### 核心问题

经分析，10 个功能未通过的**根本原因不是代码缺失，而是 E2E 测试覆盖不充分或不够确定性**：

1. **dashboard-ui.spec.ts 中的条件断言**：`if (data.data_outdated) { ... }` 在有数据环境中直接跳过验证
2. **selection-run.spec.ts**：选股操作耗时 ~170s，测试超时不稳定
3. **#6, #28, #29**：完全没有专门的 E2E spec 文件

### 解决方案

**使用 Playwright route mock 创建确定性 E2E 测试**——通过 mock API 响应模拟"无数据"、"数据过期"、"非交易日"等场景，不依赖实际环境数据。同时增加缺失的 E2E spec 文件。

---

## 1. 需要修改/创建的文件列表

### 新增的文件

| 文件路径 | 说明 |
|----------|------|
| `web/frontend/e2e/dashboard-nodata.spec.ts` | #6 + #15: 无数据/data目录不存在场景 E2E（mock API） |
| `web/frontend/e2e/dashboard-outdated.spec.ts` | #14: 数据过期警告确定性 E2E（mock API） |
| `web/frontend/e2e/dashboard-cache.spec.ts` | #16: 缓存回退确定性 E2E（mock API） |
| `web/frontend/e2e/dashboard-perf.spec.ts` | #17: 仪表板加载性能 E2E |
| `web/frontend/e2e/dashboard-grid.spec.ts` | #18: 卡片网格布局确定性 E2E（mock API） |
| `web/frontend/e2e/selection-execution.spec.ts` | #25 + #26: spinner/计时器/按钮禁用确定性 E2E（mock API） |
| `web/frontend/e2e/selection-cleanup.spec.ts` | #28: 90天清理 E2E（通过 API 验证） |
| `web/frontend/e2e/selection-trading-day.spec.ts` | #29: 非交易日回退 E2E（mock + API） |

### 可能修改的文件

| 文件路径 | 说明 |
|----------|------|
| `web/frontend/src/components/dashboard/LatestSelectionCard.tsx` | 添加 data-testid（如缺失） |
| `web/frontend/src/components/dashboard/LatestBacktestCard.tsx` | 添加 data-testid（如缺失） |

---

## 2. 具体实现方案

### Phase 1: Feature #6 + #15 — data 目录不存在/无数据场景

#### 2.1.1 分析现有实现

已有实现：
- `dashboard_service.py` 第 161-169 行：`data_root.exists()` 为 False 时返回全空状态
- `DashboardPage.tsx` 第 29-32 行：`hasNoData` 判断已实现
- `EmptyDataGuide.tsx`：显示"数据目录未初始化"提示已实现

缺失：**专门的确定性 E2E 测试文件**

#### 2.1.2 新增: `web/frontend/e2e/dashboard-nodata.spec.ts`

使用 Playwright route mock 模拟 `/api/dashboard/overview` 返回全部未同步状态。

关键测试用例：
1. `页面正常加载不报错` — mock 无数据 API 响应，验证页面 200 + dashboard-loaded 出现
2. `仪表板显示"数据目录未初始化"提示` — 验证 empty-data-guide 可见且包含文案
3. `提供同步数据入口按钮` — 验证 empty-data-guide 内有"同步数据"按钮
4. `无数据时不显示数据状态卡片` — 验证 data-status-card 不可见
5. `无数据时选股摘要不显示` — 验证 latest-selection-card 不可见

Mock 数据结构：
```json
{
  "data_status": { "kline": { "synced": false, "count": 0, "latest_date": null }, ... },
  "latest_trading_date": null,
  "strategies": [],
  "enabled_count": 0,
  "total_count": 0,
  "latest_selection": null,
  "latest_backtest": null,
  "data_outdated": false,
  "data_outdated_days": 0
}
```

---

### Phase 2: Feature #14 — 数据过期警告（确定性 E2E）

#### 2.2.1 新增: `web/frontend/e2e/dashboard-outdated.spec.ts`

Mock API 返回 `data_outdated: true, data_outdated_days: 47` 的响应。

关键测试用例：
1. `数据超过 2 个交易日未更新时显示橙色警告` — 验证 data-outdated-alert 可见且包含天数
2. `警告条包含立即同步快捷按钮` — 验证按钮可见、可点击、包含"立即同步"文案

---

### Phase 3: Feature #16 — 缓存回退到实时扫描

#### 2.3.1 新增: `web/frontend/e2e/dashboard-cache.spec.ts`

通过 API 级别验证——不管缓存是否存在，API 都应返回有效的数据状态。

关键测试用例：
1. `API 无论缓存是否存在都正常返回数据状态` — GET /api/dashboard/overview 返回 200，data_status 含全部 6 种类型
2. `data_status 中有 latest_date 字段` — 验证字段结构完整

---

### Phase 4: Feature #17 — 仪表板首页加载 < 3 秒

#### 2.4.1 新增: `web/frontend/e2e/dashboard-perf.spec.ts`

关键测试用例：
1. `仪表板首页加载时间 < 3 秒` — 计时 page.goto + waitForSelector
2. `仪表板 API 响应时间 < 2 秒` — 直接计时 API 调用

---

### Phase 5: Feature #18 — 卡片网格布局

#### 2.5.1 新增: `web/frontend/e2e/dashboard-grid.spec.ts`

使用 mock 确保有数据场景（避免 EmptyDataGuide 遮挡卡片）。

关键测试用例：
1. `数据状态卡片以网格布局排列` — mock 有数据，验证 6 个 data-status-card 出现
2. `卡片之间间距一致` — 验证 Row gutter 生效
3. `卡片有边框或阴影区分` — 验证 box-shadow 不为 none

---

### Phase 6: Feature #25 + #26 — Spinner/计时器 + 按钮禁用

#### 2.6.1 新增: `web/frontend/e2e/selection-execution.spec.ts`

使用 mock 避免真实选股操作。Mock `/api/selection/run` 返回延迟响应模拟加载。

关键测试用例：
1. `选股中显示 spinner 和计时器` — mock 3s 延迟，验证 selection-loading 和 elapsed-timer 可见
2. `选股中按钮禁用，完成后恢复` — mock 2s 延迟，验证按钮状态变化
3. `按钮禁用期间不可重复提交` — 计数 API 调用次数，验证只发送 1 次

---

### Phase 7: Feature #28 — 90 天自动清理

#### 2.7.1 新增: `web/frontend/e2e/selection-cleanup.spec.ts`

后端逻辑已有充分单元测试（test_selection.py 中 5 个测试），E2E 只需 API 级验证。

关键测试用例：
1. `历史记录中无超过 90 天的记录` — GET /api/selection/history 验证日期范围
2. `选股 API 正常工作（清理不影响 API）` — POST 验证不因清理崩溃

---

### Phase 8: Feature #29 — 非交易日回退 + Toast

#### 2.8.1 新增: `web/frontend/e2e/selection-trading-day.spec.ts`

关键测试用例：
1. `后端 API 周六日期自动回退到周五` — POST 周六日期，验证 date_adjusted 字段
2. `非交易日选股显示 Toast 提示` — mock API 返回 date_adjusted=true，验证 Ant message Toast 出现

---

### Phase 9: 前端组件微调

检查并补全以下组件的 `data-testid`：
- `LatestSelectionCard.tsx` → `data-testid="latest-selection-card"`
- `LatestBacktestCard.tsx` → `data-testid="latest-backtest-card"`

---

## 3. TDD 测试策略

### 测试编写顺序

1. **检查并补全前端组件 data-testid**（如需要）
2. **创建所有 8 个 E2E spec 文件**
3. **前端构建验证**: `cd web/frontend && pnpm build`
4. **逐个运行 E2E 测试**，验证通过/修复
5. **全量回归测试**: 后端单元测试 + 全部 E2E 测试

### 测试覆盖汇总

| 功能 | 新增 E2E 测试 | 已有测试 |
|------|--------------|---------|
| #6 data 目录不存在 | 3 (dashboard-nodata) | 后端单元测试 |
| #14 数据过期警告 | 2 (dashboard-outdated) | dashboard-ui.spec.ts |
| #15 无数据占位提示 | 2 (dashboard-nodata) | dashboard-ui.spec.ts |
| #16 缓存回退 | 2 (dashboard-cache) | test_dashboard.py |
| #17 加载性能 | 2 (dashboard-perf) | dashboard-ui.spec.ts |
| #18 卡片网格 | 3 (dashboard-grid) | dashboard-ui.spec.ts |
| #25 spinner/计时器 | 1 (selection-execution) | selection-run.spec.ts |
| #26 按钮禁用 | 2 (selection-execution) | selection-run.spec.ts |
| #28 90天清理 | 2 (selection-cleanup) | test_selection.py |
| #29 非交易日回退 | 2 (selection-trading-day) | test_selection.py |
| **合计** | **21** | 丰富 |

---

## 4. 编码规范检查清单

### Playwright E2E 测试
- [ ] 每个 spec 文件有清晰的 `test.describe` 分组，feature ID 注释
- [ ] 使用 `data-testid` 定位器而非 CSS 选择器
- [ ] mock API 使用 `page.route()` 模拟响应
- [ ] 断言使用 `await expect(...).toBeVisible()` 等异步模式
- [ ] 不依赖实际环境数据（通过 mock 确保确定性）

### TypeScript/React 前端（如需修改）
- [ ] 组件有 `data-testid` 属性
- [ ] 中文 UI 文案

### 项目约定 (CLAUDE.md)
- [ ] pnpm 管理 Node 依赖
- [ ] 修改交互细节后有 E2E 测试验证行为

---

## 5. 回归风险评估

### 可能受影响的已有功能

| 功能 | 风险等级 | 说明 |
|------|---------|------|
| 已通过的 23 个功能 | **无** | 只新增 E2E spec 文件，不修改已有代码逻辑 |
| 前端组件 | **极低** | 最多只添加 data-testid 属性，不改逻辑 |
| Playwright 配置 | **低** | 新 spec 文件自动被 default project 捕获 |

### 需要回归验证的测试

1. `uv run pytest tests/ -v` — 141 个核心模块单元测试
2. `uv run pytest web/backend/tests/ -v` — 63 个后端单元测试
3. `cd web/frontend && pnpm build` — 前端构建
4. 全量 E2E: `cd web/frontend && pnpm exec playwright test`

### 特殊注意

- `selection-execution.spec.ts` 使用 mock API 延迟响应，不应被 `selection-run` project 捕获
- `selection-cleanup.spec.ts` 中有真实 API 调用需要设置足够长的超时
- `selection-trading-day.spec.ts` 混合使用 mock 和真实 API 调用

---

## 6. 技术决策

1. **使用 Playwright route mock**：核心决策。通过 mock API 响应创建确定性测试场景，不依赖实际环境数据状态。

2. **新增独立 spec 文件而非修改现有的**：保持现有 E2E 测试不变（它们作为真实环境集成测试仍有价值），新增 mock 版本确保确定性覆盖。

3. **#28 和 #29 使用混合策略**：后端逻辑已有充分单元测试，E2E 层面使用 API 级别验证 + mock 前端交互验证。

4. **不修改 playwright.config.ts**：所有新增 spec 文件名不匹配 `selection-run.spec.ts`，自动由 default project 处理。

5. **组件 data-testid 补全**：如 LatestSelectionCard 和 LatestBacktestCard 缺少 data-testid，需添加。

---

## 7. Implementer 注意事项

1. **先检查前端组件 data-testid**：在写 E2E 测试前，先确认以下组件有正确的 data-testid:
   - `LatestSelectionCard.tsx` → `data-testid="latest-selection-card"`
   - `LatestBacktestCard.tsx` → `data-testid="latest-backtest-card"`
   - `DataStatusCards.tsx` → 已有 `data-testid="data-status-card"` ✓
   - `EmptyDataGuide.tsx` → 已有 `data-testid="empty-data-guide"` ✓
   - `DataOutdatedAlert.tsx` → 已有 `data-testid="data-outdated-alert"` ✓

2. **mock 数据结构必须与真实 API 一致**：参考 `web/backend/schemas/dashboard.py` 和 `web/backend/schemas/selection.py` 中的 Pydantic 模型定义。

3. **Ant Design message Toast 定位**：使用 `.ant-message-notice` 或 `.ant-message` 类来定位 Toast 消息。

4. **E2E 超时设置**：
   - `selection-cleanup.spec.ts` 中的真实 API 调用需要 `test.setTimeout(600000)`
   - `selection-trading-day.spec.ts` 中的 API 测试需要 `test.setTimeout(600000)`
   - mock 测试不需要特殊超时

5. **每个 spec 文件独立运行**：确保每个新 spec 文件可以独立运行通过，不依赖其他 spec 的副作用。

6. **DashboardPage 的 hasNoData 逻辑**：当所有 data_status 都是 synced=false 且无 latest_selection 和 latest_backtest 时，显示 EmptyDataGuide 而不是数据卡片。测试需要覆盖这个分支。

7. **selection-execution.spec.ts 中的 mock 延迟**：使用 `await new Promise(resolve => setTimeout(resolve, 3000))` 在 route handler 中引入延迟，确保 spinner 和计时器有足够时间被验证。

8. **少量多次编辑**：新建文件用 Write，已有文件用 Edit 少量修改。
