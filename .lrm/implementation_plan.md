# 实施计划：回测完善 + 策略配置页面 + 后端集成测试

## 目标功能

| ID | 模块 | 描述 | 依赖 | 状态 |
|----|------|------|------|------|
| #48 | backtest | 高级参数折叠面板展示所选策略的参数 schema | [44] ✓ | ready |
| #51 | backtest | 回测执行期间 spinner + 已耗时计时器，按钮禁用 | [50] ✓ | ready |
| #53 | backtest | 回测完成后结果自动保存到 output/backtest/ 并展示 | [50] ✓ | ready |
| #54 | backtest | 策略参数临时覆盖通过 strategy_params 传递 | [48, 49] ✓→48 本批 | 本批解锁 |
| #75 | strategy-config | 策略配置页面以卡片形式展示，含启用/禁用开关 | [74] ✓ | ready |
| #76 | strategy-config | GET /api/strategies/{name}/schema 返回参数 schema | [74] ✓ | ready |
| #94 | backend-test | 仪表板 API 集成测试 | [10] ✓ | ready |
| #95 | backend-test | 选股 API 集成测试 | [24] ✓ | ready |
| #96 | backend-test | 回测 API 集成测试 | [49] ✓ | ready |
| #97 | backend-test | 策略 API 集成测试 | [74] ✓ | ready |
| #98 | backend-test | 数据管理 API 集成测试 | [82] ✓ | ready |

**共 11 个功能**，完成后解锁：
- #54 需要 #48，本批完成后 #54 立即解锁
- #56-61 回测历史模块（依赖 #53）
- #77-81 策略配置 UI 交互（依赖 #75, #76）
- 集成测试提升后端测试覆盖率，增强回归保障

---

## 实施步骤

### Step 1: 后端 — 策略参数 Schema API (#76)

**文件**：
- 修改 `web/backend/routers/strategy.py` — 新增 GET /api/strategies/{name}/schema
- 修改 `web/backend/schemas/strategy.py` — 新增 StrategyParamSchema, StrategySchemaResponse
- 修改 `web/backend/services/strategy_service.py` — 新增 get_strategy_schema()

**新增 Schema**：
```python
# web/backend/schemas/strategy.py — 新增
class StrategyParamSchema(BaseModel):
    """单个策略参数的 schema 定义。"""
    name: str                           # 参数名
    type: str                           # "float" | "int" | "bool"
    default: Any                        # 当前默认值
    description: str = ""               # 参数描述
    min: float | None = None            # 最小值（仅数值类型）
    max: float | None = None            # 最大值（仅数值类型）
    step: float | None = None           # 步进值（仅数值类型）

class StrategySchemaResponse(BaseModel):
    """GET /api/strategies/{name}/schema 响应。"""
    name: str
    description: str
    params: list[StrategyParamSchema]
```

**策略参数 Schema 推断逻辑**：
```python
# web/backend/services/strategy_service.py
def get_strategy_schema(name: str) -> StrategySchemaResponse:
    """根据策略名称返回参数 schema。

    从 configs/strategies.json 读取参数，
    根据参数值类型推断 schema：
    - int 值 → type="int", step=1
    - float 值 → type="float", step=0.01 或 0.1
    - bool 值 → type="bool"
    - dict 值 → 跳过（如 B1_params 嵌套配置）

    Raises:
        NotFoundError: 策略名不存在
    """
```

**路由**：
```python
@router.get("/api/strategies/{name}/schema", response_model=StrategySchemaResponse)
async def get_strategy_schema_api(name: str) -> StrategySchemaResponse:
    """Feature #76: 返回策略参数 schema 定义。"""
```

**单元测试新增**（追加到 `web/backend/tests/test_strategy.py`）：
- `test_schema_returns_200` — 已知策略返回 200
- `test_schema_returns_404_for_unknown` — 未知策略返回 404
- `test_schema_contains_params` — 返回包含参数列表
- `test_schema_param_types_correct` — float/int/bool 类型推断正确
- `test_schema_bbi_kdj_has_j_threshold` — bbi_kdj 包含 j_threshold 参数

---

### Step 2: 后端 — 回测结果保存 (#53)

**文件**：
- 修改 `web/backend/services/backtest_service.py` — 回测完成后保存结果到 output/backtest/
- 修改 `web/backend/schemas/backtest.py` — BacktestStatusEvent 新增 result_id 字段

**实现方案**：
```python
# web/backend/services/backtest_service.py — run_backtest_task() 修改
async def run_backtest_task(task_id: str, request: BacktestRunRequest) -> None:
    """在后台运行回测引擎。完成后自动保存结果。"""
    # ... 现有逻辑 ...

    # 回测完成后：
    # 1. 将结果保存到 output/backtest/{strategy}_{start}_{end}.json
    # 2. 记录 result_id（文件名，不含 .json）到 _current_task

def _save_backtest_result(
    request: BacktestRunRequest, result: dict
) -> str:
    """将回测结果保存到 output/backtest/ 目录。

    文件名格式: {strategy}_{start}_{end}.json
    返回 result_id（文件名不含 .json）。
    """
    output_dir = _get_project_root() / "output" / "backtest"
    output_dir.mkdir(parents=True, exist_ok=True)

    result_id = f"{request.strategy}_{request.start_date}_{request.end_date}"
    filepath = output_dir / f"{result_id}.json"

    # 写入包含完整信息的 JSON
    save_data = {
        "result_id": result_id,
        "strategy": request.strategy,
        "period": {"start": request.start_date, "end": request.end_date},
        "params": {
            "initial_capital": request.initial_capital,
            "max_positions": request.max_positions,
            "position_size": request.position_size,
            "holding_days": request.holding_days,
        },
        "strategy_params": request.strategy_params,
        "generated_at": datetime.now().isoformat(),
        **result,
    }
    filepath.write_text(json.dumps(save_data, ensure_ascii=False, indent=2))
    return result_id
```

**BacktestStatusEvent 新增字段**：
```python
class BacktestStatusEvent(BaseModel):
    # ... 现有字段 ...
    result_id: str | None = None  # 结果文件 ID，completed 时有值
```

**单元测试新增**（追加到 `web/backend/tests/test_backtest.py`）：
- `test_completed_task_has_result_id` — 完成后状态事件包含 result_id
- `test_result_file_created` — output/backtest/ 目录生成 JSON 文件
- `test_result_file_name_format` — 文件名格式正确

---

### Step 3: 前端 — 回测高级参数折叠面板 (#48) 和策略参数覆盖 (#54)

**文件**：
- 修改 `web/frontend/src/pages/BacktestPage.tsx` — 添加高级参数折叠面板
- 新建 `web/frontend/src/components/backtest/AdvancedParamsPanel.tsx` — 高级参数面板组件
- 修改 `web/frontend/src/api/backtest.ts` — 新增 fetchStrategySchema()
- 修改 `web/frontend/src/types/backtest.ts` — 新增 StrategyParamSchema, StrategySchemaResponse

**新增 TypeScript 类型**：
```typescript
// web/frontend/src/types/backtest.ts — 新增
export interface StrategyParamSchema {
  name: string
  type: 'float' | 'int' | 'bool'
  default: any
  description: string
  min?: number
  max?: number
  step?: number
}

export interface StrategySchemaResponse {
  name: string
  description: string
  params: StrategyParamSchema[]
}
```

**新增 API 调用**：
```typescript
// web/frontend/src/api/backtest.ts — 新增
export async function fetchStrategySchema(name: string): Promise<StrategySchemaResponse> {
  const response = await fetch(`/api/strategies/${name}/schema`)
  if (!response.ok) throw new Error(`获取策略 schema 失败: ${response.status}`)
  return response.json()
}
```

**AdvancedParamsPanel 组件设计**：
```
AdvancedParamsPanel
├── Collapse（Ant Design 折叠面板）
│   └── Panel "高级参数" (data-testid="advanced-params-panel")
│       ├── Loading Spin（加载 schema 时）
│       └── 参数列表
│           ├── float → InputNumber (data-testid="param-{name}")
│           ├── int → InputNumber (step=1, data-testid="param-{name}")
│           └── bool → Switch (data-testid="param-{name}")
```

**Props**：
```typescript
interface AdvancedParamsPanelProps {
  strategyName: string | undefined
  onChange: (params: Record<string, any>) => void
}
```

**交互流程**：
1. 用户在策略下拉框选择策略后，面板可展开
2. 展开时调用 GET /api/strategies/{name}/schema 获取参数定义
3. 每个参数根据 type 渲染对应控件，默认值来自 schema
4. 用户修改参数后通过 onChange 回调传给 BacktestPage
5. BacktestPage 将修改的参数作为 strategy_params 传给提交接口

**Feature #54 实现**：
- BacktestPage 维护 `strategyParams` state
- 提交时，如果用户修改了任何高级参数，将修改值组装为 `strategy_params` 字段
- 后端 `_execute_backtest_sync` 已经接收 `strategy_params` 并传给引擎
- 不会修改 configs/strategies.json

**data-testid 清单**：
- `advanced-params-panel` — 折叠面板容器
- `advanced-params-header` — 折叠面板标题
- `param-{name}` — 各参数控件（如 `param-j_threshold`）

---

### Step 4: 前端 — 回测 Spinner + 计时器 (#51)

**文件**：
- 修改 `web/frontend/src/pages/BacktestPage.tsx` — 增强任务状态展示

**实现方案**：
当前 BacktestPage 已有 `BacktestProgress` 子组件显示 Alert。需要增强为：

```
BacktestProgress (增强版)
├── running 状态
│   ├── Spin (data-testid="backtest-spinner") — Ant Design Spin 组件
│   ├── 已耗时计时器 (data-testid="backtest-timer") — 格式 "00:12"
│   ├── 进度文字 — status.progress
│   └── 按钮禁用状态（已有 submitting 控制）
├── completed 状态
│   └── 成功 Alert + result_id 链接
└── failed 状态
    └── 失败 Alert + 错误信息
```

**计时器实现**：
```typescript
// 使用 useEffect + setInterval 实现前端计时器
// 不依赖 SSE 的 elapsed_seconds（减少 SSE 更新频率影响）
const [elapsedSeconds, setElapsedSeconds] = useState(0)

useEffect(() => {
  if (!submitting) {
    setElapsedSeconds(0)
    return
  }
  const timer = setInterval(() => {
    setElapsedSeconds(prev => prev + 1)
  }, 1000)
  return () => clearInterval(timer)
}, [submitting])
```

**data-testid 清单**：
- `backtest-spinner` — Spin 加载动画
- `backtest-timer` — 计时器文字
- `backtest-result-link` — 结果链接（#53 完成后跳转用）

---

### Step 5: 前端 — 策略配置页面 (#75)

**文件**：
- 重写 `web/frontend/src/pages/StrategyConfigPage.tsx` — 策略卡片列表
- 新建 `web/frontend/src/components/strategy/StrategyCard.tsx` — 单个策略卡片
- 新建 `web/frontend/src/api/strategy.ts` — 策略配置 API
- 新建 `web/frontend/src/types/strategy.ts` — 策略配置类型

**新增 TypeScript 类型**：
```typescript
// web/frontend/src/types/strategy.ts
export interface StrategyConfigItem {
  name: string
  description: string
  enabled: boolean
  params: Record<string, any>
}
```

**新增 API 调用**：
```typescript
// web/frontend/src/api/strategy.ts
export async function fetchStrategies(): Promise<StrategyConfigItem[]> {
  const response = await fetch('/api/strategies')
  if (!response.ok) throw new Error(`获取策略列表失败: ${response.status}`)
  return response.json()
}
```

**StrategyConfigPage 组件结构**：
```
StrategyConfigPage (data-testid="strategy-config-page")
├── Typography.Title "策略配置"
├── Loading Spin
└── Row/Col 网格
    └── StrategyCard × N (data-testid="strategy-card-{name}")
        ├── Card.Meta: 策略名称 + 描述
        ├── Switch (data-testid="strategy-switch-{name}") — 启用/禁用
        ├── 参数预览 — params 的 key=value 摘要
        └── 当前状态标签: "已启用" 绿色 / "已禁用" 灰色
```

**注意**：#75 只需展示策略卡片和启用/禁用开关的**当前状态**。开关的点击保存功能（PUT /api/strategies/{name}）属于 #78，本批不实现。开关暂时为只读展示（或点击后显示 Toast 提示"保存功能开发中"）。

**data-testid 清单**：
- `strategy-config-page` — 页面容器
- `strategy-card-{name}` — 策略卡片（如 `strategy-card-bbi_kdj`）
- `strategy-switch-{name}` — 启用/禁用开关
- `strategy-enabled-tag-{name}` — 状态标签
- `strategy-params-{name}` — 参数预览区

---

### Step 6: 后端集成测试 (#94, #95, #96, #97, #98)

**文件**：
- 修改 `web/backend/tests/test_dashboard.py` — 补充 #94 集成测试
- 修改 `web/backend/tests/test_selection.py` — 补充 #95 集成测试
- 修改 `web/backend/tests/test_backtest.py` — 补充 #96 集成测试
- 修改 `web/backend/tests/test_strategy.py` — 补充 #97 集成测试
- 修改 `web/backend/tests/test_data.py` — 补充 #98 集成测试

**#94 仪表板 API 集成测试**（`test_dashboard.py`）：
```python
class TestDashboardIntegration:
    """Feature #94: 仪表板 API 集成测试。"""

    @pytest.mark.asyncio
    async def test_overview_returns_200(self, client):
        """GET /api/dashboard/overview 正常响应。"""

    @pytest.mark.asyncio
    async def test_overview_fields_complete(self, client):
        """响应包含 data_status、strategies、latest_selection、latest_backtest。"""

    @pytest.mark.asyncio
    async def test_overview_no_data(self, client, monkeypatch):
        """data/ 目录不存在时返回空状态字段。"""
```

**#95 选股 API 集成测试**（`test_selection.py`）：
```python
class TestSelectionIntegration:
    """Feature #95: 选股 API 集成测试。"""

    @pytest.mark.asyncio
    async def test_run_missing_strategies_422(self, client):
        """POST /api/selection/run 缺少 strategies 返回 422。"""

    @pytest.mark.asyncio
    async def test_run_empty_strategies_422(self, client):
        """空策略列表返回 422。"""

    @pytest.mark.asyncio
    async def test_run_sync_in_progress_409(self, client):
        """同步进行中返回 409。"""

    @pytest.mark.asyncio
    async def test_history_returns_list(self, client):
        """GET /api/selection/history 返回列表。"""
```

**#96 回测 API 集成测试**（`test_backtest.py`）：
```python
class TestBacktestIntegration:
    """Feature #96: 回测 API 集成测试。"""

    @pytest.mark.asyncio
    async def test_submit_returns_task_id(self, client):
        """POST /api/backtest/run 返回 task_id。"""

    @pytest.mark.asyncio
    async def test_status_sse_endpoint(self, client):
        """GET /api/backtest/status/{task_id} 返回 SSE 流。"""

    @pytest.mark.asyncio
    async def test_duplicate_submit_409(self, client, monkeypatch):
        """重复提交返回 409。"""

    @pytest.mark.asyncio
    async def test_result_saved_to_output(self, client, tmp_path, monkeypatch):
        """回测完成后结果保存到 output/backtest/。"""
```

**#97 策略 API 集成测试**（`test_strategy.py`）：
```python
class TestStrategyIntegration:
    """Feature #97: 策略 API 集成测试。"""

    @pytest.mark.asyncio
    async def test_list_returns_all(self, client):
        """GET /api/strategies 返回完整列表。"""

    @pytest.mark.asyncio
    async def test_schema_returns_params(self, client):
        """GET /api/strategies/bbi_kdj/schema 返回参数 schema。"""

    @pytest.mark.asyncio
    async def test_schema_unknown_404(self, client):
        """GET /api/strategies/unknown/schema 返回 404。"""

    @pytest.mark.asyncio
    async def test_schema_param_types(self, client):
        """schema 中参数类型推断正确。"""
```

**#98 数据管理 API 集成测试**（`test_data.py`）：
```python
class TestDataManagementIntegration:
    """Feature #98: 数据管理 API 集成测试。"""

    @pytest.mark.asyncio
    async def test_status_returns_all_types(self, client):
        """GET /api/data/status 返回 6 种数据类型。"""

    @pytest.mark.asyncio
    async def test_sync_status_default(self, client):
        """GET /api/data/sync-status 默认非同步中。"""

    @pytest.mark.asyncio
    async def test_sync_status_when_syncing(self, client):
        """同步标志为 True 时返回同步中。"""
```

---

### Step 7: E2E 测试

**文件**：
- 新建 `web/frontend/e2e/backtest-advanced.spec.ts` — 高级参数面板 E2E
- 新建 `web/frontend/e2e/backtest-execution.spec.ts` — 回测执行 spinner/timer E2E
- 新建 `web/frontend/e2e/backtest-save.spec.ts` — 回测结果保存 E2E
- 新建 `web/frontend/e2e/strategy-config.spec.ts` — 策略配置页面 E2E
- 新建 `web/frontend/e2e/strategy-schema.spec.ts` — 策略 schema API E2E

**backtest-advanced.spec.ts** (#48, #54)：
```typescript
test.describe('Feature #48: 高级参数折叠面板', () => {
  test('选择策略后可展开高级参数面板', async ({ page }) => {
    // 1. 选择 bbi_kdj
    // 2. 点击展开折叠面板
    // 3. 验证 GET /api/strategies/bbi_kdj/schema 被调用
    // 4. 验证参数控件渲染
  })

  test('参数 schema 正确渲染各类型控件', async ({ page }) => {
    // float 参数 → InputNumber
    // int 参数 → InputNumber step=1
    // bool 参数 → Switch
  })

  test('默认值与当前策略配置一致', async ({ page }) => {
    // 验证 j_threshold 默认值 = -5
  })

  test('切换策略时参数面板重新加载', async ({ page }) => {
    // 选择 bbi_kdj → 查看参数 → 切换 peak_kdj → 验证参数变化
  })
})

test.describe('Feature #54: 策略参数临时覆盖', () => {
  test('修改参数后提交请求包含 strategy_params', async ({ page }) => {
    // 1. 选择策略、日期
    // 2. 展开高级参数，修改 j_threshold = -10
    // 3. 拦截 POST /api/backtest/run
    // 4. 验证请求 body 包含 strategy_params.j_threshold = -10
  })

  test('未修改参数时 strategy_params 为 null', async ({ page }) => {
    // 提交时验证 strategy_params = null
  })
})
```

**backtest-execution.spec.ts** (#51)：
```typescript
test.describe('Feature #51: 回测执行 spinner + 计时器', () => {
  test('提交后显示 spinner', async ({ page }) => {
    // Mock 回测 API 使其慢速返回
    // 验证 backtest-spinner 可见
  })

  test('计时器秒数递增', async ({ page }) => {
    // Mock 回测
    // 验证 backtest-timer 文字从 "00:00" 递增
  })

  test('执行期间按钮禁用', async ({ page }) => {
    // 验证 run-backtest-btn 在执行期间 disabled
  })

  test('完成后 spinner 消失', async ({ page }) => {
    // Mock 回测快速完成
    // 验证 spinner 消失
  })
})
```

**backtest-save.spec.ts** (#53)：
```typescript
test.describe('Feature #53: 回测结果保存', () => {
  test('回测完成后 SSE 包含 result_id', async ({ request }) => {
    // 1. 提交回测
    // 2. 等待 SSE completed
    // 3. 验证 result 中有 result_id
  })
})
```

**strategy-config.spec.ts** (#75)：
```typescript
test.describe('Feature #75: 策略配置页面', () => {
  test('页面以卡片形式展示所有策略', async ({ page }) => {
    await page.goto('/strategy-config')
    // 验证策略卡片数量 >= 5
  })

  test('每个卡片包含策略名称和描述', async ({ page }) => {
    await page.goto('/strategy-config')
    // 验证 strategy-card-bbi_kdj 可见
    // 验证包含 "少妇战法" 文字
  })

  test('启用/禁用开关状态正确', async ({ page }) => {
    await page.goto('/strategy-config')
    // bbi_kdj: enabled = true → 开关打开
    // super_b1: enabled = false → 开关关闭
  })

  test('disabled 策略显示禁用标签', async ({ page }) => {
    await page.goto('/strategy-config')
    // super_b1 卡片显示"已禁用"标签
  })
})
```

**strategy-schema.spec.ts** (#76)：
```typescript
test.describe('Feature #76: GET /api/strategies/{name}/schema', () => {
  test('返回 bbi_kdj 参数 schema', async ({ request }) => {
    const resp = await request.get('/api/strategies/bbi_kdj/schema')
    expect(resp.status()).toBe(200)
    const data = await resp.json()
    expect(data.name).toBe('bbi_kdj')
    expect(data.params.length).toBeGreaterThan(0)
  })

  test('每个参数包含 type/default/name', async ({ request }) => {
    const resp = await request.get('/api/strategies/bbi_kdj/schema')
    const data = await resp.json()
    for (const param of data.params) {
      expect(param).toHaveProperty('name')
      expect(param).toHaveProperty('type')
      expect(param).toHaveProperty('default')
    }
  })

  test('float 参数包含 min/max/step', async ({ request }) => {
    const resp = await request.get('/api/strategies/bbi_kdj/schema')
    const data = await resp.json()
    const jThreshold = data.params.find((p: any) => p.name === 'j_threshold')
    expect(jThreshold).toBeDefined()
    expect(jThreshold.type).toBe('float')
  })

  test('未知策略返回 404', async ({ request }) => {
    const resp = await request.get('/api/strategies/nonexistent/schema')
    expect(resp.status()).toBe(404)
  })
})
```

---

## 文件清单

### 新建文件
| 文件 | 用途 |
|------|------|
| `web/frontend/src/components/backtest/AdvancedParamsPanel.tsx` | 高级参数折叠面板组件 |
| `web/frontend/src/components/strategy/StrategyCard.tsx` | 策略卡片组件 |
| `web/frontend/src/api/strategy.ts` | 策略配置 API 调用 |
| `web/frontend/src/types/strategy.ts` | 策略配置 TypeScript 类型 |
| `web/frontend/e2e/backtest-advanced.spec.ts` | 高级参数 E2E 测试 |
| `web/frontend/e2e/backtest-execution.spec.ts` | 回测执行 E2E 测试 |
| `web/frontend/e2e/backtest-save.spec.ts` | 回测结果保存 E2E 测试 |
| `web/frontend/e2e/strategy-config.spec.ts` | 策略配置页面 E2E 测试 |
| `web/frontend/e2e/strategy-schema.spec.ts` | 策略 Schema API E2E 测试 |

### 修改文件
| 文件 | 修改内容 |
|------|----------|
| `web/backend/routers/strategy.py` | 新增 GET /api/strategies/{name}/schema 端点 |
| `web/backend/schemas/strategy.py` | 新增 StrategyParamSchema, StrategySchemaResponse |
| `web/backend/services/strategy_service.py` | 新增 get_strategy_schema() 函数 |
| `web/backend/services/backtest_service.py` | 新增 _save_backtest_result()，修改 run_backtest_task() |
| `web/backend/schemas/backtest.py` | BacktestStatusEvent 新增 result_id 字段 |
| `web/backend/main.py` | 确认已注册新路由（若需要） |
| `web/frontend/src/pages/BacktestPage.tsx` | 添加高级参数面板、增强 spinner/timer |
| `web/frontend/src/pages/StrategyConfigPage.tsx` | 重写为策略卡片列表 |
| `web/frontend/src/api/backtest.ts` | 新增 fetchStrategySchema() |
| `web/frontend/src/types/backtest.ts` | 新增 StrategyParamSchema, StrategySchemaResponse |
| `web/backend/tests/test_dashboard.py` | 补充 #94 集成测试 |
| `web/backend/tests/test_selection.py` | 补充 #95 集成测试 |
| `web/backend/tests/test_backtest.py` | 补充 #96 集成测试 + #53 保存测试 |
| `web/backend/tests/test_strategy.py` | 补充 #97 集成测试 + #76 schema 测试 |
| `web/backend/tests/test_data.py` | 补充 #98 集成测试 |

---

## TDD 测试策略

### 第一层：后端单元测试（先写）
1. `test_strategy.py` — GET /api/strategies/{name}/schema 响应格式、404、类型推断
2. `test_backtest.py` — 结果保存到 output/backtest/、result_id 字段、完成后状态
3. `test_dashboard.py` — #94 集成测试
4. `test_selection.py` — #95 集成测试
5. `test_data.py` — #98 集成测试

### 第二层：E2E 测试（后写）
1. `strategy-schema.spec.ts` — schema API 端到端验证
2. `strategy-config.spec.ts` — 策略配置页面交互
3. `backtest-advanced.spec.ts` — 高级参数面板交互
4. `backtest-execution.spec.ts` — spinner/timer 交互
5. `backtest-save.spec.ts` — 结果保存验证

### 测试运行顺序
```bash
# 1. 后端单元测试
uv run pytest web/backend/tests/ -v

# 2. 核心单元测试（回归）
uv run pytest tests/ -v

# 3. 前端构建
cd web/frontend && pnpm install && pnpm build

# 4. 定向 E2E 测试
cd web/frontend && pnpm exec playwright test e2e/strategy-schema.spec.ts e2e/strategy-config.spec.ts e2e/backtest-advanced.spec.ts e2e/backtest-execution.spec.ts e2e/backtest-save.spec.ts

# 5. 回归 E2E 测试
cd web/frontend && pnpm exec playwright test
```

---

## 编码规范检查清单

- [ ] Python 使用 `from __future__ import annotations`
- [ ] 函数签名有完整类型注解
- [ ] Pydantic 模型字段有默认值或 Field 描述
- [ ] 使用 `logging.getLogger(__name__)` 而非 print
- [ ] 异常使用 `web.backend.exceptions` 中定义的类（NotFoundError 等）
- [ ] 前端组件使用 Ant Design 组件库
- [ ] 所有可交互元素有 `data-testid` 属性
- [ ] TypeScript 类型定义在 `types/` 目录
- [ ] API 调用封装在 `api/` 目录
- [ ] 文件行数 < 400 行（BacktestPage 需拆分 AdvancedParamsPanel 子组件）
- [ ] 修改交互细节后有对应 E2E 测试（CLAUDE.md 约定）
- [ ] Python 包管理使用 uv，Node 包管理使用 pnpm

---

## 技术决策

1. **参数 Schema 推断方式**：从 configs/strategies.json 的参数值类型推断（int→int, float→float, bool→bool），不需要额外的 schema 配置文件。嵌套 dict（如 super_b1 的 B1_params）跳过不展示。

2. **高级参数面板**：使用 Ant Design Collapse 组件，默认收起。只在用户选择策略后加载 schema，减少不必要的 API 调用。

3. **策略参数覆盖（#54）**：前端只传递用户实际修改的参数（与默认值不同的），未修改的不传。这样后端可以区分"用户显式设置"和"使用默认值"。

4. **计时器实现**：前端自行计时（setInterval），不依赖 SSE 的 elapsed_seconds。这样计时更流畅，避免 SSE 1秒轮询的延迟抖动。

5. **策略配置页面开关**：#75 只要求展示开关状态，不要求保存。开关暂设为只读（checked={enabled}），保存功能留给 #78。

6. **结果保存路径**：遵循项目已有的 `output/backtest/{strategy}_{start}_{end}.json` 命名规范（与 `backtest/report.py` 生成的报告保持一致）。

7. **集成测试（#94-98）**：基于已有的测试文件追加测试类，使用相同的 fixture（httpx AsyncClient + ASGITransport），不创建新文件。这保持了测试文件的内聚性。

---

## 回归风险评估

### 可能受影响的已有功能
| 功能 | 风险 | 原因 |
|------|------|------|
| #44-50 (回测核心) | 中 | 修改 BacktestPage.tsx 和 backtest_service.py |
| #74 (策略列表 API) | 低 | 只在 strategy.py 路由新增端点，不修改已有端点 |
| #10-13 (仪表板) | 无 | 不修改仪表板代码 |
| #20-29 (选股模块) | 无 | 不修改选股代码 |
| #34-43 (K线图) | 无 | 不修改 K 线代码 |
| 前端构建 | 低 | 新增组件但不改变构建配置 |

### 需要回归验证的测试
```bash
# 后端全量
uv run pytest tests/ -v
uv run pytest web/backend/tests/ -v

# 关键 E2E 回归（回测相关）
cd web/frontend && pnpm exec playwright test e2e/backtest.spec.ts e2e/backtest-api.spec.ts

# 策略 API 回归
cd web/frontend && pnpm exec playwright test e2e/strategy-api.spec.ts

# 全量 E2E 回归
cd web/frontend && pnpm exec playwright test
```

---

## i18n 说明

项目当前未使用 i18n 框架，所有中文文本直接硬编码。本次实现保持一致：
- 后端错误消息：中文硬编码
- 前端 UI 文本：中文硬编码
- data-testid 属性：英文 kebab-case
