# 实施计划: Iteration 18 — 回测结果展示 + 策略配置完整链

## 概述

**当前进度**: 78/107 (73%)
**本轮目标**: 验证通过 14 个功能（#62-68 回测结果 + #75-81 策略配置），预计完成后达到 92/107 (86%)
**核心策略**: 大部分代码和 E2E 测试已在前几轮实现，本轮重点是诊断现有测试、修复代码/测试缺陷、确保 Verifier 能标记通过

**两大模块**:
1. **回测结果展示** (#62-68) — 绩效指标卡片、权益曲线、回撤图、月度热力图、交易明细表、空交易提示、网格布局样式
2. **策略配置完整链** (#75-81) — 卡片展示、schema API、参数渲染、保存更新、参数校验、成功 Toast、任务警告

---

## 目标功能列表

### A. 回测结果展示（7 个功能，#62-68）

| ID | 描述 | 依赖 | 现有代码 | 现有 E2E |
|----|------|------|---------|---------|
| #62 | 回测结果绩效指标卡片展示 11 个指标，与 BacktestMetrics 一致 | #53✓ | MetricsCards.tsx | backtest-result.spec.ts (2 tests) |
| #63 | 权益曲线图交互式展示，支持缩放和 hover 查看日期与净值 | #53✓ | EquityCurveChart.tsx | backtest-result.spec.ts (1 test) |
| #64 | 回撤曲线图与权益曲线时间轴对齐，由前端根据 equity_curve 计算 | #63 | DrawdownChart.tsx | backtest-result.spec.ts (1 test) |
| #65 | 月度收益热力图以年份×月份矩阵展示，颜色红亏绿盈 | #53✓ | MonthlyHeatmap.tsx | backtest-result.spec.ts (1 test) |
| #66 | 交易明细表支持按收益率、日期、持仓天数排序，支持筛选盈利/亏损 | #53✓ | TradeTable.tsx | backtest-result.spec.ts (2 tests) |
| #67 | 回测期间无任何交易时显示「回测期间未产生交易」提示 | #62 | BacktestResultPage.tsx | backtest-result.spec.ts (1 test) |
| #68 | 绩效指标卡片以网格布局排列，盈利指标绿色，亏损指标红色 | #62 | MetricsCards.tsx | backtest-result.spec.ts (2 tests) |

**E2E 测试文件**: `backtest-result.spec.ts`（共 9 个测试）

### B. 策略配置完整链（7 个功能，#75-81）

| ID | 描述 | 依赖 | 现有代码 | 现有 E2E |
|----|------|------|---------|---------|
| #75 | 策略配置页面以卡片形式展示每个策略，含启用/禁用开关 | #74✓ | StrategyConfigPage.tsx + StrategyCard.tsx | strategy-config.spec.ts (5 tests) |
| #76 | GET /api/strategies/{name}/schema 返回策略参数 schema 定义 | #74✓ | strategy_service.get_strategy_schema() | strategy-schema.spec.ts (4 tests) |
| #77 | 策略参数根据 schema 渲染为对应表单控件 | #76 | StrategyParamEditor.tsx | strategy-config.spec.ts (2 tests) |
| #78 | PUT /api/strategies/{name} 保存策略配置，JSON 文件正确更新 | #75 | strategy_service.update_strategy() | strategy-config.spec.ts (2 tests) |
| #79 | 参数输入超出 schema 定义范围时表单即时校验并显示红色错误提示 | #77 | StrategyParamEditor.tsx | strategy-validation.spec.ts (3 tests) |
| #80 | 保存成功后界面显示成功 Toast 提示 | #78 | StrategyCard.tsx | strategy-toast.spec.ts (1 test) |
| #81 | 有任务运行时保存按钮旁显示提示「配置修改不影响正在执行的任务」 | #75, #49✓ | StrategyCard.tsx | strategy-task-warning.spec.ts (2 tests) |

**E2E 测试文件**: `strategy-config.spec.ts` (9), `strategy-schema.spec.ts` (4), `strategy-validation.spec.ts` (3), `strategy-toast.spec.ts` (1), `strategy-task-warning.spec.ts` (2) — 共 19 个测试

---

## 需要修改/创建的文件列表

### 现有前端文件（需审查并可能修复）

| 文件路径 | 功能覆盖 | 审查重点 |
|---------|---------|---------|
| `web/frontend/src/pages/BacktestResultPage.tsx` | #62-68 | 路由参数获取、API 调用、条件渲染（空交易判断）、data-testid |
| `web/frontend/src/components/backtest/MetricsCards.tsx` | #62, #68 | 11 个指标 key 完整性、data-testid="metrics-grid" 和 "metric-card-{key}"、网格布局 CSS、颜色规则（正值绿/负值红） |
| `web/frontend/src/components/backtest/EquityCurveChart.tsx` | #63 | ECharts 配置（缩放/hover/tooltip）、data-testid="equity-curve-chart"、canvas 渲染 |
| `web/frontend/src/components/backtest/DrawdownChart.tsx` | #64 | 前端回撤计算逻辑、data-testid="drawdown-chart"、与权益曲线时间轴对齐 |
| `web/frontend/src/components/backtest/MonthlyHeatmap.tsx` | #65 | 年月矩阵布局、data-testid="monthly-heatmap" 和 "heatmap-cell-{year}-{month}"、颜色规则 |
| `web/frontend/src/components/backtest/TradeTable.tsx` | #66 | Ant Design Table sorter 配置、data-testid="trade-table" 和 "trade-filter-select"、筛选下拉框 |
| `web/frontend/src/pages/StrategyConfigPage.tsx` | #75, #81 | data-testid="strategy-config-page"、卡片网格布局、isTaskRunning 状态传递 |
| `web/frontend/src/components/strategy/StrategyCard.tsx` | #75, #78, #80, #81 | data-testid 命名规范（strategy-card-{name}、strategy-switch-{name} 等）、PUT API 调用、Toast 显示、任务警告 |
| `web/frontend/src/components/strategy/StrategyParamEditor.tsx` | #76, #77, #79 | schema 加载、动态控件渲染（int→InputNumber/bool→Switch）、范围校验（min/max）、data-testid |
| `web/frontend/src/api/backtest.ts` | #62-68 | fetchBacktestResult() 接口路径 |
| `web/frontend/src/api/strategy.ts` | #75-81 | fetchStrategies()、fetchStrategySchema()、updateStrategy() 接口路径 |

### 现有后端文件（需审查并可能修复）

| 文件路径 | 功能覆盖 | 审查重点 |
|---------|---------|---------|
| `web/backend/routers/backtest.py` | #62-68 | GET /api/backtest/{result_id}/result 端点响应格式 |
| `web/backend/services/backtest_service.py` | #62-68 | get_backtest_result() 返回完整的 metrics + trades + equity_curve |
| `web/backend/routers/strategy.py` | #75-81 | GET /api/strategies、GET /api/strategies/{name}/schema、PUT /api/strategies/{name} |
| `web/backend/services/strategy_service.py` | #75-81 | get_all_strategies()、get_strategy_schema()、update_strategy() |
| `web/backend/schemas/strategy.py` | #75-81 | StrategyConfigItem、StrategyParamSchema、StrategyUpdateRequest、StrategySchemaResponse |
| `web/backend/schemas/backtest.py` | #62-68 | BacktestResultDetail、BacktestMetricsDetail |
| `web/backend/tests/test_strategy.py` | #76 | schema API 测试用例是否充分 |
| `web/backend/tests/test_backtest.py` | #62-68 | 结果获取 API 测试用例 |

### E2E 测试文件（需审查并可能修复）

| 文件路径 | 功能覆盖 | 测试数量 | 审查重点 |
|---------|---------|---------|---------|
| `web/frontend/e2e/backtest-result.spec.ts` | #62-68 | 9 tests | Mock API 响应格式与后端一致、data-testid 选择器匹配 |
| `web/frontend/e2e/strategy-config.spec.ts` | #75, #77, #78 | 9 tests | Mock 策略数据、卡片选择器、参数编辑交互 |
| `web/frontend/e2e/strategy-schema.spec.ts` | #76 | 4 tests | Schema API 响应格式（注意第3个测试可能有问题） |
| `web/frontend/e2e/strategy-validation.spec.ts` | #79 | 3 tests | 参数范围校验、错误提示选择器 |
| `web/frontend/e2e/strategy-toast.spec.ts` | #80 | 1 test | 保存成功 Toast 选择器（.ant-message-success） |
| `web/frontend/e2e/strategy-task-warning.spec.ts` | #81 | 2 tests | sync-status API mock、task-running-warning 选择器 |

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
cd web/frontend && pnpm exec playwright test backtest-result.spec.ts --reporter=list
cd web/frontend && pnpm exec playwright test strategy-config.spec.ts --reporter=list
cd web/frontend && pnpm exec playwright test strategy-schema.spec.ts --reporter=list
cd web/frontend && pnpm exec playwright test strategy-validation.spec.ts --reporter=list
cd web/frontend && pnpm exec playwright test strategy-toast.spec.ts --reporter=list
cd web/frontend && pnpm exec playwright test strategy-task-warning.spec.ts --reporter=list
```

根据诊断结果，逐个修复问题。

### Phase 1: 回测结果展示修复 (#62-68)

#### 1.1 Feature #62: 绩效指标卡片展示 11 个指标

**已有代码**: `MetricsCards.tsx` — 接收 `BacktestMetricsDetail`，渲染 11 个指标卡片
**已有测试**: `backtest-result.spec.ts` 2 个测试

**关键检查点**:
- `[data-testid="metrics-grid"]` 容器可见
- `[data-testid="metric-card-{key}"]` 11 个卡片全部可见
- 11 个指标 key: `total_return`, `annualized_return`, `win_rate`, `max_drawdown`, `sharpe_ratio`, `total_trades`, `winning_trades`, `losing_trades`, `avg_return_per_trade`, `avg_holding_days`, `profit_factor`

**常见失败原因**:
1. Mock API 响应的 metrics 字段缺少某些 key
2. MetricsCards 组件未渲染所有指标（条件过滤掉了 0 值的指标）
3. data-testid 命名不一致（下划线 vs 连字符）

**修复策略**:
- 确认 MetricsCards 的 METRIC_CONFIGS 数组包含全部 11 个指标
- 确认 Mock 数据 metrics 对象包含全部 11 个 key
- 确认 data-testid 使用 `metric-card-{key}` 格式（key 用下划线，如 `metric-card-total_return`）

#### 1.2 Feature #63: 权益曲线图交互式展示

**已有代码**: `EquityCurveChart.tsx` — 使用 ECharts 渲染折线图
**已有测试**: `backtest-result.spec.ts` 1 个测试

**关键检查点**:
- `[data-testid="equity-curve-chart"]` 容器可见
- 容器内有 ECharts 的 `canvas` 元素
- ECharts 配置包含 dataZoom（缩放）和 tooltip（hover）

**常见失败原因**:
1. ECharts 在 JSDOM/Playwright 中需要正确的容器尺寸才能渲染 canvas
2. data-testid 属性可能在 ECharts 容器的外层 div 上
3. Mock 数据的 equity_curve 格式不正确（需要 `[[date, value], ...]` 数组）

**修复策略**:
- 确认 EquityCurveChart 的外层容器有 data-testid
- 确认容器有明确的宽高（min-height）
- 确认 Mock 数据 equity_curve 格式为 `[[date_string, number], ...]`

#### 1.3 Feature #64: 回撤曲线图

**已有代码**: `DrawdownChart.tsx` — 前端根据 equity_curve 计算回撤百分比
**已有测试**: `backtest-result.spec.ts` 1 个测试
**依赖**: #63 (权益曲线图)

**关键检查点**:
- `[data-testid="drawdown-chart"]` 容器可见
- 回撤计算逻辑：`drawdown = (value - peak) / peak`
- 回撤曲线颜色为红色

**修复策略**:
- 确认 DrawdownChart 的回撤计算逻辑正确（遍历 equity_curve，维护 peak，计算 drawdown）
- 确认容器有 data-testid 和足够尺寸

#### 1.4 Feature #65: 月度收益热力图

**已有代码**: `MonthlyHeatmap.tsx` — 按年月矩阵展示月度收益
**已有测试**: `backtest-result.spec.ts` 1 个测试

**关键检查点**:
- `[data-testid="monthly-heatmap"]` 容器可见
- `[data-testid="heatmap-cell-{year}-{month}"]` 单元格存在
- 正值绿色（#52c41a 系列），负值红色（#ff4d4f 系列）

**修复策略**:
- 确认 MonthlyHeatmap 的年月矩阵渲染逻辑（从 trades 聚合月度收益）
- 确认单元格 data-testid 格式匹配

#### 1.5 Feature #66: 交易明细表

**已有代码**: `TradeTable.tsx` — Ant Design Table 支持排序和筛选
**已有测试**: `backtest-result.spec.ts` 2 个测试

**关键检查点**:
- `[data-testid="trade-table"]` 表格容器可见
- `[data-testid="trade-filter-select"]` 筛选下拉框可见
- 表格行数与 trades 数量匹配
- 支持按收益率、日期、持仓天数排序

**修复策略**:
- 确认 TradeTable 的 Table columns 配置有 sorter 属性
- 确认筛选下拉框选项（全部/盈利/亏损）
- 确认 data-testid 在正确的 DOM 元素上

#### 1.6 Feature #67: 无交易提示

**已有代码**: `BacktestResultPage.tsx` — 条件渲染 no-trades-message
**已有测试**: `backtest-result.spec.ts` 1 个测试

**关键检查点**:
- Mock API 返回 `trades: []` 且 `metrics.total_trades: 0`
- `[data-testid="no-trades-message"]` 元素可见
- 提示文字包含「回测期间未产生交易」

**修复策略**:
- 确认 BacktestResultPage 的条件渲染逻辑：`result.trades.length === 0` 时显示提示
- 确认 data-testid 属性名称匹配

#### 1.7 Feature #68: 网格布局 + 颜色规则

**已有代码**: `MetricsCards.tsx` — CSS Grid 布局 + 颜色规则
**已有测试**: `backtest-result.spec.ts` 2 个测试

**关键检查点**:
- `[data-testid="metrics-grid"]` 使用 CSS Grid 布局（`display: grid` 或 `display: flex`）
- 正收益率指标值显示绿色 `rgb(82, 196, 26)` (#52c41a)
- 负收益率/回撤指标值显示红色 `rgb(255, 77, 79)` (#ff4d4f)

**修复策略**:
- 确认 MetricsCards 的容器有 CSS Grid 样式
- 确认 `metric-value-{key}` 的 color 样式逻辑（正/负/反转）

### Phase 2: 策略配置完整链修复 (#75-81)

#### 2.1 Feature #75: 策略卡片展示

**已有代码**: `StrategyConfigPage.tsx` + `StrategyCard.tsx`
**已有测试**: `strategy-config.spec.ts` 5 个测试

**关键检查点**:
- `[data-testid="strategy-config-page"]` 页面容器
- `[data-testid="strategy-card-{name}"]` 每个策略一张卡片（如 strategy-card-bbi_kdj）
- `[data-testid="strategy-switch-{name}"]` 启用/禁用开关
- `[data-testid="strategy-enabled-tag-{name}"]` 启用/禁用标签
- `[data-testid="strategy-params-{name}"]` 参数预览区
- 卡片数量 >= 5（至少 5 个策略）

**常见失败原因**:
1. Mock API /api/strategies 返回的策略列表与前端期望不一致
2. strategy-switch 的 aria-checked 属性反映启用状态
3. 禁用策略显示 "已禁用" 标签

**修复策略**:
- 确认 GET /api/strategies 返回完整的策略列表
- 确认 StrategyCard 正确传递 name 到所有 data-testid
- 确认 Switch 组件的 checked 状态与 strategy.enabled 绑定

#### 2.2 Feature #76: Schema API

**已有代码**: `strategy_service.get_strategy_schema()` + `strategy.py` router
**已有测试**: `strategy-schema.spec.ts` 4 个测试

**关键检查点**:
- `GET /api/strategies/{name}/schema` 返回正确的 JSON
- 响应格式：`{name: string, params: [{name, type, default, min?, max?, step?, description?}]}`
- 未知策略返回 404
- `j_threshold` 参数类型为 `int`（非 float）

**已知问题**:
- strategy-schema.spec.ts 第3个测试注释说 "float 参数包含 step"，但实际检查 `type === 'int'`
- 这可能不影响测试通过，但需确认 schema 返回的类型正确

**修复策略**:
- 确认 `get_strategy_schema()` 根据参数值正确推断类型（int/float/bool）
- 确认 j_threshold 的默认值是 int 类型（如 -5 而非 -5.0）

#### 2.3 Feature #77: 参数渲染

**已有代码**: `StrategyParamEditor.tsx`
**已有测试**: `strategy-config.spec.ts` 2 个测试

**关键检查点**:
- 点击 `[data-testid="edit-params-btn-{name}"]` 后展开参数编辑面板
- `[data-testid="param-editor-panel-{name}"]` 面板可见
- `[data-testid="param-editor-{name}"]` 编辑器容器
- `[data-testid="param-input-{paramName}"]` 每个参数有对应的输入控件
- bool 类型渲染为 Switch，int/float 类型渲染为 InputNumber

**修复策略**:
- 确认 StrategyParamEditor 从 schema API 加载参数列表
- 确认每个参数控件有正确的 data-testid
- 确认展开/折叠动画不影响 waitForSelector

#### 2.4 Feature #78: 保存更新

**已有代码**: `StrategyCard.tsx` + `strategy_service.update_strategy()`
**已有测试**: `strategy-config.spec.ts` 2 个测试

**关键检查点**:
- 开关切换触发 `PUT /api/strategies/{name}` 请求
- 请求体包含 `{enabled: boolean}`
- `[data-testid="save-params-{name}"]` 保存按钮
- 无参数变更时保存按钮 disabled

**修复策略**:
- 确认 Switch onChange 调用 updateStrategy API
- 确认保存按钮的 disabled 逻辑（与默认值比较）

#### 2.5 Feature #79: 参数范围校验

**已有代码**: `StrategyParamEditor.tsx` 范围校验逻辑
**已有测试**: `strategy-validation.spec.ts` 3 个测试

**关键检查点**:
- 输入值 < min 时，`[data-testid="param-error-{paramName}"]` 显示 "不能小于 {min}"
- 输入值 > max 时，显示 "不能大于 {max}"
- 校验失败时 `[data-testid="save-params-{name}"]` disabled

**修复策略**:
- 确认 StrategyParamEditor 在 onBlur/onChange 时检查 min/max 范围
- 确认错误提示元素有 `data-testid="param-error-{paramName}"` 且包含中文错误文本
- 确认错误状态下保存按钮被禁用

#### 2.6 Feature #80: 保存成功 Toast

**已有代码**: `StrategyCard.tsx` 使用 antd message.success
**已有测试**: `strategy-toast.spec.ts` 1 个测试

**关键检查点**:
- PUT API 成功后，`.ant-message-success` 元素出现
- Toast 文字包含"保存成功"或类似提示

**修复策略**:
- 确认 updateStrategy 成功后调用 `message.success('保存成功')`
- 确认 E2E 中的 mock PUT 返回 200
- 确认 Ant Design message 组件在页面中正确挂载

#### 2.7 Feature #81: 任务运行警告

**已有代码**: `StrategyCard.tsx` 中 `task-running-warning` 提示
**已有测试**: `strategy-task-warning.spec.ts` 2 个测试

**关键检查点**:
- 当 `GET /api/data/sync-status` 返回 `is_syncing: true` 时，显示警告
- `[data-testid="task-running-warning"]` 元素可见
- 警告文字包含 "配置修改不影响正在执行的任务"
- 当 `is_syncing: false` 时，警告不显示

**修复策略**:
- 确认 StrategyConfigPage 调用 sync-status API 并传递 isTaskRunning 给 StrategyCard
- 确认 StrategyCard 条件渲染 task-running-warning

### Phase 3: 构建和全量回归

```bash
# 1. 前端构建
cd web/frontend && pnpm install && pnpm build

# 2. 后端测试
uv run pytest tests/ -v
uv run pytest web/backend/tests/ -v

# 3. 定向 E2E 测试（本轮目标 - 28 个测试）
cd web/frontend && pnpm exec playwright test \
  backtest-result.spec.ts \
  strategy-config.spec.ts \
  strategy-schema.spec.ts \
  strategy-validation.spec.ts \
  strategy-toast.spec.ts \
  strategy-task-warning.spec.ts

# 4. 全量 E2E 回归
cd web/frontend && pnpm exec playwright test
```

---

## TDD 测试策略

### 执行顺序

1. **诊断阶段**: 运行所有目标 E2E 测试，记录失败列表和具体原因
2. **后端先行**: 确认后端 API 测试全部通过（strategy schema、backtest result）
3. **回测结果优先**: 先修复 #62（指标卡片）→ 验证 #67（空交易）和 #68（布局颜色）→ 修复 #63（权益曲线）→ #64（回撤）→ #65（热力图）→ #66（交易表）
4. **策略配置链**: #75（卡片展示）→ #76（schema）→ #77（参数渲染）→ #78（保存）→ #79（校验）→ #80（Toast）→ #81（任务警告）
5. **补充测试**: 如现有 E2E 不够充分，补充额外测试

### 关键测试依赖链

```
回测结果链:
#62 (指标卡片) → #67 (空交易提示), #68 (布局+颜色)
#63 (权益曲线) → #64 (回撤曲线)

策略配置链:
#75 (卡片展示) → #78 (保存更新) → #80 (Toast)
#76 (schema API) → #77 (参数渲染) → #79 (校验)
#75 + #49✓ → #81 (任务警告)
```

必须按此顺序修复，先修复上游功能再验证下游。

---

## 关键 data-testid 汇总

### 回测结果页 (BacktestResultPage)

| data-testid | 组件 | 功能 |
|-------------|------|------|
| `backtest-result-page` | BacktestResultPage | 页面容器 |
| `result-loading` | BacktestResultPage | 加载状态 |
| `result-error` | BacktestResultPage | 错误状态 |
| `no-trades-message` | BacktestResultPage | 无交易提示 (#67) |
| `metrics-grid` | MetricsCards | 指标网格容器 (#62, #68) |
| `metric-card-{key}` | MetricsCards | 指标卡片 (#62) |
| `metric-value-{key}` | MetricsCards | 指标值 (#68 颜色) |
| `equity-curve-chart` | EquityCurveChart | 权益曲线图 (#63) |
| `drawdown-chart` | DrawdownChart | 回撤曲线图 (#64) |
| `monthly-heatmap` | MonthlyHeatmap | 月度热力图 (#65) |
| `heatmap-cell-{year}-{month}` | MonthlyHeatmap | 热力图单元格 (#65) |
| `trade-table` | TradeTable | 交易明细表 (#66) |
| `trade-filter-select` | TradeTable | 筛选下拉框 (#66) |

### 策略配置页 (StrategyConfigPage)

| data-testid | 组件 | 功能 |
|-------------|------|------|
| `strategy-config-page` | StrategyConfigPage | 页面容器 (#75) |
| `strategy-card-{name}` | StrategyCard | 策略卡片 (#75) |
| `strategy-switch-{name}` | StrategyCard | 启用/禁用开关 (#75) |
| `strategy-enabled-tag-{name}` | StrategyCard | 启用标签 (#75) |
| `strategy-params-{name}` | StrategyCard | 参数预览 (#75) |
| `edit-params-btn-{name}` | StrategyCard | 编辑参数按钮 (#77) |
| `param-editor-panel-{name}` | StrategyCard | 编辑面板容器 (#77) |
| `param-editor-{name}` | StrategyParamEditor | 编辑器容器 (#77) |
| `param-field-{paramName}` | StrategyParamEditor | 参数字段 (#77) |
| `param-input-{paramName}` | StrategyParamEditor | 参数输入控件 (#77) |
| `param-error-{paramName}` | StrategyParamEditor | 校验错误提示 (#79) |
| `save-params-{name}` | StrategyParamEditor | 保存按钮 (#78, #79) |
| `reset-params-{name}` | StrategyParamEditor | 重置按钮 |
| `task-running-warning` | StrategyCard | 任务运行警告 (#81) |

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
- [ ] ECharts 图表组件有明确的容器尺寸（min-height）
- [ ] Ant Design 组件的 data-testid 放在正确的 DOM 层级

---

## 回归风险评估

### 高风险

1. **BacktestResultPage.tsx 修改** — 可能影响已通过的回测页面跳转逻辑
   - 缓解：仅修复 data-testid 和条件渲染 bug
   - 回归验证：backtest-save.spec.ts, backtest-execution.spec.ts

2. **StrategyConfigPage.tsx 修改** — 可能影响导航加载
   - 缓解：主要是 data-testid 和状态传递调整
   - 回归验证：navigation.spec.ts, strategy-api.spec.ts

### 中风险

3. **StrategyCard.tsx 修改** — 可能影响启用/禁用开关
   - 缓解：开关逻辑已验证，仅增加 Toast 和警告
   - 回归验证：strategy-config.spec.ts

4. **MetricsCards.tsx 修改** — 新组件可能影响已有回测结果页面
   - 缓解：组件已实现，仅修复 data-testid
   - 回归验证：backtest-result.spec.ts

### 低风险

5. **E2E 测试修复** — 只改测试文件，不影响应用
6. **ECharts 图表组件** — 独立组件，不影响其他功能

### 需要回归验证的测试文件

**必须通过（已有 passes=true 的功能）**:
- `web/frontend/e2e/backtest.spec.ts` — #44-47, #55
- `web/frontend/e2e/backtest-api.spec.ts` — #49, #50, #52
- `web/frontend/e2e/backtest-advanced.spec.ts` — #48, #54
- `web/frontend/e2e/backtest-execution.spec.ts` — #51
- `web/frontend/e2e/backtest-save.spec.ts` — #53
- `web/frontend/e2e/backtest-history.spec.ts` — #56-61
- `web/frontend/e2e/strategy-api.spec.ts` — #74
- `web/frontend/e2e/dashboard-*.spec.ts` — #10-19 系列
- `web/frontend/e2e/selection*.spec.ts` — #20-33 系列
- `web/frontend/e2e/web-server.spec.ts` — #1-5, #7-9
- `web/frontend/e2e/error-*.spec.ts` — #105-107
- `web/frontend/e2e/kline-api.spec.ts` — #39
- `web/frontend/e2e/selection-kline.spec.ts` — #36-38, #41-43
- `web/frontend/e2e/navigation.spec.ts` — #104
- `web/frontend/e2e/data-management.spec.ts` — #83-86
- `web/frontend/e2e/data-status-api.spec.ts` — #85
- `web/frontend/e2e/selection-full-flow.spec.ts` — #99

---

## 技术决策

1. **诊断优先**: 先运行测试了解失败原因，再有针对性地修复，避免盲目重写
2. **最小改动原则**: 代码已大部分实现，只修复 data-testid 不匹配、逻辑 bug 等小问题
3. **Mock API 一致性**: E2E 测试中 mock 的 API 响应格式必须与后端实际响应一致
4. **ECharts 测试稳定性**: ECharts 在 Playwright 中需要确保容器有足够尺寸，使用 `waitForSelector` 等待 canvas 渲染
5. **schema 类型推断**: `get_strategy_schema()` 根据默认值的 Python 类型推断参数类型（int→int, float→float, bool→bool），需确保 configs/strategies.json 中的默认值类型正确
6. **Ant Design 交互**: Switch 的 data-testid 需放在 Switch 组件上（非容器），InputNumber 的 data-testid 需通过自定义属性传递
