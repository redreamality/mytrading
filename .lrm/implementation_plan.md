# 实施计划：回测模块核心 + 策略配置API + 数据状态API

## 目标功能

| ID | 模块 | 描述 | 依赖 |
|----|------|------|------|
| #44 | backtest | 回测页面策略单选下拉框，列表与 configs/strategies.json 一致 | [1] ✓ |
| #45 | backtest | 回测日期范围选择器限制结束日期 >= 开始日期 | [44] |
| #46 | backtest | 回测参数表单有合理默认值（与 BacktestConfig 一致） | [44] |
| #47 | backtest | 回测参数校验：初始资金 > 0，仓位比例 0~1，持仓天数 >= 1 | [46] |
| #49 | backtest | POST /api/backtest/run 提交回测任务返回 task_id | [1] ✓ |
| #50 | backtest | 通过 SSE GET /api/backtest/status/{task_id} 订阅回测任务状态推送 | [49] |
| #52 | backtest | 同一时间最多 1 个回测任务，重复提交返回 HTTP 409 | [49] |
| #55 | backtest | 数据同步期间回测按钮禁用并显示提示 | [49] |
| #74 | strategy-config | GET /api/strategies 返回所有策略配置，与 configs/strategies.json 一致 | [1] ✓ |
| #82 | data-management | GET /api/data/status 返回各数据类型同步状态 | [1] ✓ |

**共 10 个功能**，解锁后续：
- #48(高级参数), #51(spinner), #53(结果保存), #54(参数覆盖) 的回测前端功能
- #56-61 回测历史模块（全部依赖 #49/#50）
- #62-68 回测结果展示模块
- #75-81 策略配置 UI（全部依赖 #74）
- #83-93 数据管理 UI（全部依赖 #82）

---

## 实施步骤

### Step 1: 后端 — 策略配置 API (#74)

**文件**：
- 新建 `web/backend/routers/strategy.py`
- 新建 `web/backend/schemas/strategy.py`
- 新建 `web/backend/services/strategy_service.py`
- 修改 `web/backend/main.py` — 注册路由

**策略配置 Schema**：
```python
# web/backend/schemas/strategy.py
from pydantic import BaseModel
from typing import Any

class StrategyConfigItem(BaseModel):
    name: str
    description: str
    enabled: bool
    params: dict[str, Any]

class StrategiesListResponse(BaseModel):
    strategies: list[StrategyConfigItem]
```

**策略配置服务**：
```python
# web/backend/services/strategy_service.py
def get_all_strategies() -> list[StrategyConfigItem]:
    """读取 configs/strategies.json 返回所有策略配置。"""
    # 使用 mytrading.config.load_strategies_config() 加载
    # 转换为 StrategyConfigItem 列表返回
```

**路由**：
```python
# web/backend/routers/strategy.py
@router.get("/api/strategies")
async def list_strategies() -> list[StrategyConfigItem]:
    """Feature #74: 返回所有策略配置"""
```

**单元测试**：
- 新建 `web/backend/tests/test_strategy.py`
- 测试：GET /api/strategies 返回正确数量、字段完整性、与文件一致

---

### Step 2: 后端 — 数据状态 API (#82)

**文件**：
- 修改 `web/backend/routers/data.py` — 添加 GET /api/data/status 端点
- 修改 `web/backend/schemas/data.py` — 添加 DataStatusResponse schema
- 修改 `web/backend/services/dashboard_service.py` — 复用已有的 `_read_data_status_cache` 和 `_scan_data_status` 逻辑

**实现方案**：
```python
# web/backend/routers/data.py — 新增端点
@router.get("/api/data/status")
async def get_data_status() -> DataStatusResponse:
    """Feature #82: 返回各数据类型同步状态"""
    # 复用 dashboard_service 中的 _read_data_status_cache
    # 返回 kline/weekly/index/financial/sector/mktcap 的状态
    # 加上 latest_trading_date
```

**Schema**：
```python
# web/backend/schemas/data.py — 新增
class DataStatusItem(BaseModel):
    synced: bool = False
    count: int = 0
    latest_date: str | None = None

class DataStatusResponse(BaseModel):
    kline: DataStatusItem
    weekly: DataStatusItem
    index: DataStatusItem
    financial: DataStatusItem
    sector: DataStatusItem
    mktcap: DataStatusItem
    latest_trading_date: str | None = None
```

**注意**：dashboard_service.py 中已有完整的 `_read_data_status_cache`、`_scan_data_status`、`_get_latest_trading_date` 实现。需要将这些函数提取到一个共享的 `data_status_service.py` 或直接在 data_service.py 中新增公共接口，避免重复代码。推荐在 `dashboard_service.py` 中将 `_read_data_status_cache` 和 `_get_latest_trading_date` 改为公共函数（去掉下划线前缀），供 data router 调用。

**单元测试**：
- 修改 `web/backend/tests/test_data.py` — 添加 GET /api/data/status 的测试
- 测试：响应包含 6 种数据类型、字段完整性、latest_trading_date

---

### Step 3: 后端 — 回测 API (#49, #50, #52, #55)

**文件**：
- 新建 `web/backend/routers/backtest.py`
- 新建 `web/backend/schemas/backtest.py`
- 新建 `web/backend/services/backtest_service.py`
- 修改 `web/backend/main.py` — 注册回测路由

**回测 Schema**：
```python
# web/backend/schemas/backtest.py
from pydantic import BaseModel, Field
from typing import Any

class BacktestRunRequest(BaseModel):
    strategy: str                               # 策略名称
    start_date: str                             # 开始日期 YYYY-MM-DD
    end_date: str                               # 结束日期 YYYY-MM-DD
    initial_capital: float = 100000.0           # 初始资金
    max_positions: int = 5                      # 最大持仓数
    position_size: float = 0.2                  # 单只仓位比例
    holding_days: int = 5                       # 默认持仓天数
    stop_loss: float | None = None              # 止损比例
    take_profit: float | None = None            # 止盈比例
    strategy_params: dict[str, Any] | None = None  # 策略参数覆盖

class BacktestTaskResponse(BaseModel):
    task_id: str
    status: str  # "pending" | "running" | "completed" | "failed"

class BacktestStatusEvent(BaseModel):
    status: str                               # "running" | "completed" | "failed"
    elapsed_seconds: float = 0.0
    progress: str | None = None               # 当前阶段描述
    result: dict[str, Any] | None = None      # 完成时包含回测结果
    error: str | None = None                  # 失败时包含错误信息
```

**回测服务**：
```python
# web/backend/services/backtest_service.py
import asyncio
import uuid
import time
from typing import Any

# 全局任务存储（单任务模型）
_current_task: dict[str, Any] | None = None

async def submit_backtest(request: BacktestRunRequest) -> str:
    """提交回测任务。

    Feature #52: 同一时间最多 1 个回测任务
    Feature #55: 数据同步期间拒绝提交

    Returns: task_id (UUID v4)
    Raises: ConflictError (409) 如果已有任务运行中
    """

async def get_task_status(task_id: str) -> BacktestStatusEvent:
    """获取任务状态。"""

async def run_backtest_task(task_id: str, request: BacktestRunRequest):
    """在后台线程运行回测引擎。

    - 使用 asyncio.to_thread 将 CPU 密集的回测放到线程池
    - 更新任务状态为 running -> completed/failed
    - 回测完成后将结果序列化存入 _current_task
    """
```

**SSE 实现方案**（Feature #50）：
```python
# web/backend/routers/backtest.py
from sse_starlette.sse import EventSourceResponse

@router.get("/api/backtest/status/{task_id}")
async def backtest_status_sse(task_id: str):
    """Feature #50: SSE 推送回测任务状态"""
    async def event_generator():
        while True:
            status = await get_task_status(task_id)
            yield {"event": "status", "data": status.model_dump_json()}
            if status.status in ("completed", "failed"):
                break
            await asyncio.sleep(1)
    return EventSourceResponse(event_generator())
```

**依赖**：需要安装 `sse-starlette` 包：
```bash
uv add sse-starlette  # 在项目根目录，因为 web/backend 是项目的一部分
```

**Feature #52 实现**：
- `backtest_service.py` 中维护全局 `_current_task` 字典
- `submit_backtest()` 检查 `_current_task` 是否存在且状态为 running
- 如果是，抛出 `ConflictError("BACKTEST_RUNNING", "当前有回测任务正在运行")`

**Feature #55 实现**：
- `submit_backtest()` 调用 `data_service.is_syncing()` 检查同步状态
- 如果正在同步，抛出 `ConflictError("DATA_SYNCING", "数据同步中，请等待完成后再提交回测")`

**单元测试**：
- 新建 `web/backend/tests/test_backtest.py`
- 测试：POST 创建任务、GET SSE 状态、409 重复提交、同步中拒绝

---

### Step 4: 前端 — 回测页面表单 (#44, #45, #46, #47, #55)

**文件**：
- 重写 `web/frontend/src/pages/BacktestPage.tsx`
- 新建 `web/frontend/src/api/backtest.ts` — API 调用
- 新建 `web/frontend/src/types/backtest.ts` — TypeScript 类型

**前端 API**：
```typescript
// web/frontend/src/api/backtest.ts
export async function fetchStrategiesConfig(): Promise<StrategyConfigItem[]>
  // GET /api/strategies

export async function submitBacktest(request: BacktestRunRequest): Promise<BacktestTaskResponse>
  // POST /api/backtest/run

export function subscribeBacktestStatus(taskId: string, onEvent: (event: BacktestStatusEvent) => void): EventSource
  // SSE GET /api/backtest/status/{taskId}
```

**TypeScript 类型**：
```typescript
// web/frontend/src/types/backtest.ts
interface StrategyConfigItem {
  name: string
  description: string
  enabled: boolean
  params: Record<string, any>
}

interface BacktestRunRequest {
  strategy: string
  start_date: string
  end_date: string
  initial_capital: number
  max_positions: number
  position_size: number
  holding_days: number
  stop_loss: number | null
  take_profit: number | null
  strategy_params: Record<string, any> | null
}

interface BacktestTaskResponse {
  task_id: string
  status: string
}

interface BacktestStatusEvent {
  status: 'pending' | 'running' | 'completed' | 'failed'
  elapsed_seconds: number
  progress: string | null
  result: any | null
  error: string | null
}
```

**BacktestPage.tsx 实现方案**：

组件结构：
```
BacktestPage
├── 标题区域
├── 策略选择区域 (#44)
│   └── Select（单选下拉框，data-testid="strategy-select"）
├── 日期范围区域 (#45)
│   ├── DatePicker（开始日期，data-testid="start-date"）
│   └── DatePicker（结束日期，data-testid="end-date"）
├── 基础参数区域 (#46, #47)
│   ├── InputNumber（初始资金，data-testid="initial-capital-input"）
│   ├── InputNumber（最大持仓数，data-testid="max-positions-input"）
│   ├── InputNumber（仓位比例，data-testid="position-size-input"）
│   ├── InputNumber（持仓天数，data-testid="holding-days-input"）
│   ├── InputNumber（止损比例，data-testid="stop-loss-input"）
│   └── InputNumber（止盈比例，data-testid="take-profit-input"）
├── 提交按钮 (#55)
│   ├── Button（data-testid="run-backtest-btn"）
│   └── Alert（同步禁用提示，data-testid="sync-disabled-tip"）
└── 校验错误展示 (#47)
    └── 各字段的 Form.Item validateStatus + help
```

默认值（Feature #46 — 与 BacktestConfig 一致）：
- initial_capital: 100000
- max_positions: 5
- position_size: 0.2
- holding_days: 5
- stop_loss: 空（禁用）
- take_profit: 空（禁用）

校验规则（Feature #47）：
- initial_capital > 0 → "初始资金必须大于 0"
- 0 < position_size <= 1 → "仓位比例必须在 0 到 1 之间"
- holding_days >= 1 → "持仓天数必须大于等于 1"
- max_positions >= 1 → "最大持仓数必须大于等于 1"

日期范围限制（Feature #45）：
- 使用 Ant Design DatePicker 的 `disabledDate` prop
- end-date 的 disabledDate 禁用所有早于 start-date 的日期

同步禁用（Feature #55）：
- 页面加载时调用 GET /api/data/sync-status 检查
- syncing=true 时：按钮 disabled，显示提示 Alert

**data-testid 完整清单**：
- `strategy-select` — 策略下拉框
- `start-date` — 开始日期选择器
- `end-date` — 结束日期选择器
- `initial-capital-input` — 初始资金输入
- `max-positions-input` — 最大持仓数输入
- `position-size-input` — 仓位比例输入
- `holding-days-input` — 持仓天数输入
- `stop-loss-input` — 止损比例输入
- `take-profit-input` — 止盈比例输入
- `run-backtest-btn` — 开始回测按钮
- `form-error-initial-capital` — 初始资金校验错误
- `form-error-position-size` — 仓位比例校验错误
- `form-error-holding-days` — 持仓天数校验错误
- `sync-disabled-tip` — 同步禁用提示

---

### Step 5: E2E 测试

**文件**：
- 新建 `web/frontend/e2e/backtest.spec.ts` — 回测页面表单测试
- 新建 `web/frontend/e2e/backtest-api.spec.ts` — 回测 API 测试
- 新建 `web/frontend/e2e/strategy-api.spec.ts` — 策略 API 测试
- 新建 `web/frontend/e2e/data-status-api.spec.ts` — 数据状态 API 测试

**backtest.spec.ts 测试用例**：

```typescript
// Feature #44: 策略单选下拉框
test.describe('Feature #44: 回测页面策略单选下拉框', () => {
  test('策略下拉框包含所有策略', async ({ page, request }) => {
    const apiResp = await request.get('/api/strategies')
    const strategies = await apiResp.json()
    await page.goto('/backtest')
    const select = page.locator('[data-testid="strategy-select"]')
    await expect(select).toBeVisible()
    // 点击展开下拉框，验证选项数量与 API 一致
  })

  test('只能单选一个策略', async ({ page }) => {
    await page.goto('/backtest')
    // 选择一个策略后选择另一个，验证只有后者被选中
  })

  test('策略列表与 configs/strategies.json 一致', async ({ page, request }) => {
    const apiResp = await request.get('/api/strategies')
    const strategies = await apiResp.json()
    await page.goto('/backtest')
    // 逐一验证策略名称
  })
})

// Feature #45: 日期范围校验
test.describe('Feature #45: 回测日期范围选择器', () => {
  test('结束日期不能早于开始日期', async ({ page }) => {
    await page.goto('/backtest')
    // 设置开始日期后，验证结束日期选择器禁用了更早的日期
  })
})

// Feature #46: 默认值
test.describe('Feature #46: 回测参数表单默认值', () => {
  test('初始资金默认 100000', async ({ page }) => {
    await page.goto('/backtest')
    const input = page.locator('[data-testid="initial-capital-input"] input')
    await expect(input).toHaveValue('100000')
  })

  test('最大持仓数默认 5', async ({ page }) => {
    await page.goto('/backtest')
    const input = page.locator('[data-testid="max-positions-input"] input')
    await expect(input).toHaveValue('5')
  })

  test('仓位比例默认 0.2', async ({ page }) => {
    await page.goto('/backtest')
    const input = page.locator('[data-testid="position-size-input"] input')
    await expect(input).toHaveValue('0.2')
  })

  test('持仓天数默认 5', async ({ page }) => {
    await page.goto('/backtest')
    const input = page.locator('[data-testid="holding-days-input"] input')
    await expect(input).toHaveValue('5')
  })
})

// Feature #47: 参数校验
test.describe('Feature #47: 回测参数校验', () => {
  test('初始资金 <= 0 时显示错误', async ({ page }) => {
    await page.goto('/backtest')
    // 清空并输入 0
    // 触发提交
    // 验证 form-error-initial-capital 可见
  })

  test('仓位比例超出范围时显示错误', async ({ page }) => {
    // 类似
  })

  test('持仓天数 < 1 时显示错误', async ({ page }) => {
    // 类似
  })

  test('合法参数不显示错误', async ({ page }) => {
    // 填入合法值，验证无错误
  })
})

// Feature #55: 同步中禁用
test.describe('Feature #55: 数据同步期间回测按钮禁用', () => {
  test('同步中按钮禁用并显示提示', async ({ page }) => {
    await page.route('/api/data/sync-status', route => route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ syncing: true })
    }))
    await page.goto('/backtest')
    await expect(page.locator('[data-testid="run-backtest-btn"]')).toBeDisabled()
    await expect(page.locator('[data-testid="sync-disabled-tip"]')).toBeVisible()
  })

  test('未同步时按钮正常可用', async ({ page }) => {
    await page.goto('/backtest')
    // 选择策略后按钮应可点击
  })
})
```

**backtest-api.spec.ts 测试用例**：

```typescript
// Feature #49: POST /api/backtest/run
test.describe('Feature #49: POST /api/backtest/run', () => {
  test('提交回测任务返回 task_id', async ({ request }) => {
    const resp = await request.post('/api/backtest/run', {
      data: {
        strategy: 'bbi_kdj',
        start_date: '2024-01-01',
        end_date: '2024-06-30'
      }
    })
    expect(resp.status()).toBe(200)
    const body = await resp.json()
    expect(body.task_id).toMatch(/^[0-9a-f-]{36}$/)
    expect(body.status).toBe('pending')
  })

  test('缺少必填参数返回 422', async ({ request }) => {
    const resp = await request.post('/api/backtest/run', {
      data: { strategy: 'bbi_kdj' }
    })
    expect(resp.status()).toBe(422)
  })
})

// Feature #50: SSE 状态推送
test.describe('Feature #50: SSE 回测状态推送', () => {
  test('SSE 端点可连接并返回状态事件', async ({ request }) => {
    // 1. 提交任务
    const submitResp = await request.post('/api/backtest/run', {
      data: {
        strategy: 'bbi_kdj',
        start_date: '2024-01-01',
        end_date: '2024-03-31'
      }
    })
    const { task_id } = await submitResp.json()

    // 2. 通过 GET 请求验证 SSE 端点响应
    const sseResp = await request.get(`/api/backtest/status/${task_id}`)
    expect(sseResp.status()).toBe(200)
    const contentType = sseResp.headers()['content-type']
    expect(contentType).toContain('text/event-stream')
  })
})

// Feature #52: 重复提交 409
test.describe('Feature #52: 重复提交回测返回 409', () => {
  test('同一时间只能有 1 个回测任务', async ({ request }) => {
    // 1. 提交第一个任务
    const resp1 = await request.post('/api/backtest/run', {
      data: {
        strategy: 'bbi_kdj',
        start_date: '2024-01-01',
        end_date: '2024-12-31'
      }
    })
    expect(resp1.status()).toBe(200)

    // 2. 在第一个任务运行中立即提交第二个
    const resp2 = await request.post('/api/backtest/run', {
      data: {
        strategy: 'peak_kdj',
        start_date: '2024-01-01',
        end_date: '2024-12-31'
      }
    })
    expect(resp2.status()).toBe(409)
    const body = await resp2.json()
    expect(body.message).toContain('回测任务正在运行')
  })
})
```

**strategy-api.spec.ts 测试用例**：

```typescript
// Feature #74: GET /api/strategies
test.describe('Feature #74: GET /api/strategies', () => {
  test('返回所有策略配置', async ({ request }) => {
    const resp = await request.get('/api/strategies')
    expect(resp.status()).toBe(200)
    const data = await resp.json()
    expect(data.length).toBeGreaterThanOrEqual(5)
    for (const s of data) {
      expect(s).toHaveProperty('name')
      expect(s).toHaveProperty('enabled')
      expect(s).toHaveProperty('params')
      expect(s).toHaveProperty('description')
    }
  })

  test('每个策略的 params 是对象', async ({ request }) => {
    const resp = await request.get('/api/strategies')
    const data = await resp.json()
    for (const s of data) {
      expect(typeof s.params).toBe('object')
    }
  })

  test('包含已知策略 bbi_kdj', async ({ request }) => {
    const resp = await request.get('/api/strategies')
    const data = await resp.json()
    const bbiKdj = data.find((s: any) => s.name === 'bbi_kdj')
    expect(bbiKdj).toBeDefined()
    expect(bbiKdj.enabled).toBe(true)
    expect(bbiKdj.description).toContain('少妇战法')
  })
})
```

**data-status-api.spec.ts 测试用例**：

```typescript
// Feature #82: GET /api/data/status
test.describe('Feature #82: GET /api/data/status', () => {
  test('返回各数据类型同步状态', async ({ request }) => {
    const resp = await request.get('/api/data/status')
    expect(resp.status()).toBe(200)
    const data = await resp.json()
    for (const key of ['kline', 'weekly', 'index', 'financial', 'sector', 'mktcap']) {
      expect(data).toHaveProperty(key)
      expect(data[key]).toHaveProperty('synced')
      expect(data[key]).toHaveProperty('count')
      expect(data[key]).toHaveProperty('latest_date')
    }
    expect(data).toHaveProperty('latest_trading_date')
  })

  test('每种数据类型的 count 为非负整数', async ({ request }) => {
    const resp = await request.get('/api/data/status')
    const data = await resp.json()
    for (const key of ['kline', 'weekly', 'index', 'financial', 'sector', 'mktcap']) {
      expect(data[key].count).toBeGreaterThanOrEqual(0)
      expect(Number.isInteger(data[key].count)).toBe(true)
    }
  })
})
```

---

## 文件清单

### 新建文件
| 文件 | 用途 |
|------|------|
| `web/backend/routers/strategy.py` | 策略配置路由 |
| `web/backend/routers/backtest.py` | 回测路由 |
| `web/backend/schemas/strategy.py` | 策略配置 Pydantic Schema |
| `web/backend/schemas/backtest.py` | 回测 Pydantic Schema |
| `web/backend/services/strategy_service.py` | 策略配置服务 |
| `web/backend/services/backtest_service.py` | 回测服务（任务管理 + 引擎调用） |
| `web/backend/tests/test_backtest.py` | 回测 API 单元测试 |
| `web/backend/tests/test_strategy.py` | 策略 API 单元测试 |
| `web/frontend/src/api/backtest.ts` | 回测 API 前端调用 |
| `web/frontend/src/types/backtest.ts` | 回测 TypeScript 类型 |
| `web/frontend/e2e/backtest.spec.ts` | 回测页面 E2E 测试 |
| `web/frontend/e2e/backtest-api.spec.ts` | 回测 API E2E 测试 |
| `web/frontend/e2e/strategy-api.spec.ts` | 策略 API E2E 测试 |
| `web/frontend/e2e/data-status-api.spec.ts` | 数据状态 API E2E 测试 |

### 修改文件
| 文件 | 修改内容 |
|------|----------|
| `web/backend/main.py` | 注册 strategy_router 和 backtest_router |
| `web/backend/routers/data.py` | 添加 GET /api/data/status 端点 |
| `web/backend/schemas/data.py` | 添加 DataStatusItem, DataStatusResponse schema |
| `web/backend/services/dashboard_service.py` | 将 `_read_data_status_cache`, `_get_latest_trading_date` 改为公共函数 |
| `web/frontend/src/pages/BacktestPage.tsx` | 完整重写回测页面表单 |
| `pyproject.toml` | 添加 sse-starlette 依赖 |

---

## TDD 测试策略

### 第一层：单元测试（先写）
1. `test_strategy.py` — 验证 GET /api/strategies 响应格式
2. `test_data.py` — 验证 GET /api/data/status 响应格式
3. `test_backtest.py` — 验证 POST /api/backtest/run 创建任务、409 冲突、参数校验

### 第二层：E2E 测试
1. `strategy-api.spec.ts` — API 层功能验证
2. `data-status-api.spec.ts` — API 层功能验证
3. `backtest.spec.ts` — 前端表单交互验证
4. `backtest-api.spec.ts` — 回测 API + SSE 端到端验证

### 测试运行顺序
```bash
# 1. 单元测试
uv run pytest web/backend/tests/test_strategy.py -v
uv run pytest web/backend/tests/test_backtest.py -v
uv run pytest web/backend/tests/test_data.py -v

# 2. 前端构建
cd web/frontend && pnpm install && pnpm build

# 3. E2E 测试
cd web/frontend && pnpm exec playwright test e2e/strategy-api.spec.ts e2e/data-status-api.spec.ts e2e/backtest.spec.ts e2e/backtest-api.spec.ts
```

---

## 编码规范检查清单

- [ ] Python 使用 `from __future__ import annotations`
- [ ] 函数签名有完整类型注解
- [ ] Pydantic 模型字段有默认值或 Field 描述
- [ ] 使用 `logging.getLogger(__name__)` 而非 print
- [ ] 异常使用 `web.backend.exceptions` 中定义的类
- [ ] 前端组件使用 Ant Design 组件库
- [ ] 所有可交互元素有 `data-testid` 属性
- [ ] TypeScript 类型定义在 `types/` 目录
- [ ] API 调用封装在 `api/` 目录
- [ ] 文件行数 < 400 行（大文件拆分为子组件）
- [ ] 修改交互细节后有对应 E2E 测试（CLAUDE.md 约定）

---

## 技术决策

1. **SSE vs WebSocket**：选择 SSE (Server-Sent Events)，因为回测状态推送是单向的（服务器→客户端），SSE 更简单、无需额外协议升级。使用 `sse-starlette` 库实现。

2. **回测任务管理**：进程内全局字典存储当前任务（单任务模型），不使用数据库或消息队列。原因：个人使用场景，同一时间只有一个用户，复杂性不值得。

3. **回测执行线程**：使用 `asyncio.to_thread()` 将 CPU 密集的回测引擎放到线程池执行，不阻塞 FastAPI 事件循环。

4. **策略配置 API 独立路由**：GET /api/strategies 与选股页面的 GET /api/selection/strategies 不同 —— 前者返回完整配置（含 params），后者只返回名称和 enabled 状态。两者共存，各自服务不同页面。

5. **数据状态 API 复用**：GET /api/data/status 复用 dashboard_service.py 中的数据扫描逻辑，提取为共享函数避免代码重复。

---

## 回归风险评估

### 可能受影响的已有功能
| 功能 | 风险 | 原因 |
|------|------|------|
| #1 (Web 服务启动) | 低 | main.py 只新增路由注册 |
| #10 (仪表板 API) | 低 | dashboard_service 逻辑不变，仅提取共享函数 |
| #20-27 (选股模块) | 无 | 不修改选股代码 |
| 前端构建 | 中 | BacktestPage 重写可能影响 bundle |
| E2E 并发 | 中 | 新增回测 API 可能与选股 API 竞争服务器资源 |

### 需要回归验证的测试
```bash
# 后端全量单元测试
uv run pytest tests/ -v
uv run pytest web/backend/tests/ -v

# 关键 E2E 回归
cd web/frontend && pnpm exec playwright test e2e/web-server.spec.ts e2e/dashboard-api.spec.ts e2e/selection.spec.ts
```

---

## i18n 说明

项目当前未使用 i18n 框架，所有中文文本直接硬编码。本次实现保持一致：
- 后端错误消息：中文硬编码
- 前端 UI 文本：中文硬编码
- data-testid 属性：英文 kebab-case
