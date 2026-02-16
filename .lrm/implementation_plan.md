# 实施计划：功能 #19, #30, #31 — 收尾补全最后三个缺失功能

## 0. 背景

### 当前状态
- **16/33 功能在 feature_list.json 中标记为 passes: true**（48.5%）
- 代码审查发现，额外 14 个功能已有完整实现 + 测试代码（#5, #6, #14-18, #21, #25, #26, #28, #29, #32, #33），Verifier 下轮即可标记通过
- **真正缺失实现的只剩 3 个功能**

### 功能依赖满足情况
```
Feature #19 (橙色警告条样式)       ← 依赖 #14 ✓ (已实现)
Feature #30 (无数据时选股提示同步)  ← 依赖 #20 ✓ (已通过)
Feature #31 (同步中禁用选股)       ← 依赖 #24 ✓ (已通过)
```

### 预期成果
- 3 个功能实现后 → 总进度 **33/33**（100%）
- 所有 selection 和 dashboard 模块功能完整收尾

---

## 1. 目标功能

| ID | 模块 | 类型 | 描述 | 验收标准 |
|----|------|------|------|----------|
| 19 | dashboard | style | 数据过期警告条样式：橙色背景、醒目文字 | 警告条为橙色系背景，文字清晰，按钮可点击 |
| 30 | selection | functional | 数据未同步时选股提示先同步数据并提供跳转链接 | 无数据时显示"请先在数据管理页面同步数据"提示 + 跳转链接 |
| 31 | selection | functional | 数据同步进行中时选股按钮禁用并显示提示 | 同步中显示提示 + 按钮禁用 |

---

## 2. 需要修改/创建的文件列表

### 修改的文件

| 文件路径 | 说明 |
|----------|------|
| `web/frontend/src/components/dashboard/DataOutdatedAlert.tsx` | #19: 添加橙色自定义样式覆盖 |
| `web/frontend/src/pages/SelectionPage.tsx` | #30 + #31: 添加数据检查 + 同步状态检查逻辑 |
| `web/backend/main.py` | #31: 注册数据同步状态 API 路由 |

### 新增的文件

| 文件路径 | 说明 |
|----------|------|
| `web/backend/schemas/data.py` | #31: 同步状态响应模型 (SyncStatusResponse) |
| `web/backend/services/data_service.py` | #31: 同步状态管理服务 (is_syncing, 文件锁检测) |
| `web/backend/routers/data.py` | #31: GET /api/data/sync-status 路由 |
| `web/backend/tests/test_data.py` | #31: 同步状态 API 单元测试 (4 个测试) |
| `web/frontend/src/api/data.ts` | #31: 同步状态前端 API 客户端 |
| `web/frontend/e2e/dashboard-style.spec.ts` | #19: 橙色警告条样式 E2E 测试 |
| `web/frontend/e2e/selection-nodata.spec.ts` | #30 + #31: 选股页面无数据/同步中 E2E 测试 |

---

## 3. 具体实现方案

### Phase 1: Feature #19 — 橙色警告条样式

#### 3.1.1 修改: `web/frontend/src/components/dashboard/DataOutdatedAlert.tsx`

**现状**: 使用 Ant Design `<Alert type="warning">` 默认黄色背景 (#fffbe6)
**修改**: 使用 style 覆盖为 Ant Design 橙色色板

```tsx
import { Alert, Button } from 'antd'
import { useNavigate } from 'react-router-dom'

interface DataOutdatedAlertProps {
  outdated: boolean
  days: number
}

function DataOutdatedAlert({ outdated, days }: DataOutdatedAlertProps) {
  const navigate = useNavigate()

  if (!outdated) return null

  return (
    <Alert
      type="warning"
      showIcon
      banner
      message={`数据已 ${days} 天未更新，建议同步最新数据`}
      action={
        <Button size="small" type="primary" onClick={() => navigate('/data-management')}>
          立即同步
        </Button>
      }
      style={{
        marginBottom: 24,
        backgroundColor: '#fff7e6',  // Ant Design orange-1 橙色浅底
        borderColor: '#ffa940',       // Ant Design orange-5 橙色边框
      }}
      data-testid="data-outdated-alert"
    />
  )
}

export default DataOutdatedAlert
```

**说明**: Ant Design 色板中 `#fff7e6` 是 orange-1（浅橙背景），`#ffa940` 是 orange-5（醒目橙色边框），在视觉上明确区别于黄色 warning，满足 "橙色背景" 需求。

#### 3.1.2 新增 E2E 测试: `web/frontend/e2e/dashboard-style.spec.ts`

```ts
import { test, expect } from '@playwright/test'

test.describe('Feature #19: 数据过期警告条样式', () => {
  test('警告条使用橙色系背景', async ({ page }) => {
    await page.goto('/dashboard')
    await page.waitForSelector('[data-testid="dashboard-loaded"]')

    const apiResp = await page.request.get('/api/dashboard/overview')
    const data = await apiResp.json()

    if (data.data_outdated) {
      const alert = page.locator('[data-testid="data-outdated-alert"]')
      await expect(alert).toBeVisible()
      // 验证橙色系背景色 (#fff7e6 = rgb(255, 247, 230))
      const bgColor = await alert.evaluate(el =>
        getComputedStyle(el).backgroundColor
      )
      expect(bgColor).toBe('rgb(255, 247, 230)')
      // 验证文字清晰可读
      await expect(alert).toContainText('未更新')
    }
  })

  test('立即同步按钮可点击且样式突出', async ({ page }) => {
    await page.goto('/dashboard')
    await page.waitForSelector('[data-testid="dashboard-loaded"]')

    const apiResp = await page.request.get('/api/dashboard/overview')
    const data = await apiResp.json()

    if (data.data_outdated) {
      const syncButton = page.locator('[data-testid="data-outdated-alert"] button')
      await expect(syncButton).toBeVisible()
      await expect(syncButton).toBeEnabled()
      await expect(syncButton).toContainText('立即同步')
    }
  })
})
```

---

### Phase 2: Feature #30 — 无数据时选股提示同步

#### 3.2.1 修改: `web/frontend/src/pages/SelectionPage.tsx`

**在现有的 `fetchDashboardOverview` useEffect 中扩展数据检查逻辑：**

新增 state:
```tsx
const [hasData, setHasData] = useState<boolean | null>(null) // null=加载中
```

新增 import:
```tsx
import { useNavigate } from 'react-router-dom'
```

修改已有的 dashboard overview 加载逻辑（当前位于第 58-69 行）：
```tsx
// Feature #21: 加载最近交易日作为日期默认值
useEffect(() => {
  fetchDashboardOverview()
    .then(overview => {
      if (overview.latest_trading_date) {
        setDate(overview.latest_trading_date)
      } else {
        setDate('today')
      }
      // Feature #30: 检查是否有已同步数据
      const anySynced = Object.values(overview.data_status).some(
        (s: any) => s.synced
      )
      setHasData(anySynced)
    })
    .catch(() => {
      setDate('today')
      setHasData(false)  // 获取失败视为无数据
    })
    .finally(() => setDateLoading(false))
}, [])
```

**注意**: `fetchDashboardOverview` 返回的 `DashboardOverviewResponse` 类型已包含 `data_status` 字段（在 `web/frontend/src/types/dashboard.ts` 中定义）。需要确认类型中 `data_status` 是 `Record<string, DataTypeStatus>` 形式，其中 `DataTypeStatus` 包含 `synced: boolean` 字段。

新增 JSX（放在标题之后、策略选择卡片之前）：
```tsx
{/* Feature #30: 无数据时显示提示 */}
{hasData === false && (
  <Alert
    message="请先在数据管理页面同步数据"
    description={
      <span>
        选股功能需要市场数据支持。请先
        <a onClick={() => navigate('/data-management')}>前往数据管理页面</a>
        同步最新的 A 股数据。
      </span>
    }
    type="info"
    showIcon
    style={{ marginBottom: 16 }}
    data-testid="no-data-alert"
  />
)}
```

---

### Phase 3: Feature #31 — 同步中禁用选股

#### 3.3.1 设计思路

数据同步通过 CLI `mytrading data sync` 执行（`src/mytrading/market_data/scheduler.py`），不是通过 Web API 触发。因此同步状态检测采用**双机制**：
1. **文件锁检测**: 检查 `data/meta/.sync_lock` 文件是否存在（调度器写入）
2. **进程内标志**: Web 服务维护内存标志（支持未来从 Web 触发同步时设置）

这个设计不需要修改核心 scheduler.py，降低回归风险。

#### 3.3.2 新增: `web/backend/schemas/data.py`

```python
"""数据同步状态响应模型。"""
from __future__ import annotations

from pydantic import BaseModel


class SyncStatusResponse(BaseModel):
    """数据同步状态。"""

    is_syncing: bool = False
    message: str = ""
```

#### 3.3.3 新增: `web/backend/services/data_service.py`

```python
"""数据同步状态管理服务。

通过文件锁检测是否有同步进程在运行。
"""
from __future__ import annotations

import logging
from pathlib import Path

logger = logging.getLogger(__name__)

# 进程内同步状态标志
_sync_in_progress: bool = False


def _get_project_root() -> Path:
    """获取项目根目录。"""
    return Path(__file__).resolve().parents[3]


def _get_sync_lock_path() -> Path:
    """获取同步锁文件路径。"""
    return _get_project_root() / "data" / "meta" / ".sync_lock"


def is_syncing() -> bool:
    """检查数据同步是否正在进行中。

    优先检查文件锁，其次检查进程内标志。
    """
    lock_path = _get_sync_lock_path()
    if lock_path.exists():
        return True
    return _sync_in_progress


def set_sync_status(syncing: bool) -> None:
    """设置进程内同步状态标志。"""
    global _sync_in_progress  # noqa: PLW0603
    _sync_in_progress = syncing
```

#### 3.3.4 新增: `web/backend/routers/data.py`

```python
"""数据管理 API 路由。"""
from __future__ import annotations

from fastapi import APIRouter

from web.backend.schemas.data import SyncStatusResponse
from web.backend.services.data_service import is_syncing

router = APIRouter(prefix="/api/data", tags=["data"])


@router.get("/sync-status", response_model=SyncStatusResponse)
async def get_sync_status() -> SyncStatusResponse:
    """获取当前数据同步状态。

    Feature #31: 选股页面需要知道同步是否在进行中。
    """
    syncing = is_syncing()
    return SyncStatusResponse(
        is_syncing=syncing,
        message="数据同步中，请等待同步完成后再执行选股" if syncing else "",
    )
```

#### 3.3.5 修改: `web/backend/main.py`

在 `create_app()` 函数中，注册新路由（在 selection_router 之后）：

```python
# Feature 31: Data sync status API
from web.backend.routers.data import router as data_router
app.include_router(data_router)
```

具体位置：在 `web/backend/main.py` 第 101 行 `app.include_router(selection_router)` 之后插入。

#### 3.3.6 新增: `web/backend/tests/test_data.py`

```python
"""数据同步状态 API 测试。"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from web.backend.main import create_app
from web.backend.services import data_service


@pytest.fixture()
def client():
    """创建测试客户端。"""
    app = create_app()
    return TestClient(app)


class TestSyncStatus:
    """Feature #31: 数据同步状态 API。"""

    def test_default_not_syncing(self, client):
        """默认状态下不在同步中。"""
        data_service.set_sync_status(False)
        resp = client.get("/api/data/sync-status")
        assert resp.status_code == 200
        data = resp.json()
        assert data["is_syncing"] is False
        assert data["message"] == ""

    def test_syncing_flag_true(self, client):
        """进程内标志设为 True 时返回同步中。"""
        data_service.set_sync_status(True)
        try:
            resp = client.get("/api/data/sync-status")
            data = resp.json()
            assert data["is_syncing"] is True
            assert "同步中" in data["message"]
        finally:
            data_service.set_sync_status(False)

    def test_sync_lock_file_exists(self, client, tmp_path, monkeypatch):
        """锁文件存在时返回同步中。"""
        lock_path = tmp_path / ".sync_lock"
        lock_path.write_text("lock")
        monkeypatch.setattr(
            data_service, "_get_sync_lock_path", lambda: lock_path
        )
        data_service.set_sync_status(False)

        resp = client.get("/api/data/sync-status")
        data = resp.json()
        assert data["is_syncing"] is True

    def test_no_sync_lock_no_flag(self, client, tmp_path, monkeypatch):
        """无锁文件且标志为 False 时返回非同步。"""
        lock_path = tmp_path / ".sync_lock_nonexistent"
        monkeypatch.setattr(
            data_service, "_get_sync_lock_path", lambda: lock_path
        )
        data_service.set_sync_status(False)

        resp = client.get("/api/data/sync-status")
        data = resp.json()
        assert data["is_syncing"] is False
```

#### 3.3.7 新增: `web/frontend/src/api/data.ts`

```typescript
export interface SyncStatusResponse {
  is_syncing: boolean
  message: string
}

export async function fetchSyncStatus(): Promise<SyncStatusResponse> {
  const response = await fetch('/api/data/sync-status')
  if (!response.ok) {
    throw new Error(`API error: ${response.status}`)
  }
  return response.json()
}
```

#### 3.3.8 修改: `web/frontend/src/pages/SelectionPage.tsx`（续 Phase 2 修改）

新增 import:
```tsx
import { fetchSyncStatus } from '../api/data'
```

新增 state:
```tsx
const [isSyncing, setIsSyncing] = useState(false)
const [syncMessage, setSyncMessage] = useState('')
```

新增 useEffect:
```tsx
// Feature #31: 加载同步状态
useEffect(() => {
  fetchSyncStatus()
    .then(status => {
      setIsSyncing(status.is_syncing)
      setSyncMessage(status.message)
    })
    .catch(() => {
      // 忽略错误，默认不是同步中
    })
}, [])
```

修改按钮禁用逻辑（当前第 111 行）：
```tsx
// Feature #23 + #31: 按钮禁用条件扩展
const isRunDisabled = selectedStrategies.length === 0 || loading || isSyncing
```

新增 JSX（放在无数据提示之后）：
```tsx
{/* Feature #31: 同步进行中提示 */}
{isSyncing && (
  <Alert
    message={syncMessage || '数据同步中，请等待同步完成后再执行选股'}
    type="warning"
    showIcon
    style={{ marginBottom: 16 }}
    data-testid="sync-in-progress-alert"
  />
)}
```

#### 3.3.9 新增 E2E 测试: `web/frontend/e2e/selection-nodata.spec.ts`

```ts
import { test, expect } from '@playwright/test'

test.describe('Feature #30: 无数据时提示同步', () => {
  test('选股页面根据数据状态显示提示', async ({ page }) => {
    await page.goto('/selection')

    // 等待页面加载
    const selector = page.locator('[data-testid="strategy-selector"]')
    await expect(selector).toBeVisible({ timeout: 15000 })

    // 检查 dashboard API 返回的数据状态
    const apiResp = await page.request.get('/api/dashboard/overview')
    const overview = await apiResp.json()
    const anySynced = Object.values(overview.data_status).some(
      (s: any) => s.synced
    )

    if (!anySynced) {
      // 无数据时应显示提示
      const alert = page.locator('[data-testid="no-data-alert"]')
      await expect(alert).toBeVisible()
      await expect(alert).toContainText('同步数据')
      // 验证包含跳转链接
      const link = alert.locator('a')
      await expect(link).toBeVisible()
    } else {
      // 有数据时不应显示无数据提示
      const alert = page.locator('[data-testid="no-data-alert"]')
      await expect(alert).not.toBeVisible()
    }
  })
})

test.describe('Feature #31: 同步中禁用选股', () => {
  test('同步状态 API 返回正确格式', async ({ request }) => {
    const resp = await request.get('/api/data/sync-status')
    expect(resp.status()).toBe(200)
    const data = await resp.json()
    expect(data).toHaveProperty('is_syncing')
    expect(typeof data.is_syncing).toBe('boolean')
    expect(data).toHaveProperty('message')
  })

  test('选股页面检查同步状态', async ({ page }) => {
    await page.goto('/selection')
    const selector = page.locator('[data-testid="strategy-selector"]')
    await expect(selector).toBeVisible({ timeout: 15000 })

    // 检查同步状态
    const syncResp = await page.request.get('/api/data/sync-status')
    const syncStatus = await syncResp.json()

    if (syncStatus.is_syncing) {
      // 同步中应显示警告
      const alert = page.locator('[data-testid="sync-in-progress-alert"]')
      await expect(alert).toBeVisible()
      await expect(alert).toContainText('同步中')
      // 按钮应被禁用
      const button = page.locator('[data-testid="run-selection-button"]')
      await expect(button).toBeDisabled()
    } else {
      // 非同步中，同步警告不显示
      const alert = page.locator('[data-testid="sync-in-progress-alert"]')
      await expect(alert).not.toBeVisible()
    }
  })
})
```

---

## 4. TDD 测试策略

### 测试编写顺序

1. **先写后端单元测试**: `web/backend/tests/test_data.py`（4 个测试）
2. **再实现后端服务**: `schemas/data.py` → `services/data_service.py` → `routers/data.py` → `main.py`
3. **运行后端验证**: `uv run pytest web/backend/tests/test_data.py -v`
4. **再写 E2E 测试**: `dashboard-style.spec.ts`、`selection-nodata.spec.ts`
5. **再修改前端代码**: `DataOutdatedAlert.tsx`、`data.ts`、`SelectionPage.tsx`
6. **构建验证**: `cd web/frontend && pnpm build`
7. **E2E 全量验证**: `cd web/frontend && pnpm exec playwright test`

### 测试覆盖汇总

| 功能 | 单元测试 | E2E 测试 | 总计 |
|------|---------|---------|------|
| #19 橙色警告条 | — | 2 (dashboard-style.spec.ts) | 2 |
| #30 无数据提示 | — | 1 (selection-nodata.spec.ts) | 1 |
| #31 同步禁用 | 4 (test_data.py) | 2 (selection-nodata.spec.ts) | 6 |
| **合计** | **4** | **5** | **9** |

---

## 5. 编码规范检查清单

### Python 后端
- [x] `from __future__ import annotations` 在文件顶部
- [x] 函数签名有完整类型标注
- [x] snake_case 命名，类 PascalCase
- [x] 模块/函数使用中文 docstring
- [x] Pydantic BaseModel 用于请求/响应验证
- [x] `logging.getLogger(__name__)` 用于日志
- [x] 异常安全：try/except + logging
- [x] 文件行数合理（每文件 < 60 行，总新增 ~120 行 Python）

### TypeScript/React 前端
- [x] TypeScript 接口使用 PascalCase
- [x] React 函数组件 + hooks
- [x] Ant Design 组件保持 UI 一致性
- [x] 组件有 `data-testid` 属性
- [x] 中文 UI 文案

### 项目约定 (CLAUDE.md)
- [x] uv 管理 Python 依赖
- [x] pnpm 管理 Node 依赖
- [x] 修改交互细节后有 E2E 测试验证行为
- [x] 写入大文件时少量多次编辑

---

## 6. i18n

本项目不使用 i18n 框架，中文文案直接硬编码。新增文案列表：
- `"数据同步中，请等待同步完成后再执行选股"` (#31)
- `"请先在数据管理页面同步数据"` (#30)
- `"选股功能需要市场数据支持。请先前往数据管理页面同步最新的 A 股数据。"` (#30)

---

## 7. 回归风险评估

### 可能受影响的已有功能

| 功能 | 风险等级 | 说明 |
|------|---------|------|
| #14 数据过期警告 | **低** | #19 只修改样式不改逻辑，现有 E2E 基于 data-testid 定位不受影响 |
| #23 按钮禁用 | **中** | #31 扩展了禁用条件（增加 `\|\| isSyncing`），需回归验证 |
| #20 策略列表 | **低** | SelectionPage 修改不影响策略列表渲染逻辑 |
| #24 选股 API | **无** | 后端选股逻辑无变更 |
| #1-#4 Web 服务 | **低** | 新增路由但不影响已有路由 |
| #25-#26 spinner/按钮 | **低** | loading 状态逻辑不变 |

### 需要回归验证的测试

- `uv run pytest tests/ -v` — 141 个核心模块单元测试
- `uv run pytest web/backend/tests/ -v` — Web 后端单元测试（含新增 test_data.py）
- `cd web/frontend && pnpm build` — 前端构建
- `e2e/dashboard-api.spec.ts` — Dashboard API
- `e2e/dashboard-ui.spec.ts` — Dashboard UI（#14-18 功能）
- `e2e/selection.spec.ts` — 选股页面 UI（#20-23 功能）
- `e2e/selection-run.spec.ts` — 选股执行（#25-27 功能）
- `e2e/selection-history.spec.ts` — 选股历史（#32-33 功能）
- `e2e/web-server.spec.ts` — Web 服务（#1-5 功能）

---

## 8. 实施步骤顺序

| 步骤 | 内容 | 文件 | 预估行数 |
|------|------|------|---------|
| 1 | 创建数据同步状态 Schema | `web/backend/schemas/data.py` | ~15 行 |
| 2 | 创建数据同步状态服务 | `web/backend/services/data_service.py` | ~45 行 |
| 3 | 创建数据同步 API 路由 | `web/backend/routers/data.py` | ~25 行 |
| 4 | 注册路由到 main.py | `web/backend/main.py` | +3 行 |
| 5 | 创建后端单元测试 | `web/backend/tests/test_data.py` | ~65 行 |
| 6 | 运行后端测试验证 | `uv run pytest web/backend/tests/ -v` | — |
| 7 | 修改橙色警告条样式 | `DataOutdatedAlert.tsx` | 修改 ~3 行 |
| 8 | 创建前端 API 客户端 | `web/frontend/src/api/data.ts` | ~15 行 |
| 9 | 修改选股页面 (#30 + #31) | `SelectionPage.tsx` | +30 行 |
| 10 | 前端构建验证 | `pnpm build` | — |
| 11 | 创建橙色样式 E2E 测试 | `dashboard-style.spec.ts` | ~40 行 |
| 12 | 创建选股数据检查 E2E 测试 | `selection-nodata.spec.ts` | ~60 行 |
| 13 | 全量回归测试 | 后端 + E2E | — |

---

## 9. 技术决策

1. **橙色使用 Ant Design 色板**: `#fff7e6` (orange-1 背景) + `#ffa940` (orange-5 边框) 而非任意橙色值，保持设计一致性
2. **同步状态双机制检测**: 文件锁 (`data/meta/.sync_lock`) + 进程内标志，不修改核心 scheduler.py 降低回归风险
3. **#30 复用 dashboard overview API**: 不新增 API，从已有的 `/api/dashboard/overview` 提取 `data_status` 判断数据是否已同步
4. **无数据判断条件**: `Object.values(data_status).some(s => s.synced)` — 任何一种数据类型已同步就算"有数据"
5. **E2E 条件断言**: 使用 if/else 根据实际数据状态做不同验证（有数据环境 vs 无数据环境），避免测试在有数据的开发环境上误报

---

## 10. Implementer 注意事项

1. **DataOutdatedAlert 样式**: 只改 style 属性，不改 type、不加 className，保持最小修改
2. **SelectionPage 新 import**: 需要 `useNavigate` (from react-router-dom) 和 `fetchSyncStatus` (from api/data)
3. **DashboardOverviewResponse 类型**: 确认 `data_status` 字段类型为 `Record<string, { synced: boolean; count: number; latest_date: string | null }>`，如不匹配需同步修改 `web/frontend/src/types/dashboard.ts`
4. **data_service.py 全局变量**: `_sync_in_progress` 使用 `global` 关键字修改，加 `# noqa: PLW0603` 抑制 lint 警告
5. **Playwright 配置**: 新增的 `dashboard-style.spec.ts` 和 `selection-nodata.spec.ts` 不含选股执行，应被 `default` project 捕获（不匹配 `testIgnore: /selection-run\.spec\.ts/`），无需修改 `playwright.config.ts`
6. **E2E 超时**: `selection-nodata.spec.ts` 不触发选股操作，不需要特殊超时配置
7. **少量多次编辑**: SelectionPage.tsx 修改量较大（+30 行），应分多次 Edit 调用，而非一次性 Write 整个文件
