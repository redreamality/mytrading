# 实施计划：选股结果 K 线图展示 (#36, #37, #38, #41, #42, #43)

## 一、功能概述

本轮实现选股结果模块的 K 线图展示功能，完成 selection-result 模块最后 6 个未通过功能。
完成后，选股模块将 100% 通过（22/22 features），项目进度从 40/107 (37.4%) 提升到 46/107 (43.0%)。

### 目标功能

| ID | 描述 | 类型 | 依赖 |
|----|------|------|------|
| #36 | 点击股票展开 K 线详情面板，K 线数据通过 GET /api/kline/{code} 按需加载 | functional | #34 ✓ |
| #37 | K 线图主图显示蜡烛图 + 叠加指标，副图显示对应策略的技术指标 | functional | #36 |
| #38 | K 线图上选股信号位置有红色竖线 + 向上箭头标注 | functional | #37 |
| #41 | K 线数据加载失败时详情面板显示「数据加载失败，点击重试」 | functional | #36 |
| #42 | 股票历史数据不足 60 天时显示实际可用天数的数据 | functional | #36 |
| #43 | K 线图布局：主图区域 + 副图区域，区域间分隔清晰 | style | #37 |

### 前提条件（已满足）

- ✅ #34: 选股结果按策略分组展示 — 已实现 `SelectionResults` 组件
- ✅ #35: 股票信息列表展示（代码、名称、收盘价、涨跌幅） — 表格已实现
- ✅ #39: GET /api/kline/{code} K 线 API — 后端已实现，含技术指标和信号日期
- ✅ #40: 无选股信号提示 — 已实现

## 二、需要修改/创建的文件

### 新建文件

| 文件路径 | 用途 |
|----------|------|
| `web/frontend/src/components/selection/KlineChart.tsx` | ECharts K 线图组件（主图蜡烛图+叠加指标+副图技术指标） |
| `web/frontend/src/components/selection/StockKlinePanel.tsx` | 股票 K 线详情面板（展开/收起，加载状态，错误重试） |
| `web/frontend/src/types/kline.ts` | K 线相关 TypeScript 类型定义 |
| `web/frontend/src/api/kline.ts` | K 线 API 调用函数 |
| `web/frontend/e2e/selection-kline.spec.ts` | K 线展示 E2E 测试 |

### 修改文件

| 文件路径 | 修改内容 |
|----------|----------|
| `web/frontend/src/pages/SelectionPage.tsx` | 在结果表格中添加行点击展开逻辑，传递策略名到面板 |
| `web/frontend/package.json` | 添加 `echarts` 和 `echarts-for-react` 依赖 |

## 三、具体实现方案

### Step 1: 安装 ECharts 依赖

```bash
cd web/frontend && pnpm add echarts echarts-for-react
```

需求规格说明中指定使用 ECharts 5.x（按需引入: candlestick/line/bar），结合 `echarts-for-react` 提供简便的 React 集成。

### Step 2: 创建 TypeScript 类型 (`types/kline.ts`)

```typescript
// 与后端 KlineResponse 对应
export interface KlineBar {
  date: string
  open: number
  high: number
  low: number
  close: number
  volume: number
}

export interface IndicatorSeries {
  name: string
  values: (number | null)[]
}

export interface KlineResponse {
  code: string
  kline_data: KlineBar[]
  indicators: IndicatorSeries[]
  signal_date: string | null
}
```

### Step 3: 创建 K 线 API 调用函数 (`api/kline.ts`)

```typescript
import type { KlineResponse } from '../types/kline'

export async function fetchKline(
  code: string,
  strategy?: string,
  days?: number,
): Promise<KlineResponse> {
  const params = new URLSearchParams()
  if (strategy) params.set('strategy', strategy)
  if (days) params.set('days', String(days))
  const qs = params.toString()
  const url = `/api/kline/${code}${qs ? '?' + qs : ''}`
  const resp = await fetch(url)
  if (!resp.ok) {
    const body = await resp.json().catch(() => ({}))
    throw new Error(body.message || `K 线数据加载失败 (${resp.status})`)
  }
  return resp.json()
}
```

### Step 4: 创建 KlineChart 组件 (`components/selection/KlineChart.tsx`)

**核心功能：**
- 使用 ECharts `candlestick` 系列绘制主图蜡烛图
- 主图叠加指标线（BBI、ZXDQ、ZXDKX 等价格类指标）
- 副图独立 grid 展示振荡类指标（KDJ、DIF）
- 信号日期标注红色竖线 + 向上箭头（markLine + markPoint）

**ECharts 配置架构：**
```
option = {
  tooltip: { trigger: 'axis' },   // hover 查看数值 (#37 Step 4)
  axisPointer: { link: [{xAxisIndex: 'all'}] },  // 主副图 hover 联动
  grid: [
    { /* 主图区域 - 占上方 65% 高度 */ top: '5%', height: '55%' },
    { /* 副图区域 - 占下方 30% 高度 */ top: '68%', height: '25%' },
  ],
  xAxis: [
    { gridIndex: 0, data: dates, show: false },  // 主图隐藏X轴
    { gridIndex: 1, data: dates },                // 副图显示X轴
  ],
  yAxis: [
    { gridIndex: 0, scale: true },   // 主图 Y 轴（价格）
    { gridIndex: 1, scale: true },   // 副图 Y 轴（指标值）
  ],
  series: [
    { type: 'candlestick', xAxisIndex: 0, yAxisIndex: 0, data: ohlc,
      markLine: { /* 信号红色竖线 #38 */ },
      markPoint: { /* 信号向上箭头 #38 */ },
    },
    // 主图叠加指标线 (BBI, ZXDQ, ZXDKX)
    { type: 'line', xAxisIndex: 0, yAxisIndex: 0, name: 'BBI', data: bbi_values },
    // 副图指标线 (K, D, J, DIF)
    { type: 'line', xAxisIndex: 1, yAxisIndex: 1, name: 'K', data: k_values },
    { type: 'line', xAxisIndex: 1, yAxisIndex: 1, name: 'D', data: d_values },
    { type: 'line', xAxisIndex: 1, yAxisIndex: 1, name: 'J', data: j_values },
  ],
  dataZoom: [{ type: 'inside', xAxisIndex: [0, 1] }],  // 缩放
}
```

**指标分类逻辑：**
- **主图叠加指标**（价格相关）：BBI, ZXDQ, ZXDKX — 与蜡烛图同轴
- **副图指标**（振荡器）：K, D, J, DIF — 独立 grid

**信号标注 (#38)：**
```javascript
// 在 candlestick series 中添加 markLine 和 markPoint
markLine: {
  data: signal_date ? [{ xAxis: signalDateStr }] : [],
  lineStyle: { color: 'red', type: 'solid', width: 2 },
  symbol: 'none',
  label: { show: true, formatter: '选股信号', position: 'end' },
},
markPoint: {
  data: signal_date ? [{
    coord: [signalDateStr, signalLowPrice * 0.98],
    symbol: 'arrow',
    symbolSize: 15,
    symbolRotate: 0,
    itemStyle: { color: 'red' },
    label: { show: false },
  }] : [],
}
```

**组件 Props：**
```typescript
interface KlineChartProps {
  data: KlineResponse
  height?: number  // 默认 500px
}
```

**data-testid 规划：**
- `data-testid="kline-chart"` — 图表容器（包含 canvas）
- `data-testid="kline-main-chart"` — 主图区域 div 包裹
- `data-testid="kline-sub-chart"` — 副图区域 div 包裹

### Step 5: 创建 StockKlinePanel 组件 (`components/selection/StockKlinePanel.tsx`)

**核心功能：**
- 接收 `code`, `strategy` props
- 首次展开时调用 `fetchKline(code, strategy, 60)` 加载数据
- 显示加载中 Spin 状态
- 加载失败显示「数据加载失败，点击重试」(#41)
- 成功渲染 KlineChart
- 数据不足 60 天时直接显示实际数据 (#42，API 端已处理)

```typescript
interface StockKlinePanelProps {
  code: string
  strategy: string
  visible: boolean
}

function StockKlinePanel({ code, strategy, visible }: StockKlinePanelProps) {
  const [loading, setLoading] = useState(false)
  const [data, setData] = useState<KlineResponse | null>(null)
  const [error, setError] = useState<string | null>(null)
  const loadedRef = useRef(false)

  const loadData = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const resp = await fetchKline(code, strategy, 60)
      setData(resp)
      loadedRef.current = true
    } catch (err: any) {
      setError(err.message || '数据加载失败')
    } finally {
      setLoading(false)
    }
  }, [code, strategy])

  useEffect(() => {
    if (visible && !loadedRef.current) {
      loadData()
    }
  }, [visible, loadData])

  if (!visible) return null

  // 加载中
  if (loading) {
    return (
      <div data-testid="kline-loading" style={{ textAlign: 'center', padding: 24 }}>
        <Spin tip="K 线数据加载中..." />
      </div>
    )
  }

  // 错误 + 重试 (#41)
  if (error) {
    return (
      <div data-testid="kline-error" style={{ textAlign: 'center', padding: 24 }}>
        <Result
          status="error"
          title="数据加载失败"
          subTitle={error}
          extra={
            <Button data-testid="kline-retry-button" onClick={loadData}>
              点击重试
            </Button>
          }
        />
      </div>
    )
  }

  // 成功渲染
  if (data) {
    return (
      <div data-testid="kline-detail-panel">
        <KlineChart data={data} />
      </div>
    )
  }

  return null
}
```

**data-testid 规划：**
- `data-testid="kline-loading"` — 加载状态
- `data-testid="kline-error"` — 错误状态
- `data-testid="kline-retry-button"` — 重试按钮
- `data-testid="kline-detail-panel"` — 详情面板容器

### Step 6: 修改 SelectionPage.tsx 添加展开逻辑

**修改 `SelectionResults` 子组件：**

在每个策略结果卡片的 Table 中：
1. 添加 `expandable` 配置
2. 行点击时展开/收起 K 线详情面板 (#36)
3. 传递当前策略名给 `StockKlinePanel`

关键代码变更：

```tsx
// 在 SelectionResults 组件内添加状态
const [expandedRows, setExpandedRows] = useState<Record<string, string[]>>({})

const handleRowExpand = (strategy: string, code: string) => {
  setExpandedRows(prev => {
    const current = prev[strategy] || []
    const isExpanded = current.includes(code)
    return {
      ...prev,
      [strategy]: isExpanded
        ? current.filter(c => c !== code)
        : [...current, code],
    }
  })
}

// Table 组件修改
<Table<StockPick>
  columns={stockColumns}
  dataSource={r.stocks}
  rowKey="code"
  pagination={false}
  size="small"
  expandable={{
    expandedRowKeys: expandedRows[r.strategy] || [],
    onExpand: (expanded, record) => handleRowExpand(r.strategy, record.code),
    expandedRowRender: (record) => (
      <StockKlinePanel
        code={record.code}
        strategy={r.strategy}
        visible={true}
      />
    ),
  }}
  onRow={(record) => ({
    onClick: () => handleRowExpand(r.strategy, record.code),
    style: { cursor: 'pointer' },
    'data-testid': `stock-row-${record.code}`,
  })}
/>
```

### Step 7: 创建 E2E 测试 (`e2e/selection-kline.spec.ts`)

**测试策略：**
- 所有 K 线 UI 测试使用 `page.route()` Mock API 返回，不依赖真实数据
- Mock 选股结果 API 返回 + Mock K 线 API 返回
- 先 Mock 后操作页面

**Mock 数据：**

```typescript
// 生成 N 根 Mock K 线数据
function generateMockKline(days: number) {
  const bars = []
  let base = 15.0
  for (let i = 0; i < days; i++) {
    const d = new Date(2026, 0, 2 + i)
    const dateStr = d.toISOString().slice(0, 10)
    const open = base + (Math.random() - 0.5)
    const close = base + (Math.random() - 0.5)
    bars.push({
      date: dateStr,
      open: +open.toFixed(2),
      high: +(Math.max(open, close) + Math.random() * 0.5).toFixed(2),
      low: +(Math.min(open, close) - Math.random() * 0.5).toFixed(2),
      close: +close.toFixed(2),
      volume: Math.floor(100000 + Math.random() * 50000),
    })
    base = close
  }
  return bars
}
```

**测试用例明细：**

| # | 描述 | 覆盖 | 验证方式 |
|---|------|------|----------|
| 1 | 点击股票行展开 K 线面板 | #36 | `kline-detail-panel` 可见 |
| 2 | 展开时发送正确的 K 线 API 请求 | #36 | 拦截 `/api/kline/000001?strategy=bbi_kdj&days=60` |
| 3 | 再次点击收起面板 | #36 | `kline-detail-panel` 不可见 |
| 4 | 图表 canvas 元素渲染成功 | #37 | `canvas` 元素存在且有宽高 |
| 5 | 主图与副图区域垂直分布 | #43 | `kline-main-chart` 和 `kline-sub-chart` 都可见 |
| 6 | API 返回 500 时显示错误信息和重试按钮 | #41 | `kline-error` 可见，`kline-retry-button` 可点击 |
| 7 | 点击重试后重新请求 | #41 | 拦截第二次 API 请求 |
| 8 | 数据不足 60 天时正常渲染 | #42 | Mock 返回 20 根 K 线，canvas 正常渲染 |
| 9 | 信号日期非空时图表包含信号标注 | #38 | `signal_date` 传入 KlineChart，canvas 渲染 |
| 10 | 不同策略请求对应策略参数 | #37 | Mock peak_kdj 策略，验证 API 参数含 strategy=peak_kdj |

## 四、TDD 测试策略

### 测试顺序

1. **先写 E2E 测试** — `selection-kline.spec.ts`，Mock 所有 API
2. **然后实现组件** — 从底层到顶层：
   - `types/kline.ts` → `api/kline.ts`（类型+API层）
   - `KlineChart.tsx`（图表核心）
   - `StockKlinePanel.tsx`（加载/错误/展示状态管理）
   - `SelectionPage.tsx` 修改（表格展开集成）
3. **最后验证所有测试通过**

### 不需要新的后端测试

后端 K 线 API 已在 Iteration 11 中完全测试通过（8 E2E + 12 单元测试），本轮只涉及前端 UI 实现。

## 五、编码规范检查清单

- [ ] 使用 TypeScript 严格模式，所有组件有完整类型标注
- [ ] 遵循现有项目的 Ant Design + React Hooks 模式
- [ ] data-testid 命名遵循 `kebab-case`，与现有测试风格一致
- [ ] ECharts 按需导入，避免打包过大（使用 `echarts/core` + 按需注册组件）
- [ ] 中文 UI 文本与现有页面风格一致
- [ ] 组件文件行数合理（KlineChart 可能到 ~250 行由于图表配置，其余 < 150 行）
- [ ] API 调用遵循现有 `api/` 目录的 fetch 模式
- [ ] E2E 测试 Mock 策略与现有 `selection-result.spec.ts` 一致
- [ ] 修改交互细节后必须有对应 E2E 测试验证行为（CLAUDE.md 要求）

## 六、i18n

项目当前未使用 i18n 框架，所有 UI 文本为硬编码中文。本轮新增文本：
- "K 线数据加载中..."
- "数据加载失败"
- "点击重试"
- "选股信号"

## 七、回归风险评估

### 可能受影响的已有功能

| 功能 | 风险 | 说明 |
|------|------|------|
| #34 选股结果分组展示 | 中 | 修改 `SelectionResults` 组件添加展开逻辑 |
| #35 股票信息表格展示 | 中 | Table 添加 `expandable` 和 `onRow` 配置 |
| #40 无信号提示 | 低 | 不涉及修改该逻辑分支 |
| 前端构建 (build) | 低 | 新增 echarts 依赖，需确认 bundle size 合理 |

### 需要回归验证的测试

1. `e2e/selection-result.spec.ts` — 全部 8 个测试（#34, #35, #40 核心验证）
2. `e2e/selection.spec.ts` — 选股核心流程测试
3. `pnpm build` — 前端构建成功
4. `uv run pytest web/backend/tests/test_kline.py` — K 线 API 后端测试

## 八、技术决策

1. **ECharts 封装方式**：使用 `echarts-for-react` 而非直接操作 DOM
   - 理由：React 生命周期管理更简洁，自动处理 resize 和 dispose
   - 替代方案：直接 `ref + echarts.init()`，但需手动管理生命周期

2. **指标分类策略**：BBI/ZXDQ/ZXDKX 归主图，KDJ/DIF 归副图
   - 理由：价格类指标（BBI 是均线指标，值与价格同量级）适合叠加主图；振荡类指标（KDJ 范围 0-100，DIF 范围小）需要独立坐标轴
   - 这与经典股票分析软件的布局一致

3. **展开方式**：使用 Ant Design Table 的 `expandable` 属性
   - 理由：与现有 Table 组件无缝集成，展开/收起动画原生支持
   - 替代方案：自定义 modal/drawer，但会增加组件复杂度

4. **K 线数据缓存**：不在前端做额外缓存
   - 理由：用户通常只查看几只股票，且数据量小（60 根 K 线 ≈ 5KB），重复加载成本低
   - `StockKlinePanel` 通过 `loadedRef` 避免重复请求同一展开项

5. **Canvas 测试策略**：E2E 测试主要验证组件渲染和 API 调用，不深度测试 canvas 像素
   - 理由：ECharts canvas 内容测试不稳定且脆弱，通过 data-testid 容器验证渲染即可
