# 实施计划: Iteration 15 — 回测补全验证 + 回测历史 + 策略配置完善 + 集成测试/E2E

## 概述

**当前进度**: 56/107 (52%)，剩余 51 个功能
**本轮目标**: 实现/验证 17 个功能，预计完成后达到 73/107 (68%)

**关键发现**: 上一轮(Iteration 14)计划的 17 个功能代码已由 Implementer 写入，但 Verifier 尚未运行标记通过。本轮计划分为两部分：
1. **补完上一轮遗留功能的验证** — #48, #51, #53, #54 的 E2E 需确保通过
2. **新增回测历史模块** — #56-61（被 #53 阻塞，一旦 #53 通过即可解锁）
3. **新增后端集成测试和前端 E2E** — #94-98, #99, #104

---

## 目标功能列表

### A. 回测功能补全（4 个，代码已实现，需确保 E2E 通过）

| ID | 描述 | 当前状态 | 需要做的事 |
|----|------|---------|-----------|
| #48 | 高级参数折叠面板展示所选策略的参数 schema | 代码+测试已有 | 确保 E2E 3/3 通过 |
| #51 | 回测执行期间 spinner + 已耗时计时器，按钮禁用 | 代码+测试已有 | 确保 E2E 3/3 通过 |
| #53 | 回测完成后结果自动保存到 output/backtest/ | 代码+测试已有 | **关键**：确保 E2E 通过，解锁 #56-61, #62-68 |
| #54 | 策略参数临时覆盖通过 strategy_params 传递 | 代码+测试已有 | 确保 E2E 2/2 通过 |

### B. 回测历史模块（6 个，需新增 API + 前端 + E2E）

| ID | 描述 | 依赖 | 状态 |
|----|------|------|------|
| #56 | GET /api/backtest/history 返回历史回测记录列表 | #53 | BLOCKED→解锁 |
| #57 | 历史回测列表支持按策略名称筛选 | #56 | 本批解锁 |
| #58 | 历史回测列表支持按执行时间排序（默认最新在前） | #56 | 本批解锁 |
| #59 | DELETE /api/backtest/{id} 删除回测记录，前端有二次确认 | #56 | 本批解锁 |
| #60 | output/backtest/ 为空时显示「暂无历史回测记录」 | #56 | 本批解锁 |
| #61 | JSON 文件格式异常时标记「数据损坏」，仍可删除 | #56 | 本批解锁 |

### C. 后端集成测试（5 个）

| ID | 描述 | 需要做的事 |
|----|------|-----------|
| #94 | 仪表板 API 集成测试 | 确保已有测试 class 满足要求 |
| #95 | 选股 API 集成测试 | 确保已有测试满足要求 |
| #96 | 回测 API 集成测试 | 已有 TestBacktestIntegration 4个测试 |
| #97 | 策略 API 集成测试 | 确保 GET/PUT/schema/404 覆盖 |
| #98 | 数据管理 API 集成测试 | 确保 status/sync/409 覆盖 |

### D. 前端 E2E 测试（2 个）

| ID | 描述 | 需要做的事 |
|----|------|-----------|
| #99 | 完整选股流程 E2E | 确保 selection-full-flow.spec.ts 通过 |
| #104 | 导航切换验证所有页面正确加载 | 确保 navigation.spec.ts 通过 |

---

## 需要修改/创建的文件列表

### 后端新增/修改

| 文件 | 操作 | 描述 |
|------|------|------|
| `web/backend/routers/backtest.py` | **修改** | 新增 `GET /api/backtest/history`、`DELETE /api/backtest/{result_id}` 端点 |
| `web/backend/services/backtest_service.py` | **修改** | 新增 `get_backtest_history()`、`delete_backtest_record()` 函数 |
| `web/backend/schemas/backtest.py` | **修改** | 新增 `BacktestHistoryItem`、`BacktestHistoryResponse` 模型 |
| `web/backend/tests/test_backtest.py` | **修改** | 新增回测历史 API 测试类 + 确保 #96 集成测试存在 |

### 后端集成测试确认（可能已存在，需检查和补充）

| 文件 | 操作 | 描述 |
|------|------|------|
| `web/backend/tests/test_dashboard.py` | 检查/补充 | #94：确保有集成测试类 |
| `web/backend/tests/test_selection.py` | 检查/补充 | #95：确保有集成测试类 |
| `web/backend/tests/test_strategy.py` | 检查/补充 | #97：确保有完整的 GET/PUT/schema 测试 |
| `web/backend/tests/test_data.py` | 检查/补充 | #98：确保有 status/sync/409 测试 |

### 前端新增/修改

| 文件 | 操作 | 描述 |
|------|------|------|
| `web/frontend/src/api/backtest.ts` | **修改** | 新增 `fetchBacktestHistory()`、`deleteBacktestRecord()` API |
| `web/frontend/src/types/backtest.ts` | **修改** | 新增 `BacktestHistoryItem`、`BacktestHistoryResponse` 类型 |
| `web/frontend/src/pages/BacktestPage.tsx` | **修改** | 在页面底部新增历史记录区域 |
| `web/frontend/src/components/backtest/BacktestHistoryList.tsx` | **新建** | 回测历史列表组件（Table + 筛选 + 排序 + 删除） |

### 前端 E2E 测试新增/修改

| 文件 | 操作 | 覆盖功能 |
|------|------|----------|
| `web/frontend/e2e/backtest-history.spec.ts` | **新建** | #56-61：回测历史列表、筛选、排序、删除、空列表、损坏文件 |
| `web/frontend/e2e/backtest-advanced.spec.ts` | 检查/修复 | #48, #54：确保现有测试通过 |
| `web/frontend/e2e/backtest-execution.spec.ts` | 检查/修复 | #51：确保现有测试通过 |
| `web/frontend/e2e/backtest-save.spec.ts` | 检查/修复 | #53：确保现有测试通过 |
| `web/frontend/e2e/selection-full-flow.spec.ts` | 检查/修复 | #99：确保现有测试通过 |
| `web/frontend/e2e/navigation.spec.ts` | 检查/修复 | #104：确保现有测试通过 |

---

## 具体实现方案

### Phase 1: 验证上一轮功能 (#48, #51, #53, #54)

**目标**: 运行已有的 E2E 测试，如果失败则修复。

**检查项**:
1. `backtest-advanced.spec.ts` — 3 个测试 (#48) + 2 个测试 (#54)
   - 验证 `[data-testid="advanced-params-panel"]` 可见
   - 验证 `[data-testid="param-j_threshold"]` 渲染
   - 验证 strategy_params 传递
2. `backtest-execution.spec.ts` — 3 个测试 (#51)
   - 验证 `[data-testid="backtest-spinner"]` 和 `[data-testid="backtest-timer"]`
   - 验证按钮 disabled
3. `backtest-save.spec.ts` — 2 个测试 (#53)
   - 验证 result_id 返回
   - 验证 `[data-testid="backtest-result-link"]` 显示

**可能的修复方向**:
- data-testid 属性未正确传递到 Ant Design 内部组件 → 需要外层 div wrapper
- DatePicker 交互不稳定 → 使用 keyboard fill + Enter
- API Mock 返回格式与实际不匹配 → 修复 mock 数据

### Phase 2: 回测历史后端 API (#56-61)

#### 2.1 数据模型 (`web/backend/schemas/backtest.py`)

新增以下模型：

```python
class BacktestHistoryItem(BaseModel):
    """历史回测记录摘要。

    Attributes:
        result_id: 结果文件 ID（不含 .json 后缀）
        strategy: 策略名称
        start_date: 回测开始日期
        end_date: 回测结束日期
        total_return: 总收益率（损坏文件为 None）
        max_drawdown: 最大回撤（损坏文件为 None）
        generated_at: 生成时间 ISO 格式
        is_corrupted: JSON 解析失败时为 True (#61)
    """
    result_id: str
    strategy: str
    start_date: str = ""
    end_date: str = ""
    total_return: float | None = None
    max_drawdown: float | None = None
    generated_at: str = ""
    is_corrupted: bool = False

class BacktestHistoryResponse(BaseModel):
    """GET /api/backtest/history 响应。"""
    records: list[BacktestHistoryItem]
    total: int
```

#### 2.2 服务层 (`web/backend/services/backtest_service.py`)

新增两个函数：

```python
def get_backtest_history(
    strategy: str | None = None,
    sort_by: str = "generated_at",
    order: str = "desc",
) -> list[dict[str, Any]]:
    """扫描 output/backtest/*.json 获取历史记录列表。

    Feature #56: 扫描文件并解析
    Feature #57: 按 strategy 参数筛选（query param）
    Feature #58: 按 generated_at 或 total_return 排序
    Feature #61: JSON 解析失败时设 is_corrupted=True，保留 result_id

    流程:
    1. 扫描 output/backtest/*.json
    2. 逐个读取 JSON，提取 result_id, strategy, period, metrics, generated_at
    3. JSON 异常时创建 is_corrupted=True 的记录，result_id 从文件名提取
    4. strategy 不为 None 时过滤
    5. 按 sort_by 字段和 order 方向排序
    6. 返回记录列表
    """

def delete_backtest_record(result_id: str) -> bool:
    """删除回测记录文件。

    Feature #59: 根据 result_id 定位并删除 output/backtest/{result_id}.json

    Raises:
        NotFoundError: 文件不存在
    """
```

#### 2.3 路由层 (`web/backend/routers/backtest.py`)

新增两个端点：

```python
@router.get("/history", response_model=BacktestHistoryResponse)
async def get_history(
    strategy: str | None = Query(default=None, description="按策略筛选"),
    sort_by: str = Query(default="generated_at", description="排序字段"),
    order: str = Query(default="desc", description="排序方向 asc/desc"),
) -> BacktestHistoryResponse:
    """Feature #56-58: 获取回测历史列表。"""
    records = get_backtest_history(strategy=strategy, sort_by=sort_by, order=order)
    return BacktestHistoryResponse(records=records, total=len(records))

@router.delete("/{result_id}")
async def delete_record(result_id: str) -> dict:
    """Feature #59: 删除回测记录。"""
    delete_backtest_record(result_id)
    return {"deleted": True, "result_id": result_id}
```

**注意**: 路由注册顺序很重要。`/history` 必须在 `/{result_id}` 之前，否则 "history" 会被当作 result_id 匹配。

#### 2.4 后端单元测试 (`web/backend/tests/test_backtest.py`)

新增测试类：

```python
class TestBacktestHistory:
    """Feature #56-58: 回测历史列表。"""

    @pytest.mark.asyncio
    async def test_history_returns_200(self, client):
        """GET /api/backtest/history 返回 200。"""

    @pytest.mark.asyncio
    async def test_history_empty_returns_empty_list(self, client):
        """output/backtest/ 为空时返回空列表。"""

    @pytest.mark.asyncio
    async def test_history_returns_records(self, client):
        """有回测记录时返回列表。先提交一个回测，等完成，再查历史。"""

    @pytest.mark.asyncio
    async def test_history_filter_by_strategy(self, client):
        """按策略名称筛选。"""

    @pytest.mark.asyncio
    async def test_history_sort_by_generated_at(self, client):
        """按执行时间排序。"""

class TestDeleteBacktest:
    """Feature #59: 删除回测记录。"""

    @pytest.mark.asyncio
    async def test_delete_existing_record(self, client):
        """删除已有记录返回 200。"""

    @pytest.mark.asyncio
    async def test_delete_nonexistent_returns_404(self, client):
        """删除不存在的记录返回 404。"""

class TestCorruptedBacktest:
    """Feature #61: 损坏的 JSON 文件。"""

    @pytest.mark.asyncio
    async def test_corrupted_json_marked(self, client):
        """JSON 格式异常的文件标记为 is_corrupted。"""

    @pytest.mark.asyncio
    async def test_corrupted_file_can_be_deleted(self, client):
        """损坏的文件仍可删除。"""
```

### Phase 3: 回测历史前端 (#56-61)

#### 3.1 API 客户端 (`web/frontend/src/api/backtest.ts`)

新增：
```typescript
export interface BacktestHistoryItem {
  result_id: string
  strategy: string
  start_date: string
  end_date: string
  total_return: number | null
  max_drawdown: number | null
  generated_at: string
  is_corrupted: boolean
}

export interface BacktestHistoryResponse {
  records: BacktestHistoryItem[]
  total: number
}

export async function fetchBacktestHistory(params?: {
  strategy?: string
  sort_by?: string
  order?: string
}): Promise<BacktestHistoryResponse> {
  const query = new URLSearchParams()
  if (params?.strategy) query.set('strategy', params.strategy)
  if (params?.sort_by) query.set('sort_by', params.sort_by)
  if (params?.order) query.set('order', params.order)
  const url = `/api/backtest/history${query.toString() ? '?' + query : ''}`
  const resp = await fetch(url)
  if (!resp.ok) throw new Error(`获取回测历史失败: ${resp.status}`)
  return resp.json()
}

export async function deleteBacktestRecord(resultId: string): Promise<void> {
  const resp = await fetch(`/api/backtest/${resultId}`, { method: 'DELETE' })
  if (!resp.ok) throw new Error(`删除回测记录失败: ${resp.status}`)
}
```

#### 3.2 历史列表组件 (`web/frontend/src/components/backtest/BacktestHistoryList.tsx`)

**新建组件**，约 150-200 行：

```typescript
// ABOUTME: 回测历史记录列表组件。
// Features: #56(历史列表), #57(策略筛选), #58(时间排序), #59(删除), #60(空列表提示), #61(损坏标记)

interface BacktestHistoryListProps {
  refreshTrigger?: number  // 回测完成后触发刷新
}

function BacktestHistoryList({ refreshTrigger }: BacktestHistoryListProps) {
  // 状态：records, loading, filterStrategy, sortOrder
  // useEffect 加载历史记录
  // Table columns: 策略名, 日期区间, 收益率, 最大回撤, 执行时间, 状态, 操作
  // 筛选: Select 组件过滤策略名
  // 排序: Table sorter 或 Select 切换
  // 删除: Modal.confirm 确认后调用 deleteBacktestRecord
  // 空列表: Empty 组件 + data-testid="empty-history"
  // 损坏: Tag color="red" + data-testid="corrupted-tag"
}
```

**关键 data-testid**:
- `data-testid="backtest-history-list"` — 列表容器
- `data-testid="history-strategy-filter"` — 策略筛选 Select
- `data-testid="empty-history"` — 空列表提示
- `data-testid="corrupted-tag"` — 损坏标记
- `data-testid="delete-btn-{result_id}"` — 删除按钮
- `data-testid="history-row-{result_id}"` — 行元素

#### 3.3 页面集成 (`web/frontend/src/pages/BacktestPage.tsx`)

在页面底部（提交按钮区域之后）新增：
```tsx
<Card title="历史记录" style={{ marginTop: 16 }}>
  <BacktestHistoryList refreshTrigger={refreshCounter} />
</Card>
```

其中 `refreshCounter` 在回测完成后递增，触发历史列表刷新。

### Phase 4: 确保集成测试覆盖 (#94-98)

**检查现有测试文件中是否已有足够的集成测试类**：

- `test_dashboard.py` — 需要确认有 `TestDashboardIntegration` 类，包含 GET /api/dashboard/overview 的正常+无数据测试
- `test_selection.py` — 需要确认有 `TestSelectionIntegration` 类
- `test_backtest.py` — 已有 `TestBacktestIntegration` 4 个测试
- `test_strategy.py` — 需要确认有完整的 GET/GET schema/PUT 测试
- `test_data.py` — 需要确认有 GET status/POST sync/409 测试

**如果缺失**，按以下模式补充（使用已有的 httpx AsyncClient fixture）：

```python
class TestXxxIntegration:
    """Feature #xx: xxx API 集成测试。"""

    @pytest.mark.asyncio
    async def test_xxx_returns_200(self, client):
        """xxx 正常响应。"""
        resp = await client.get("/api/xxx")
        assert resp.status_code == 200
```

### Phase 5: 前端 E2E 确认/修复 (#99, #104)

#### #99: `selection-full-flow.spec.ts`
已有文件，需确保测试覆盖完整选股流程：
1. 打开页面 → 选择策略 → 点击执行 → 等待完成 → 验证结果

#### #104: `navigation.spec.ts`
已有文件，需确保测试覆盖：
1. 所有 5 个页面可通过导航访问
2. 直接 URL 访问正确加载
3. 页面标题/testid 正确

### Phase 6: E2E 测试 — 回测历史 (#56-61)

**新建 `web/frontend/e2e/backtest-history.spec.ts`**:

```typescript
import { test, expect } from '@playwright/test'

// 辅助：通过 API 创建回测记录（直接操作文件或调用 API）
async function createBacktestRecord(request: any, data: object) {
  // POST /api/backtest/run + 等待完成
}

test.describe('Feature #56: 回测历史列表', () => {
  test('历史列表区域可见', async ({ page }) => {
    await page.goto('/backtest')
    await expect(page.locator('[data-testid="backtest-history-list"]')).toBeVisible()
  })

  test('有记录时显示列表', async ({ page, request }) => {
    // 先通过 API 创建回测记录
    // 刷新页面
    // 验证列表行存在
  })
})

test.describe('Feature #57: 按策略筛选', () => {
  test('选择策略后列表只显示该策略的记录', async ({ page }) => {
    // 选择策略筛选
    // 验证结果只包含该策略
  })
})

test.describe('Feature #58: 按时间排序', () => {
  test('默认按执行时间降序', async ({ page }) => {
    // 验证第一条记录的 generated_at >= 第二条
  })
})

test.describe('Feature #59: 删除回测记录', () => {
  test('点击删除弹出确认框', async ({ page }) => {
    // 点击删除按钮
    // 验证 Modal 出现
  })

  test('确认删除后记录消失', async ({ page }) => {
    // 确认删除
    // 验证记录从列表消失
  })
})

test.describe('Feature #60: 空列表提示', () => {
  test('无记录时显示提示', async ({ page }) => {
    // 清空 output/backtest/
    // 验证 [data-testid="empty-history"] 可见
    // 验证文字包含"暂无历史回测记录"
  })
})

test.describe('Feature #61: 损坏文件', () => {
  test('损坏 JSON 显示标记', async ({ page }) => {
    // 创建损坏的 JSON 文件
    // 验证 [data-testid="corrupted-tag"] 可见
  })

  test('损坏记录可删除', async ({ page }) => {
    // 点击损坏记录的删除按钮
    // 确认删除
    // 验证记录消失
  })
})
```

---

## TDD 测试策略

### 执行顺序
1. **先运行已有 E2E** — 确认 #48, #51, #53, #54 的测试是否通过
2. **修复失败的 E2E** — 如有必要
3. **写回测历史后端测试** — test_backtest.py 新增 TestBacktestHistory 等
4. **实现回测历史后端** — router + service + schema
5. **运行后端测试** — `uv run pytest web/backend/tests/ -v`
6. **检查/补充集成测试** — #94-98
7. **实现回测历史前端** — BacktestHistoryList + API + types
8. **构建前端** — `cd web/frontend && pnpm build`
9. **写 backtest-history.spec.ts** — #56-61 E2E
10. **全量回归** — 所有 E2E

### 测试命令
```bash
# 后端测试
uv run pytest web/backend/tests/ -v

# 核心测试（回归）
uv run pytest tests/ -v

# 前端构建
cd web/frontend && pnpm install && pnpm build

# 定向 E2E（本轮新增/修改）
cd web/frontend && pnpm exec playwright test backtest-history.spec.ts backtest-advanced.spec.ts backtest-execution.spec.ts backtest-save.spec.ts

# 全量 E2E 回归
cd web/frontend && pnpm exec playwright test
```

---

## 编码规范检查清单

- [ ] Python 文件使用 `from __future__ import annotations`
- [ ] 函数签名有完整类型标注和 docstring
- [ ] Pydantic 模型有 docstring + Field 描述
- [ ] TypeScript 接口有注释
- [ ] 前端组件文件顶部有 ABOUTME 注释
- [ ] 新功能对应的 Feature # 在代码注释中标注
- [ ] 所有交互元素有 `data-testid` 属性
- [ ] 文件行数合理（BacktestPage.tsx 已 477 行，新增历史列表必须拆为独立组件）
- [ ] 命名规范：Python snake_case / TypeScript camelCase/PascalCase
- [ ] 使用 `web.backend.exceptions` 中的异常类（NotFoundError, ConflictError）
- [ ] logging.getLogger(__name__) 而非 print
- [ ] 前端交互变更有对应 E2E 测试（CLAUDE.md 约定）
- [ ] Python 用 uv，Node 用 pnpm

---

## 回归风险评估

### 高风险
1. **`web/backend/routers/backtest.py` 路由修改** — 新增 history/delete 端点可能影响现有 /run 和 /status 端点
   - 缓解：路由前缀 `/api/backtest` 一致，新端点 GET/DELETE 不会与 POST /run 或 GET /status/{id} 冲突
   - **关键**：`/history` 端点必须在 `/{result_id}` 之前注册（固定路由优先于动态路由）
   - 回归验证：backtest-api.spec.ts, backtest.spec.ts

2. **`web/frontend/src/pages/BacktestPage.tsx` 修改** — 页面已 477 行，增加内容需谨慎
   - 缓解：新增内容仅为导入 + 一个 Card wrapper，实际逻辑在 BacktestHistoryList 组件中
   - 回归验证：backtest.spec.ts, backtest-execution.spec.ts

### 中风险
3. **`web/backend/services/backtest_service.py` 新增函数** — 文件扫描 output/backtest/ 可能有路径问题
   - 缓解：使用 `_get_project_root()` 已有函数
   - 回归验证：test_backtest.py 所有现有测试

### 低风险
4. **集成测试 (#94-98)** — 只读测试不影响业务
5. **前端 E2E 确认 (#99, #104)** — 不修改代码

### 需要回归验证的测试文件
- `web/backend/tests/test_backtest.py` — 全部（核心回测 API）
- `web/frontend/e2e/backtest.spec.ts` — 回测页面基础
- `web/frontend/e2e/backtest-api.spec.ts` — 回测 API
- `web/frontend/e2e/backtest-execution.spec.ts` — 回测执行
- `web/frontend/e2e/backtest-save.spec.ts` — 结果保存
- `web/frontend/e2e/backtest-advanced.spec.ts` — 高级参数
- `web/frontend/e2e/selection.spec.ts` — 选股（回归）
- `web/frontend/e2e/dashboard-api.spec.ts` — 仪表板（回归）
- `web/frontend/e2e/web-server.spec.ts` — 服务器（回归）

---

## 技术决策

1. **路由注册顺序**: `/history` 在 `/{result_id}` 之前，避免 "history" 被当作 result_id。
2. **历史记录不分页**: 回测记录通常不多（<100 个），不引入分页机制，保持简单。
3. **损坏文件处理**: JSON 解析异常时 `is_corrupted=True`，从文件名提取 result_id，保留删除能力。
4. **历史列表集成到 BacktestPage**: 不新建独立路由，在回测页面底部添加区域，保持导航简洁。
5. **删除确认**: Ant Design `Modal.confirm()`，不新建组件。
6. **刷新机制**: 回测完成后递增 `refreshTrigger` prop，触发 BacktestHistoryList 重新加载。
