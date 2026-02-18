# 实施计划: Iteration 16 — 回测结果展示 + 策略配置完善

## 概述

**当前进度**: 56/107 (52%)，Iteration 15 代码已实现但 Verifier 尚未标记（预计通过后 73/107）
**本轮目标**: 实现 14 个功能（#62-68 + #75-81），预计完成后达到 87/107 (81%)

**两大模块**：
1. **回测结果展示** (#62-68) — 需要新增后端 API 端点和前端组件，核心是从已保存的 JSON 文件中读取详细回测结果并展示
2. **策略配置完善** (#75-81) — 代码已大部分实现（StrategyConfigPage、StrategyCard、StrategyParamEditor），需要补充表单校验、Toast 提示和任务运行提示，并确保 E2E 覆盖

**前提条件**：#53（回测结果保存）需先被 Verifier 标记通过。#62-68 均依赖 #53。

---

## 目标功能列表

### A. 回测结果展示（7 个，需新增 API + 前端组件 + E2E）

| ID | 描述 | 依赖 | 关键实现点 |
|----|------|------|-----------|
| #62 | 回测结果绩效指标卡片展示 11 个指标 | #53 | 指标卡片组件 + GET /api/backtest/{id}/result API |
| #63 | 权益曲线图交互式展示 | #53 | ECharts 折线图 + 缩放 + hover |
| #64 | 回撤曲线图与权益曲线时间轴对齐 | #63 | 前端计算回撤 + 双图联动 |
| #65 | 月度收益热力图 | #53 | 前端从 trades 计算月度收益 + 热力图 |
| #66 | 交易明细表排序和筛选 | #53 | Ant Design Table + sorter + filter |
| #67 | 无交易时提示 | #62 | 条件渲染 Empty 组件 |
| #68 | 绩效指标卡片网格布局和颜色 | #62 | CSS Grid + 盈利绿/亏损红 |

### B. 策略配置完善（7 个，部分已有代码）

| ID | 描述 | 依赖 | 当前状态 |
|----|------|------|---------|
| #75 | 策略配置页面卡片展示 + 启用/禁用开关 | #74✓ | 已有代码和 E2E，需 Verifier 验证 |
| #76 | GET /api/strategies/{name}/schema | #74✓ | 已有代码和 E2E，需 Verifier 验证 |
| #77 | 策略参数根据 schema 渲染为表单控件 | #76 | 已有 StrategyParamEditor，需 E2E 确认 |
| #78 | PUT /api/strategies/{name} 保存配置 | #75 | 已有代码和 E2E，需 Verifier 验证 |
| #79 | 参数超出 schema 范围时表单校验红色提示 | #77 | **需新增**：InputNumber 校验 + 错误状态 |
| #80 | 保存成功后显示成功 Toast | #78 | 已有 message.success，需 E2E 确认 |
| #81 | 有任务运行时显示提示 | #75, #49✓ | **需新增**：检查回测/选股/同步状态 |

---

## 需要修改/创建的文件列表

### 后端新增/修改

| 文件 | 操作 | 描述 |
|------|------|------|
| `web/backend/routers/backtest.py` | **修改** | 新增 `GET /api/backtest/{result_id}/result` 端点，返回完整回测结果 |
| `web/backend/services/backtest_service.py` | **修改** | 新增 `get_backtest_result(result_id)` 函数，读取并返回完整 JSON |
| `web/backend/schemas/backtest.py` | **修改** | 新增 `BacktestResultDetail` 响应模型 |
| `web/backend/tests/test_backtest.py` | **修改** | 新增 `TestBacktestResultDetail` 测试类 |

### 前端新增

| 文件 | 操作 | 描述 |
|------|------|------|
| `web/frontend/src/pages/BacktestResultPage.tsx` | **新建** | 回测结果详情页（路由 `/backtest/result/:id`） |
| `web/frontend/src/components/backtest/MetricsCards.tsx` | **新建** | 绩效指标卡片组件 (#62, #67, #68) |
| `web/frontend/src/components/backtest/EquityCurveChart.tsx` | **新建** | 权益曲线图 (#63) |
| `web/frontend/src/components/backtest/DrawdownChart.tsx` | **新建** | 回撤曲线图 (#64) |
| `web/frontend/src/components/backtest/MonthlyHeatmap.tsx` | **新建** | 月度收益热力图 (#65) |
| `web/frontend/src/components/backtest/TradeTable.tsx` | **新建** | 交易明细表 (#66) |
| `web/frontend/src/api/backtest.ts` | **修改** | 新增 `fetchBacktestResult(id)` API |
| `web/frontend/src/types/backtest.ts` | **修改** | 新增结果详情类型定义 |

### 前端修改（策略配置）

| 文件 | 操作 | 描述 |
|------|------|------|
| `web/frontend/src/components/strategy/StrategyParamEditor.tsx` | **修改** | #79: 添加参数校验逻辑和红色错误提示 |
| `web/frontend/src/components/strategy/StrategyCard.tsx` | **修改** | #81: 添加任务运行时提示 |
| `web/frontend/src/App.tsx` | **修改** | 新增 `/backtest/result/:id` 路由 |

### E2E 测试新增/修改

| 文件 | 操作 | 覆盖功能 |
|------|------|----------|
| `web/frontend/e2e/backtest-result.spec.ts` | **新建** | #62-68: 回测结果展示全部功能 |
| `web/frontend/e2e/strategy-validation.spec.ts` | **新建** | #79: 参数校验红色提示 |
| `web/frontend/e2e/strategy-toast.spec.ts` | **新建** | #80: 保存成功 Toast |
| `web/frontend/e2e/strategy-task-warning.spec.ts` | **新建** | #81: 任务运行时提示 |
| `web/frontend/e2e/strategy-config.spec.ts` | 检查/修复 | #75, #77, #78: 确保现有测试通过 |
| `web/frontend/e2e/strategy-schema.spec.ts` | 检查/修复 | #76: 确保现有测试通过 |

---

## 具体实现方案

### Phase 1: 回测结果详情 API (#62 后端基础)

#### 1.1 数据模型 (`web/backend/schemas/backtest.py`)

新增以下模型：

```python
class BacktestTradeItem(BaseModel):
    """单笔交易记录。"""
    code: str
    buy_date: str
    buy_price: float
    sell_date: str
    sell_price: float
    shares: int
    return_pct: float = Field(alias="return")  # JSON 中 key 为 "return"
    holding_days: int
    exit_reason: str = ""
    strategy_name: str = ""

    class Config:
        populate_by_name = True


class BacktestMetricsDetail(BaseModel):
    """完整的 11 个绩效指标。

    与 BacktestMetrics dataclass 对应：
    total_return, annualized_return, win_rate, max_drawdown,
    sharpe_ratio, total_trades, winning_trades, losing_trades,
    avg_return_per_trade, avg_holding_days, profit_factor
    """
    total_return: float = 0.0
    annualized_return: float = 0.0
    win_rate: float = 0.0
    max_drawdown: float = 0.0
    sharpe_ratio: float = 0.0
    total_trades: int = 0
    winning_trades: int = 0
    losing_trades: int = 0
    avg_return_per_trade: float = 0.0
    avg_holding_days: float = 0.0
    profit_factor: float = 0.0


class BacktestResultDetail(BaseModel):
    """GET /api/backtest/{result_id}/result 响应。

    Feature #62: 完整回测结果包含 metrics + trades + equity_curve。
    """
    result_id: str
    strategy: str
    start_date: str
    end_date: str
    generated_at: str = ""
    metrics: BacktestMetricsDetail
    trades: list[BacktestTradeItem] = []
    equity_curve: list[list] = []  # [[date, value], ...]
    params: dict[str, Any] = {}
```

#### 1.2 服务层 (`web/backend/services/backtest_service.py`)

新增函数：

```python
def get_backtest_result(result_id: str) -> dict[str, Any]:
    """获取回测结果的完整详情。

    Feature #62: 读取 output/backtest/{result_id}.json 完整内容。

    Raises:
        NotFoundError: 文件不存在
    """
    output_dir = _get_project_root() / "output" / "backtest"
    filepath = output_dir / f"{result_id}.json"

    if not filepath.exists():
        raise NotFoundError(message="回测结果不存在", detail=result_id)

    try:
        raw = json.loads(filepath.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise NotFoundError(
            message="回测结果文件已损坏",
            detail=f"{result_id}: {e}",
        )

    return raw
```

#### 1.3 路由 (`web/backend/routers/backtest.py`)

**注意路由注册顺序**。新增端点必须在 `/{result_id}` DELETE 之前但在固定路由之后：

```python
@router.get("/{result_id}/result")
async def get_result_detail(result_id: str) -> dict:
    """Feature #62: 获取回测结果详情。"""
    result = get_backtest_result(result_id)
    return result
```

路由注册顺序应为：
1. `POST /run` (已有)
2. `GET /status/{task_id}` (已有)
3. `GET /history` (已有)
4. `GET /{result_id}/result` (新增)
5. `DELETE /{result_id}` (已有)

### Phase 2: 回测结果前端组件 (#62-68)

#### 2.1 路由注册 (`web/frontend/src/App.tsx`)

新增路由：
```tsx
<Route path="/backtest/result/:id" element={<BacktestResultPage />} />
```

#### 2.2 API 客户端 (`web/frontend/src/api/backtest.ts`)

新增：
```typescript
export interface BacktestTradeItem {
  code: string
  buy_date: string
  buy_price: number
  sell_date: string
  sell_price: number
  shares: number
  return: number
  holding_days: number
  exit_reason: string
  strategy_name: string
}

export interface BacktestMetricsDetail {
  total_return: number
  annualized_return: number
  win_rate: number
  max_drawdown: number
  sharpe_ratio: number
  total_trades: number
  winning_trades: number
  losing_trades: number
  avg_return_per_trade: number
  avg_holding_days: number
  profit_factor: number
}

export interface BacktestResultDetail {
  result_id: string
  strategy: string
  start_date: string
  end_date: string
  generated_at: string
  metrics: BacktestMetricsDetail
  trades: BacktestTradeItem[]
  equity_curve: [string, number][]
  params: Record<string, any>
}

export async function fetchBacktestResult(resultId: string): Promise<BacktestResultDetail> {
  const resp = await fetch(`/api/backtest/${resultId}/result`)
  if (!resp.ok) throw new Error(`获取回测结果失败: ${resp.status}`)
  return resp.json()
}
```

#### 2.3 结果详情页 (`web/frontend/src/pages/BacktestResultPage.tsx`)

**新建**，约 100-150 行：

```typescript
// ABOUTME: 回测结果详情页，展示绩效指标、权益曲线、回撤曲线、月度热力图和交易明细。
// Feature #62-68: 回测结果全部展示功能。

function BacktestResultPage() {
  const { id } = useParams<{ id: string }>()
  // 状态：result, loading, error
  // useEffect 加载回测结果

  // #67: 无交易时显示提示
  if (result && result.trades.length === 0) {
    return <Empty description="回测期间未产生交易" data-testid="no-trades-message" />
  }

  return (
    <div data-testid="backtest-result-page">
      <MetricsCards metrics={result.metrics} />
      <Row gutter={16}>
        <Col span={24}>
          <EquityCurveChart equityCurve={result.equity_curve} />
        </Col>
        <Col span={24}>
          <DrawdownChart equityCurve={result.equity_curve} />
        </Col>
        <Col span={24}>
          <MonthlyHeatmap trades={result.trades} />
        </Col>
        <Col span={24}>
          <TradeTable trades={result.trades} />
        </Col>
      </Row>
    </div>
  )
}
```

#### 2.4 绩效指标卡片 (`MetricsCards.tsx`)

**新建**，约 120-150 行：

```typescript
// ABOUTME: 回测绩效指标卡片组件，以网格布局展示 11 个指标。
// Feature #62: 展示 11 个指标。
// Feature #68: 网格布局，盈利绿色/亏损红色。

// 指标配置：
const METRIC_CONFIGS = [
  { key: 'total_return', label: '总收益率', format: 'pct', colored: true },
  { key: 'annualized_return', label: '年化收益率', format: 'pct', colored: true },
  { key: 'win_rate', label: '胜率', format: 'pct', colored: false },
  { key: 'max_drawdown', label: '最大回撤', format: 'pct', colored: true, invertColor: true },
  { key: 'sharpe_ratio', label: '夏普比率', format: 'num', colored: true },
  { key: 'total_trades', label: '总交易次数', format: 'int', colored: false },
  { key: 'winning_trades', label: '盈利交易数', format: 'int', colored: false },
  { key: 'losing_trades', label: '亏损交易数', format: 'int', colored: false },
  { key: 'avg_return_per_trade', label: '平均每笔收益', format: 'pct', colored: true },
  { key: 'avg_holding_days', label: '平均持仓天数', format: 'num', colored: false },
  { key: 'profit_factor', label: '盈亏比', format: 'num', colored: true },
]

// data-testid: "metrics-grid", "metric-card-{key}", "metric-value-{key}"
// 网格: CSS Grid responsive-fit, minmax(180px, 1fr)
// 颜色: colored=true 时正值绿色(#52c41a)、负值红色(#ff4d4f)
//        invertColor=true 时颜色反转（如回撤越大越红）
```

#### 2.5 权益曲线图 (`EquityCurveChart.tsx`)

**新建**，约 80-120 行：

```typescript
// ABOUTME: 权益曲线交互式图表，使用 ECharts。
// Feature #63: 权益曲线支持缩放和 hover 查看日期与净值。

// 使用 echarts-for-react 或直接 echarts
// 图表配置：
// - type: 'line'
// - dataZoom: [{ type: 'inside' }, { type: 'slider' }]  → 缩放
// - tooltip: { trigger: 'axis' }  → hover 查看
// - series data 从 equity_curve: [date, value][] 映射
// data-testid: "equity-curve-chart"
```

**重要技术决策**：使用 ECharts 而非 Chart.js，原因：
1. ECharts 内置 dataZoom 支持缩放
2. 更好的性能处理大数据集（回测可能数百天）
3. 项目已有 K 线图使用类似方案
4. 需要安装: `pnpm add echarts echarts-for-react`

#### 2.6 回撤曲线图 (`DrawdownChart.tsx`)

**新建**，约 80-100 行：

```typescript
// ABOUTME: 回撤曲线图，与权益曲线时间轴对齐。
// Feature #64: 由前端根据 equity_curve 计算回撤。

// 计算逻辑：
// peak = max(equity_curve[0..i])
// drawdown[i] = (peak - equity_curve[i]) / peak
// 图表：area chart, 红色填充
// data-testid: "drawdown-chart"
```

#### 2.7 月度收益热力图 (`MonthlyHeatmap.tsx`)

**新建**，约 100-130 行：

```typescript
// ABOUTME: 月度收益热力图，年份×月份矩阵展示。
// Feature #65: 颜色红亏绿盈。

// 计算逻辑：
// 1. 从 trades 中提取每笔交易的 sell_date 和 return
// 2. 按 YYYY-MM 分组求和
// 3. 构建年份×月份矩阵

// 展示：HTML table (简单) 或 ECharts heatmap
// 推荐使用 HTML table + 内联样式更轻量：
// - 正收益：绿色背景深浅表示大小
// - 负收益：红色背景深浅表示大小
// - 无交易月份：灰色
// data-testid: "monthly-heatmap", "heatmap-cell-{year}-{month}"
```

#### 2.8 交易明细表 (`TradeTable.tsx`)

**新建**，约 100-130 行：

```typescript
// ABOUTME: 交易明细表，支持排序和筛选。
// Feature #66: 按收益率、日期、持仓天数排序，筛选盈利/亏损。

// 使用 Ant Design Table：
// columns: 代码, 买入日期, 买入价, 卖出日期, 卖出价, 收益率, 持仓天数, 退出原因
// sorter: 收益率, 卖出日期(默认), 持仓天数
// filter: 盈利(return > 0) / 亏损(return <= 0) / 全部

// data-testid: "trade-table", "trade-filter-select"
// 收益率列：正值绿色，负值红色
```

### Phase 3: 策略配置完善 (#79, #80, #81)

#### 3.1 参数校验 (#79) — 修改 `StrategyParamEditor.tsx`

在 `ParamControl` 组件中添加校验：

```typescript
// 在 InputNumber 组件中添加：
// - status={isInvalid ? 'error' : undefined}
// - 校验逻辑: value < min || value > max → isInvalid = true
// - 红色错误提示文字: <Typography.Text type="danger">

// 在 ParamControl 组件的 div 外层添加 data-testid="param-field-{name}"
// 错误提示添加 data-testid="param-error-{name}"

// 校验逻辑:
function validateParam(value: any, param: StrategyParamSchema): string | null {
  if (value === null || value === undefined) return null
  if (param.type === 'int' || param.type === 'float') {
    if (param.min !== null && param.min !== undefined && value < param.min) {
      return `不能小于 ${param.min}`
    }
    if (param.max !== null && param.max !== undefined && value > param.max) {
      return `不能大于 ${param.max}`
    }
  }
  return null
}
```

同时在保存按钮上添加逻辑：任何参数校验失败时禁用保存按钮。

#### 3.2 保存成功 Toast (#80)

已有实现（`message.success('参数保存成功')`），需确保 E2E 测试验证 `.ant-message-success` 元素。

#### 3.3 任务运行提示 (#81) — 修改 `StrategyCard.tsx`

```typescript
// 新增 props: isTaskRunning?: boolean
// 在保存按钮旁显示提示：
// {isTaskRunning && (
//   <Typography.Text
//     data-testid="task-running-warning"
//     type="warning"
//     style={{ fontSize: 12, marginLeft: 8 }}
//   >
//     配置修改不影响正在执行的任务
//   </Typography.Text>
// )}
```

在 `StrategyConfigPage.tsx` 中，检查回测/选股/同步状态：

```typescript
// 通过 GET /api/data/sync-status、检查回测状态来判断
const [isTaskRunning, setIsTaskRunning] = useState(false)

useEffect(() => {
  fetchSyncStatus().then(s => setIsTaskRunning(s.is_syncing))
}, [])
```

### Phase 4: E2E 测试

#### 4.1 `backtest-result.spec.ts` (#62-68)

```typescript
// 测试策略：使用 page.route 拦截 API 返回 mock 数据

test.describe('Feature #62: 绩效指标卡片', () => {
  test('展示 11 个指标', async ({ page }) => {
    // Mock API 返回有 11 个指标的结果
    // 导航到 /backtest/result/mock_id
    // 验证 11 个 metric-card-* 存在
  })
})

test.describe('Feature #63: 权益曲线图', () => {
  test('图表可见且支持交互', async ({ page }) => {
    // 验证 [data-testid="equity-curve-chart"] 包含 canvas/svg
  })
})

test.describe('Feature #64: 回撤曲线图', () => {
  test('回撤图与权益曲线同在页面', async ({ page }) => {
    // 验证 [data-testid="drawdown-chart"] 可见
  })
})

test.describe('Feature #65: 月度收益热力图', () => {
  test('热力图以年份×月份矩阵展示', async ({ page }) => {
    // 验证 [data-testid="monthly-heatmap"] 可见
    // 验证存在至少一个 heatmap-cell
  })
})

test.describe('Feature #66: 交易明细表', () => {
  test('表格可见且有排序按钮', async ({ page }) => {
    // 验证 [data-testid="trade-table"] 可见
    // 验证表头有排序图标
  })
  test('筛选盈利/亏损', async ({ page }) => {
    // 验证 [data-testid="trade-filter-select"] 可见
  })
})

test.describe('Feature #67: 无交易提示', () => {
  test('trades 为空时显示提示', async ({ page }) => {
    // Mock 空 trades
    // 验证 [data-testid="no-trades-message"] 包含"回测期间未产生交易"
  })
})

test.describe('Feature #68: 指标卡片网格布局和颜色', () => {
  test('指标卡片以网格排列', async ({ page }) => {
    // 验证 [data-testid="metrics-grid"] 存在
    // 验证 display: grid
  })
  test('盈利指标绿色，亏损指标红色', async ({ page }) => {
    // Mock 正收益数据
    // 验证 total_return 卡片文字颜色为绿色
  })
})
```

#### 4.2 `strategy-validation.spec.ts` (#79)

```typescript
test.describe('Feature #79: 参数校验', () => {
  test('超出 min 范围时显示红色错误', async ({ page }) => {
    // 打开策略编辑 → 输入超小值 → 验证错误提示
  })
  test('超出 max 范围时显示红色错误', async ({ page }) => {
    // 打开策略编辑 → 输入超大值 → 验证错误提示
  })
  test('参数校验失败时保存按钮禁用', async ({ page }) => {
    // 输入无效值 → 验证保存按钮 disabled
  })
})
```

#### 4.3 `strategy-toast.spec.ts` (#80)

```typescript
test.describe('Feature #80: 保存成功 Toast', () => {
  test('保存参数后显示成功提示', async ({ page }) => {
    // Mock PUT API → 修改参数 → 点击保存 → 验证 .ant-message-success
  })
})
```

#### 4.4 `strategy-task-warning.spec.ts` (#81)

```typescript
test.describe('Feature #81: 任务运行提示', () => {
  test('同步中时显示提示', async ({ page }) => {
    // Mock sync-status 返回 is_syncing: true
    // 导航到策略配置页
    // 验证 [data-testid="task-running-warning"] 可见
    // 验证包含"配置修改不影响正在执行的任务"
  })
  test('无任务时不显示提示', async ({ page }) => {
    // Mock sync-status 返回 is_syncing: false
    // 验证 [data-testid="task-running-warning"] 不存在
  })
})
```

---

## TDD 测试策略

### 执行顺序

1. **安装前端依赖** — `pnpm add echarts echarts-for-react`
2. **写后端测试** — test_backtest.py 新增 TestBacktestResultDetail
3. **实现后端 API** — router + service + schema
4. **运行后端测试** — `uv run pytest web/backend/tests/ -v`
5. **写前端组件** — MetricsCards → EquityCurveChart → DrawdownChart → MonthlyHeatmap → TradeTable → BacktestResultPage
6. **修改策略配置组件** — 参数校验 + 任务运行提示
7. **构建前端** — `cd web/frontend && pnpm install && pnpm build`
8. **写 E2E 测试** — backtest-result.spec.ts + strategy-*.spec.ts
9. **运行定向 E2E** — 验证新增功能
10. **全量回归** — 所有 E2E

### 测试命令

```bash
# 后端测试
uv run pytest web/backend/tests/ -v

# 核心测试（回归）
uv run pytest tests/ -v

# 前端构建
cd web/frontend && pnpm install && pnpm build

# 定向 E2E（本轮新增）
cd web/frontend && pnpm exec playwright test backtest-result.spec.ts strategy-validation.spec.ts strategy-toast.spec.ts strategy-task-warning.spec.ts

# 全量 E2E 回归
cd web/frontend && pnpm exec playwright test
```

---

## 编码规范检查清单

- [ ] Python 文件使用 `from __future__ import annotations`
- [ ] 函数签名有完整类型标注和 docstring
- [ ] Pydantic 模型有 docstring + Attributes 描述
- [ ] TypeScript 接口有 JSDoc 注释
- [ ] 前端组件文件顶部有 ABOUTME 注释
- [ ] 新功能对应的 Feature # 在代码注释中标注
- [ ] 所有交互元素有 `data-testid` 属性
- [ ] 文件行数合理（新组件各 80-150 行，BacktestResultPage 不超过 150 行）
- [ ] 命名规范：Python snake_case / TypeScript camelCase/PascalCase
- [ ] 使用 `web.backend.exceptions` 中的异常类（NotFoundError）
- [ ] logging.getLogger(__name__) 而非 print
- [ ] 前端交互变更有对应 E2E 测试（CLAUDE.md 约定）
- [ ] Python 用 uv，Node 用 pnpm
- [ ] 回测结果页使用 ECharts（与 K 线图技术栈一致）
- [ ] 策略参数校验使用已有 schema 的 min/max 字段

---

## 回归风险评估

### 高风险

1. **`web/backend/routers/backtest.py` 新增路由** — `GET /{result_id}/result` 可能与 `DELETE /{result_id}` 冲突
   - 缓解：`/{result_id}/result` 有额外路径段 `/result`，不会被 DELETE 匹配
   - 回归验证：backtest-api.spec.ts, backtest-history.spec.ts

2. **`web/frontend/src/App.tsx` 路由变更** — 新增 `/backtest/result/:id` 路由
   - 缓解：不影响已有的 `/backtest` 路由（React Router 精确匹配）
   - 回归验证：navigation.spec.ts

### 中风险

3. **StrategyParamEditor.tsx 修改** — 添加校验逻辑可能影响正常保存流程
   - 缓解：校验仅在值超出 min/max 时触发，默认值一定在范围内
   - 回归验证：strategy-config.spec.ts, strategy-schema.spec.ts

4. **StrategyCard.tsx 修改** — 添加任务运行提示
   - 缓解：条件渲染，仅在 isTaskRunning=true 时显示
   - 回归验证：strategy-config.spec.ts

### 低风险

5. **新增前端页面和组件** — 不影响现有页面
6. **安装 echarts 依赖** — 可能增加 bundle 大小（~300KB），但不影响功能
7. **后端 get_backtest_result() 只读** — 不修改文件系统

### 需要回归验证的测试文件

- `web/backend/tests/test_backtest.py` — 全部（回测 API 核心）
- `web/frontend/e2e/backtest.spec.ts` — 回测页面基础
- `web/frontend/e2e/backtest-api.spec.ts` — 回测 API
- `web/frontend/e2e/backtest-history.spec.ts` — 回测历史（新路由可能冲突）
- `web/frontend/e2e/backtest-save.spec.ts` — 结果保存链路
- `web/frontend/e2e/strategy-config.spec.ts` — 策略配置
- `web/frontend/e2e/strategy-schema.spec.ts` — Schema API
- `web/frontend/e2e/navigation.spec.ts` — 导航（路由变更）

---

## 技术决策

1. **ECharts 而非 Chart.js**：ECharts 内置 dataZoom 支持交互式缩放，且项目 K 线图已有类似方案。
2. **回撤前端计算**：不在后端新增回撤曲线字段，直接在前端从 equity_curve 计算，减少 API 变更。
3. **月度热力图用 HTML table**：不引入额外热力图库，用 Ant Design Table + 内联样式实现，保持轻量。
4. **回测结果详情页独立路由**：`/backtest/result/:id` 而非 Modal，便于分享和直接访问。
5. **BacktestHistoryList 跳转链接**：在历史列表的每条记录中添加"查看详情"链接，导航到结果页。
6. **策略配置任务状态检查**：只检查 `is_syncing`，不检查回测任务状态（回测任务是进程内状态，刷新页面后重置）。
7. **策略参数校验**：使用现有 schema 的 `min`/`max` 字段，不引入额外校验库。

---

## 关键 data-testid 汇总

### 回测结果页面
- `data-testid="backtest-result-page"` — 结果页容器
- `data-testid="metrics-grid"` — 指标卡片网格容器
- `data-testid="metric-card-{key}"` — 单个指标卡片（key 如 total_return）
- `data-testid="metric-value-{key}"` — 指标值（用于验证颜色）
- `data-testid="equity-curve-chart"` — 权益曲线图容器
- `data-testid="drawdown-chart"` — 回撤曲线图容器
- `data-testid="monthly-heatmap"` — 月度热力图容器
- `data-testid="heatmap-cell-{year}-{month}"` — 热力图单元格
- `data-testid="trade-table"` — 交易明细表
- `data-testid="trade-filter-select"` — 交易筛选下拉框
- `data-testid="no-trades-message"` — 无交易提示
- `data-testid="result-loading"` — 加载中状态
- `data-testid="result-error"` — 加载错误状态

### 策略配置
- `data-testid="param-error-{name}"` — 参数校验错误提示
- `data-testid="task-running-warning"` — 任务运行时提示文字

### 回测历史（已有，需补充跳转链接）
- `data-testid="view-result-{result_id}"` — 查看详情链接（新增）

---

## 回测结果 JSON 格式参考

`output/backtest/{result_id}.json` 的完整格式（由 `_save_backtest_result` 生成）：

```json
{
  "result_id": "bbi_kdj_2024-01-01_2024-12-31",
  "strategy": "bbi_kdj",
  "period": { "start": "2024-01-01", "end": "2024-12-31" },
  "params": {
    "initial_capital": 100000,
    "max_positions": 5,
    "position_size": 0.2,
    "holding_days": 5
  },
  "strategy_params": null,
  "generated_at": "2025-02-19T12:00:00.000000",
  "metrics": {
    "total_return": 0.15,
    "annualized_return": 0.16,
    "win_rate": 0.55,
    "max_drawdown": 0.12,
    "sharpe_ratio": 1.2,
    "total_trades": 42,
    "winning_trades": 23,
    "losing_trades": 19,
    "avg_return_per_trade": 0.003,
    "avg_holding_days": 4.8,
    "profit_factor": 1.6
  },
  "trades": [
    {
      "code": "000001",
      "buy_date": "2024-01-15",
      "buy_price": 10.5,
      "sell_date": "2024-01-22",
      "sell_price": 11.2,
      "shares": 1000,
      "return": 0.067,
      "holding_days": 5,
      "exit_reason": "time_stop",
      "strategy_name": "bbi_kdj"
    }
  ],
  "equity_curve": [
    ["2024-01-02", 100000.0],
    ["2024-01-03", 100150.0]
  ]
}
```

**注意**：`_save_backtest_result` 使用 `**result` 展开合并，所以如果回测引擎的 `to_dict()` 返回的字典包含 `metrics`、`trades`、`equity_curve` 等键，它们会被直接包含在保存的 JSON 中。需要确认引擎实际输出结构是否包含这些字段，或者是否需要在 `_save_backtest_result` 中手动提取。

根据 `backtest_service.py` 第 159-164 行的代码：
```python
if hasattr(result, "to_dict"):
    return result.to_dict()
```

需要查看 `BacktestResult` 的 `to_dict` 方法。如果不存在，`_save_backtest_result` 会收到原始 dict。如果回测引擎尚未实装（走 ImportError 分支），则返回 mock 数据。前端需要兼容这两种情况。
