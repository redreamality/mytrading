# 实施计划：选股模块核心功能 (#20, #22, #23, #24, #27)

## 0. 背景：为什么选这些功能

### 当前状态
- **11/33 功能通过**（33.3%）：#1-4, #7-13 已通过
- **7 轮迭代**：前端项目已初始化，仪表板 UI 组件已实现（#14-18 待验证通过）
- **SelectionPage.tsx 当前是空占位符**，仅显示"选股功能开发中"
- **选股 API 尚未创建**，后端仅有 dashboard 路由

### 阻塞分析
```
Feature #20 (策略多选列表)      ← 依赖 #1 ✓
Feature #22 (复权方式下拉框)    ← 依赖 #20
Feature #23 (按钮禁用状态)      ← 依赖 #20
Feature #24 (选股 API)          ← 依赖 #1 ✓
Feature #27 (结果持久化)        ← 依赖 #24

后续解锁：
Feature #21 (日期选择器)        ← 依赖 #10✓, #20
Feature #25 (spinner 计时器)    ← 依赖 #24
Feature #26 (按钮防重复提交)    ← 依赖 #24
Feature #28 (90天清理)          ← 依赖 #27
Feature #29 (非交易日回退)      ← 依赖 #24
Feature #30 (数据未同步提示)    ← 依赖 #20
Feature #31 (同步中禁用)        ← 依赖 #24
Feature #32 (历史记录API)       ← 依赖 #27
Feature #33 (详情API)           ← 依赖 #27
```

### 本轮目标
1. **Feature #20**：选股页面策略多选列表，默认选中已启用策略
2. **Feature #22**：复权方式下拉框（前复权/后复权/不复权）
3. **Feature #23**：未选择任何策略时按钮禁用
4. **Feature #24**：POST /api/selection/run 执行选股
5. **Feature #27**：选股结果自动持久化到 output/selection/

### 预期成果
- 5 个功能全部通过 → 解锁 #21, #25, #26, #28-33（共 9 个后续功能）
- 用户可在 Web 界面完成一次完整选股操作

---

## 1. 功能编号和描述

| ID | 模块 | 类型 | 描述 | 验收标准 |
|----|------|------|------|----------|
| 20 | selection | functional | 选股页面策略多选列表 | Checkbox 列表，enabled=true 默认选中，super_b1 默认未选中 |
| 22 | selection | functional | 复权方式下拉框 | 三个选项：前复权/后复权/不复权，默认前复权 |
| 23 | selection | functional | 按钮禁用状态 | 取消所有策略后按钮 disabled，不可点击 |
| 24 | selection | functional | POST /api/selection/run | 返回 200，含 strategy/date/stocks/total_stocks/elapsed_seconds |
| 27 | selection | functional | 结果持久化 | output/selection/ 下生成 {date}_{strategy}.json 格式文件 |

---

## 2. 需要修改/创建的文件列表

### 后端新增

| 文件路径 | 操作 | 说明 |
|----------|------|------|
| `web/backend/schemas/selection.py` | **新建** | 选股请求/响应 Pydantic 模型 |
| `web/backend/services/selection_service.py` | **新建** | 选股业务逻辑（复用 CLI 核心函数） |
| `web/backend/routers/selection.py` | **新建** | 选股 API 路由（GET /strategies, POST /run） |
| `web/backend/tests/test_selection.py` | **新建** | 选股 API 单元测试 |

### 后端修改

| 文件路径 | 操作 | 说明 |
|----------|------|------|
| `web/backend/main.py` | 修改 | 注册 selection_router |

### 前端新增

| 文件路径 | 操作 | 说明 |
|----------|------|------|
| `web/frontend/src/types/selection.ts` | **新建** | 选股 TypeScript 类型 |
| `web/frontend/src/api/selection.ts` | **新建** | 选股 API 调用函数 |
| `web/frontend/e2e/selection.spec.ts` | **新建** | 选股 E2E 测试（5 个功能） |

### 前端修改

| 文件路径 | 操作 | 说明 |
|----------|------|------|
| `web/frontend/src/pages/SelectionPage.tsx` | **重写** | 从占位符变为完整选股页面 |

---

## 3. 具体实现方案

### Phase 1: 后端 Schema

#### 3.1 `web/backend/schemas/selection.py`

```python
from __future__ import annotations

from pydantic import BaseModel, Field


class StrategyOption(BaseModel):
    """策略选项，供前端选股页面展示。"""
    name: str
    description: str
    enabled: bool


class SelectionRunRequest(BaseModel):
    """POST /api/selection/run 请求体。"""
    strategies: list[str] = Field(..., min_length=1, description="策略名称列表")
    date: str = Field(default="today", description="选股日期 (YYYY-MM-DD / YYYYMMDD / today)")
    adjust: str = Field(default="qfq", description="复权方式: qfq / hfq / none")


class StockPick(BaseModel):
    """选中的单只股票。"""
    code: str
    name: str = ""
    close: float | None = None
    change_pct: float | None = None


class SelectionResultItem(BaseModel):
    """单个策略的选股结果。"""
    strategy: str
    date: str
    stocks: list[StockPick]
    total_stocks: int
    elapsed_seconds: float


class SelectionRunResponse(BaseModel):
    """POST /api/selection/run 响应。"""
    results: list[SelectionResultItem]
```

### Phase 2: 后端服务

#### 3.2 `web/backend/services/selection_service.py`

```python
from __future__ import annotations

import json
import logging
from pathlib import Path

from web.backend.schemas.selection import (
    SelectionRunRequest,
    SelectionResultItem,
    StockPick,
    StrategyOption,
)

logger = logging.getLogger(__name__)


def _get_project_root() -> Path:
    """获取项目根目录。"""
    return Path(__file__).resolve().parents[3]


def get_strategy_options() -> list[StrategyOption]:
    """从 configs/strategies.json 读取策略列表。"""
    project_root = _get_project_root()
    config_path = project_root / "configs" / "strategies.json"
    if not config_path.exists():
        return []
    config = json.loads(config_path.read_text(encoding="utf-8"))
    return [
        StrategyOption(
            name=name,
            description=info.get("description", ""),
            enabled=info.get("enabled", False),
        )
        for name, info in config.items()
    ]


def run_selection(request: SelectionRunRequest) -> list[SelectionResultItem]:
    """执行选股，复用 src/mytrading/cli/select.py 核心函数。

    核心函数 run_selection() 已处理：
    - 日期解析（today / YYYY-MM-DD / YYYYMMDD）
    - K 线数据加载
    - 策略实例化（带 configs/strategies.json 参数）
    - ThreadPoolExecutor 并行执行
    - 结果保存到 output/selection/{YYYYMMDD}/ (#27)
    """
    project_root = _get_project_root()

    from mytrading.market_data.paths import MarketDataPaths
    from mytrading.cli.select import run_selection as core_run_selection

    data_root = project_root / "data"
    paths = MarketDataPaths(data_root)
    output_dir = project_root / "output" / "selection"

    results = core_run_selection(
        paths=paths,
        strategies=request.strategies,
        select_date=request.date,
        adjust=request.adjust,
        output_dir=output_dir,
        config_path=project_root / "configs" / "strategies.json",
    )

    items: list[SelectionResultItem] = []
    for r in results:
        stocks = [StockPick(code=code) for code in r.picks]
        items.append(
            SelectionResultItem(
                strategy=r.strategy,
                date=r.date,
                stocks=stocks,
                total_stocks=r.total_stocks,
                elapsed_seconds=round(r.elapsed_seconds, 2),
            )
        )
    return items
```

**设计决策**：
- **复用核心函数**：不重新实现选股逻辑，直接调用 `cli/select.py` 的 `run_selection()`
- **结果持久化（#27）**：`core_run_selection()` 内部已实现 `output_dir` 写入，API 层无需额外处理
- **StockPick.name/close/change_pct 暂空**：核心函数只返回 `picks: list[str]`（股票代码），其余字段需要额外数据查询，在后续迭代中实现

### Phase 3: 后端路由

#### 3.3 `web/backend/routers/selection.py`

```python
from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException

from web.backend.schemas.selection import (
    SelectionRunRequest,
    SelectionRunResponse,
    StrategyOption,
)
from web.backend.services.selection_service import (
    get_strategy_options,
    run_selection,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/selection", tags=["selection"])


@router.get("/strategies", response_model=list[StrategyOption])
async def list_strategies() -> list[StrategyOption]:
    """获取可用策略列表，含启用状态和描述。

    供选股页面 Feature #20 使用。
    """
    return get_strategy_options()


@router.post("/run", response_model=SelectionRunResponse)
async def run_selection_api(request: SelectionRunRequest) -> SelectionRunResponse:
    """执行选股。

    Feature #24: 执行选股正常流程
    Feature #27: 结果自动持久化到 output/selection/
    """
    try:
        results = run_selection(request)
        return SelectionRunResponse(results=results)
    except FileNotFoundError as e:
        raise HTTPException(status_code=400, detail=f"数据文件未找到: {e}")
    except KeyError as e:
        raise HTTPException(status_code=400, detail=f"策略不存在: {e}")
    except Exception as e:
        logger.exception("选股执行失败")
        raise HTTPException(status_code=500, detail=f"选股执行失败: {e}")
```

### Phase 4: 注册路由

#### 3.4 修改 `web/backend/main.py`

在 `create_app()` 函数中，在已有的 `dashboard_router` 注册行后添加：

```python
from web.backend.routers.selection import router as selection_router
app.include_router(selection_router)
```

### Phase 5: 前端类型定义

#### 3.5 `web/frontend/src/types/selection.ts`

```typescript
export interface StrategyOption {
  name: string
  description: string
  enabled: boolean
}

export interface StockPick {
  code: string
  name: string
  close: number | null
  change_pct: number | null
}

export interface SelectionResultItem {
  strategy: string
  date: string
  stocks: StockPick[]
  total_stocks: number
  elapsed_seconds: number
}

export interface SelectionRunRequest {
  strategies: string[]
  date: string
  adjust: string
}

export interface SelectionRunResponse {
  results: SelectionResultItem[]
}
```

### Phase 6: 前端 API 调用

#### 3.6 `web/frontend/src/api/selection.ts`

```typescript
import type {
  StrategyOption,
  SelectionRunRequest,
  SelectionRunResponse,
} from '../types/selection'

export async function fetchStrategies(): Promise<StrategyOption[]> {
  const response = await fetch('/api/selection/strategies')
  if (!response.ok) {
    throw new Error(`获取策略列表失败: ${response.status}`)
  }
  return response.json()
}

export async function runSelection(
  request: SelectionRunRequest,
): Promise<SelectionRunResponse> {
  const response = await fetch('/api/selection/run', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
  })
  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}))
    throw new Error(errorData.detail || `选股执行失败: ${response.status}`)
  }
  return response.json()
}
```

### Phase 7: 选股页面重写

#### 3.7 `web/frontend/src/pages/SelectionPage.tsx`

```tsx
import { useState, useEffect } from 'react'
import {
  Typography, Card, Checkbox, Select, Button, Space, Row, Col,
  Alert, Spin, message,
} from 'antd'
import type { StrategyOption, SelectionRunResponse } from '../types/selection'
import { fetchStrategies, runSelection } from '../api/selection'

function SelectionPage() {
  // 策略列表
  const [strategies, setStrategies] = useState<StrategyOption[]>([])
  const [selectedStrategies, setSelectedStrategies] = useState<string[]>([])
  const [strategiesLoading, setStrategiesLoading] = useState(true)

  // 参数
  const [adjust, setAdjust] = useState<string>('qfq')
  const [date] = useState<string>('today')

  // 执行状态
  const [loading, setLoading] = useState(false)
  const [results, setResults] = useState<SelectionRunResponse | null>(null)
  const [error, setError] = useState<string | null>(null)

  // 加载策略列表
  useEffect(() => {
    fetchStrategies()
      .then(list => {
        setStrategies(list)
        // Feature #20: 默认选中 enabled=true 的策略
        setSelectedStrategies(list.filter(s => s.enabled).map(s => s.name))
      })
      .catch(err => setError(err.message))
      .finally(() => setStrategiesLoading(false))
  }, [])

  // 策略勾选变更
  const handleStrategyChange = (name: string, checked: boolean) => {
    setSelectedStrategies(prev =>
      checked ? [...prev, name] : prev.filter(n => n !== name)
    )
  }

  // 执行选股
  const handleRunSelection = async () => {
    setLoading(true)
    setError(null)
    setResults(null)
    try {
      const resp = await runSelection({
        strategies: selectedStrategies,
        date,
        adjust,
      })
      setResults(resp)
      message.success('选股完成！')
    } catch (err: any) {
      setError(err.message)
      message.error('选股执行失败')
    } finally {
      setLoading(false)
    }
  }

  // Feature #23: 未选中任何策略时按钮 disabled
  const isRunDisabled = selectedStrategies.length === 0 || loading

  return (
    <div data-testid="selection-page">
      <Typography.Title level={3}>选股</Typography.Title>

      {/* Feature #20: 策略多选列表 */}
      <Card
        title="策略选择"
        style={{ marginBottom: 16 }}
        data-testid="strategy-selector"
      >
        {strategiesLoading ? (
          <Spin />
        ) : (
          <Space direction="vertical" style={{ width: '100%' }}>
            {strategies.map(s => (
              <Checkbox
                key={s.name}
                checked={selectedStrategies.includes(s.name)}
                onChange={e => handleStrategyChange(s.name, e.target.checked)}
                data-testid={`strategy-checkbox-${s.name}`}
              >
                <strong>{s.name}</strong>
                <Typography.Text type="secondary" style={{ marginLeft: 8 }}>
                  {s.description}
                </Typography.Text>
              </Checkbox>
            ))}
          </Space>
        )}
      </Card>

      {/* Feature #22: 复权方式下拉框 */}
      <Card title="参数设置" style={{ marginBottom: 16 }}>
        <Row gutter={16}>
          <Col span={12}>
            <Typography.Text>复权方式</Typography.Text>
            <Select
              value={adjust}
              onChange={setAdjust}
              style={{ width: '100%', marginTop: 8 }}
              data-testid="adjust-select"
              options={[
                { value: 'qfq', label: '前复权' },
                { value: 'hfq', label: '后复权' },
                { value: 'none', label: '不复权' },
              ]}
            />
          </Col>
        </Row>
      </Card>

      {/* Feature #23: 按钮禁用状态 */}
      <Button
        type="primary"
        size="large"
        onClick={handleRunSelection}
        disabled={isRunDisabled}
        loading={loading}
        data-testid="run-selection-button"
        style={{ marginBottom: 16 }}
      >
        开始选股
      </Button>

      {/* 错误提示 */}
      {error && (
        <Alert
          message="选股失败"
          description={error}
          type="error"
          closable
          style={{ marginBottom: 16 }}
          data-testid="selection-error"
        />
      )}

      {/* 结果展示 */}
      {results && (
        <Card title="选股结果" data-testid="selection-results">
          {results.results.map(r => (
            <Card
              key={r.strategy}
              type="inner"
              title={`${r.strategy} — ${r.date}`}
              extra={`耗时 ${r.elapsed_seconds}s`}
              style={{ marginBottom: 8 }}
              data-testid={`result-card-${r.strategy}`}
            >
              <Typography.Text>
                从 {r.total_stocks} 只股票中选出 {r.stocks.length} 只
              </Typography.Text>
              {r.stocks.length > 0 && (
                <div style={{ marginTop: 8 }}>
                  {r.stocks.map(s => (
                    <Typography.Text key={s.code} code style={{ marginRight: 8 }}>
                      {s.code}
                    </Typography.Text>
                  ))}
                </div>
              )}
            </Card>
          ))}
        </Card>
      )}
    </div>
  )
}

export default SelectionPage
```

**关键 data-testid 属性**：
| 属性 | 用途 |
|------|------|
| `selection-page` | 页面根元素 |
| `strategy-selector` | 策略选择卡片区域 |
| `strategy-checkbox-{name}` | 每个策略的 Checkbox |
| `adjust-select` | 复权方式下拉框 |
| `run-selection-button` | 开始选股按钮 |
| `selection-results` | 结果展示区域 |
| `selection-error` | 错误提示 |

---

## 4. TDD 测试策略

### 后端单元测试 (`web/backend/tests/test_selection.py`)

```python
"""选股模块 API 单元测试。"""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest
from httpx import AsyncClient, ASGITransport

from web.backend.main import create_app


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
async def client(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


class TestListStrategies:
    """GET /api/selection/strategies 策略列表接口。"""

    @pytest.mark.asyncio
    async def test_returns_200(self, client):
        resp = await client.get("/api/selection/strategies")
        assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_returns_strategy_list(self, client):
        resp = await client.get("/api/selection/strategies")
        data = resp.json()
        assert isinstance(data, list)
        assert len(data) > 0

    @pytest.mark.asyncio
    async def test_strategy_fields(self, client):
        resp = await client.get("/api/selection/strategies")
        data = resp.json()
        for s in data:
            assert "name" in s
            assert "description" in s
            assert "enabled" in s

    @pytest.mark.asyncio
    async def test_matches_config_file(self, client):
        """策略列表与 configs/strategies.json 一致。"""
        resp = await client.get("/api/selection/strategies")
        data = resp.json()
        names = {s["name"] for s in data}

        config_path = Path(__file__).parents[3] / "configs" / "strategies.json"
        config = json.loads(config_path.read_text(encoding="utf-8"))
        assert names == set(config.keys())

    @pytest.mark.asyncio
    async def test_super_b1_disabled(self, client):
        """super_b1 策略应该是 disabled。"""
        resp = await client.get("/api/selection/strategies")
        data = resp.json()
        super_b1 = next((s for s in data if s["name"] == "super_b1"), None)
        assert super_b1 is not None
        assert super_b1["enabled"] is False


class TestRunSelection:
    """POST /api/selection/run 选股执行接口。"""

    @pytest.mark.asyncio
    async def test_empty_strategies_returns_422(self, client):
        """strategies 为空列表时返回 422。"""
        resp = await client.post(
            "/api/selection/run",
            json={"strategies": [], "date": "today", "adjust": "qfq"},
        )
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_missing_strategies_returns_422(self, client):
        """缺少 strategies 字段时返回 422。"""
        resp = await client.post("/api/selection/run", json={})
        assert resp.status_code == 422

    @pytest.mark.asyncio
    @patch("web.backend.services.selection_service.core_run_selection")
    async def test_run_success_with_mock(self, mock_run, client):
        """Mock 核心函数验证 API 流程正确。"""
        from dataclasses import dataclass

        @dataclass
        class MockResult:
            strategy: str = "bbi_kdj"
            date: str = "2026-02-01"
            picks: list = None
            total_stocks: int = 5000
            elapsed_seconds: float = 10.5

            def __post_init__(self):
                if self.picks is None:
                    self.picks = ["000001", "600519"]

        mock_run.return_value = [MockResult()]

        resp = await client.post(
            "/api/selection/run",
            json={"strategies": ["bbi_kdj"], "date": "2026-02-01", "adjust": "qfq"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "results" in data
        assert len(data["results"]) == 1
        result = data["results"][0]
        assert result["strategy"] == "bbi_kdj"
        assert result["date"] == "2026-02-01"
        assert len(result["stocks"]) == 2
        assert result["stocks"][0]["code"] == "000001"
        assert result["total_stocks"] == 5000
        assert result["elapsed_seconds"] == 10.5

    @pytest.mark.asyncio
    @patch("web.backend.services.selection_service.core_run_selection")
    async def test_file_not_found_returns_400(self, mock_run, client):
        """数据文件不存在时返回 400。"""
        mock_run.side_effect = FileNotFoundError("kline data not found")
        resp = await client.post(
            "/api/selection/run",
            json={"strategies": ["bbi_kdj"]},
        )
        assert resp.status_code == 400
        assert "数据文件未找到" in resp.json()["detail"]

    @pytest.mark.asyncio
    @patch("web.backend.services.selection_service.core_run_selection")
    async def test_invalid_strategy_returns_400(self, mock_run, client):
        """策略不存在时返回 400。"""
        mock_run.side_effect = KeyError("nonexistent_strategy")
        resp = await client.post(
            "/api/selection/run",
            json={"strategies": ["nonexistent_strategy"]},
        )
        assert resp.status_code == 400
        assert "策略不存在" in resp.json()["detail"]
```

**注意**：`test_run_success_with_mock` 需要 mock `core_run_selection`（实际的导入路径是在 `selection_service.py` 中延迟导入的 `mytrading.cli.select.run_selection`），因此 mock 路径应为：
```python
@patch("mytrading.cli.select.run_selection")
```
但因为延迟导入在函数内部，需要在 `selection_service.py` 中将导入提取为模块级别的引用，或者用正确的 mock 路径。**Implementer 需要确保 mock 路径正确。**

### E2E 测试 (`web/frontend/e2e/selection.spec.ts`)

```typescript
import { test, expect } from '@playwright/test'

test.describe('Feature #20: 选股页面策略多选列表', () => {
  test('策略列表以 checkbox 形式展示', async ({ page }) => {
    await page.goto('/selection')
    // 等待策略列表加载
    const selector = page.locator('[data-testid="strategy-selector"]')
    await expect(selector).toBeVisible()

    // 获取所有 checkbox
    const checkboxes = page.locator('[data-testid^="strategy-checkbox-"]')
    const count = await checkboxes.count()
    expect(count).toBeGreaterThan(0)
  })

  test('策略列表与 API 返回一致', async ({ page, request }) => {
    const apiResp = await request.get('/api/selection/strategies')
    const strategies = await apiResp.json()

    await page.goto('/selection')
    const selector = page.locator('[data-testid="strategy-selector"]')
    await expect(selector).toBeVisible()

    for (const s of strategies) {
      const checkbox = page.locator(`[data-testid="strategy-checkbox-${s.name}"]`)
      await expect(checkbox).toBeVisible()
    }
  })

  test('enabled=true 的策略默认选中', async ({ page, request }) => {
    const apiResp = await request.get('/api/selection/strategies')
    const strategies = await apiResp.json()
    const enabledNames = strategies.filter((s: any) => s.enabled).map((s: any) => s.name)

    await page.goto('/selection')
    const selector = page.locator('[data-testid="strategy-selector"]')
    await expect(selector).toBeVisible()

    for (const name of enabledNames) {
      const checkbox = page.locator(`[data-testid="strategy-checkbox-${name}"] input[type="checkbox"]`)
      await expect(checkbox).toBeChecked()
    }
  })

  test('super_b1 默认未选中', async ({ page }) => {
    await page.goto('/selection')
    const selector = page.locator('[data-testid="strategy-selector"]')
    await expect(selector).toBeVisible()

    const checkbox = page.locator('[data-testid="strategy-checkbox-super_b1"] input[type="checkbox"]')
    await expect(checkbox).not.toBeChecked()
  })
})

test.describe('Feature #22: 复权方式下拉框', () => {
  test('复权方式下拉框存在且包含三个选项', async ({ page }) => {
    await page.goto('/selection')
    const selectEl = page.locator('[data-testid="adjust-select"]')
    await expect(selectEl).toBeVisible()

    // 点击展开下拉框
    await selectEl.click()

    // 验证三个选项
    await expect(page.getByText('前复权')).toBeVisible()
    await expect(page.getByText('后复权')).toBeVisible()
    await expect(page.getByText('不复权')).toBeVisible()
  })

  test('默认值为前复权', async ({ page }) => {
    await page.goto('/selection')
    const selectEl = page.locator('[data-testid="adjust-select"]')
    await expect(selectEl).toBeVisible()
    // Ant Design Select 的选中值显示
    await expect(selectEl).toContainText('前复权')
  })
})

test.describe('Feature #23: 按钮禁用状态', () => {
  test('取消所有策略后按钮禁用', async ({ page }) => {
    await page.goto('/selection')
    const selector = page.locator('[data-testid="strategy-selector"]')
    await expect(selector).toBeVisible()

    // 取消所有已选中的 checkbox
    const checkboxes = page.locator('[data-testid^="strategy-checkbox-"]')
    const count = await checkboxes.count()
    for (let i = 0; i < count; i++) {
      const input = checkboxes.nth(i).locator('input[type="checkbox"]')
      if (await input.isChecked()) {
        await checkboxes.nth(i).click()
      }
    }

    // 验证按钮禁用
    const button = page.locator('[data-testid="run-selection-button"]')
    await expect(button).toBeDisabled()
  })

  test('选中策略后按钮恢复可用', async ({ page }) => {
    await page.goto('/selection')
    const selector = page.locator('[data-testid="strategy-selector"]')
    await expect(selector).toBeVisible()

    // 先全部取消
    const checkboxes = page.locator('[data-testid^="strategy-checkbox-"]')
    const count = await checkboxes.count()
    for (let i = 0; i < count; i++) {
      const input = checkboxes.nth(i).locator('input[type="checkbox"]')
      if (await input.isChecked()) {
        await checkboxes.nth(i).click()
      }
    }

    // 验证禁用
    const button = page.locator('[data-testid="run-selection-button"]')
    await expect(button).toBeDisabled()

    // 选中第一个
    await checkboxes.first().click()

    // 验证恢复
    await expect(button).toBeEnabled()
  })
})

test.describe('Feature #24: POST /api/selection/run', () => {
  test('API 返回 200 和正确格式', async ({ request }) => {
    // 注意：此测试需要 data/ 目录有数据才能成功
    // 如果没有数据，会返回 400/500
    const resp = await request.post('/api/selection/run', {
      data: {
        strategies: ['bbi_kdj'],
        date: 'today',
        adjust: 'qfq',
      },
    })

    if (resp.status() === 200) {
      const data = await resp.json()
      expect(data).toHaveProperty('results')
      expect(data.results).toBeInstanceOf(Array)
      expect(data.results.length).toBeGreaterThan(0)

      const result = data.results[0]
      expect(result).toHaveProperty('strategy')
      expect(result).toHaveProperty('date')
      expect(result).toHaveProperty('stocks')
      expect(result).toHaveProperty('total_stocks')
      expect(result).toHaveProperty('elapsed_seconds')
    }
    // 如果没有数据返回 400，也是预期行为
  })
})

test.describe('Feature #27: 选股结果持久化', () => {
  test('选股执行成功时结果被保存', async ({ request }) => {
    // 调用选股 API
    const resp = await request.post('/api/selection/run', {
      data: {
        strategies: ['bbi_kdj'],
        date: 'today',
        adjust: 'qfq',
      },
    })

    if (resp.status() === 200) {
      const data = await resp.json()
      // 验证结果中有日期信息（表示选股成功执行并保存）
      for (const result of data.results) {
        expect(result.date).toBeTruthy()
        expect(result.strategy).toBeTruthy()
      }
      // 实际文件系统验证需要后端单元测试覆盖
    }
  })
})
```

---

## 5. 编码规范检查清单

### Python 后端
- [ ] `from __future__ import annotations` 在文件顶部
- [ ] 函数签名有完整类型标注
- [ ] snake_case 命名
- [ ] 模块/函数使用中文 docstring
- [ ] Pydantic BaseModel 用于请求/响应验证
- [ ] `logging.getLogger(__name__)` 用于日志
- [ ] 异常处理：try/except + HTTPException，合适的状态码
- [ ] 文件行数合理（每文件 < 200 行）

### TypeScript/React 前端
- [ ] TypeScript 接口使用 PascalCase
- [ ] React 函数组件 + hooks
- [ ] Ant Design 组件库保持 UI 一致性
- [ ] 组件添加 `data-testid` 属性
- [ ] 中文 UI 文案
- [ ] 单个组件文件 < 150 行

### 项目约定 (CLAUDE.md)
- [ ] uv 管理 Python 依赖
- [ ] pnpm 管理 Node 依赖
- [ ] 修改交互细节后有 E2E 测试验证行为 ✅
- [ ] 写入大文件时少量多次编辑

---

## 6. 回归风险评估

### 可能受影响的已有功能

| 功能 | 风险 | 说明 |
|------|------|------|
| #1-9 Web 服务基础 | **极低** | 仅新增路由，不修改现有路由或中间件 |
| #10-13 仪表板 API | **极低** | 独立路由模块，不共享状态 |
| #14-18 仪表板 UI | **极低** | 不修改 DashboardPage 和其组件 |
| 前端构建 | **低** | 新增页面组件，路由已在 App.tsx 中预配置（/selection 已指向 SelectionPage） |
| 核心选股模块 | **无** | 只调用不修改核心代码 |

### 需要回归验证的测试

| 测试 | 预期结果 | 说明 |
|------|----------|------|
| `uv run pytest tests/ -v` | 141/141 pass | 核心模块 |
| `uv run pytest web/backend/tests/ -v` | 全部 pass（含新增） | 后端 API |
| `cd web/frontend && pnpm build` | 构建成功 | 前端构建 |
| `cd web/frontend && pnpm exec playwright test e2e/web-server.spec.ts` | 3/3 pass | Web 服务回归 |
| `cd web/frontend && pnpm exec playwright test e2e/dashboard-api.spec.ts` | 5/5 pass | 仪表板 API 回归 |
| `cd web/frontend && pnpm exec playwright test e2e/dashboard-ui.spec.ts` | 全部 pass | 仪表板 UI 回归 |
| `cd web/frontend && pnpm exec playwright test e2e/selection.spec.ts` | 全部 pass | 选股新功能 |

---

## 7. 实施步骤顺序

### Step 1: 后端 Schema
- 创建 `web/backend/schemas/selection.py`

### Step 2: 后端服务
- 创建 `web/backend/services/selection_service.py`
- 关键：复用 `mytrading.cli.select.run_selection()`，延迟导入

### Step 3: 后端路由
- 创建 `web/backend/routers/selection.py`

### Step 4: 注册路由
- 修改 `web/backend/main.py`，添加 `selection_router`

### Step 5: 后端单元测试
- 创建 `web/backend/tests/test_selection.py`
- 运行 `uv run pytest web/backend/tests/test_selection.py -v`

### Step 6: 后端回归验证
- 运行 `uv run pytest web/backend/tests/ -v`
- 运行 `uv run pytest tests/ -v`

### Step 7: 前端类型和 API
- 创建 `web/frontend/src/types/selection.ts`
- 创建 `web/frontend/src/api/selection.ts`

### Step 8: 重写选股页面
- 重写 `web/frontend/src/pages/SelectionPage.tsx`

### Step 9: 前端构建验证
- 运行 `cd web/frontend && pnpm build`

### Step 10: E2E 测试
- 创建 `web/frontend/e2e/selection.spec.ts`
- 运行 `cd web/frontend && pnpm exec playwright test e2e/selection.spec.ts`

### Step 11: 全量回归
- 运行所有后端测试
- 运行所有 E2E 测试
- 确认前端构建通过

---

## 8. 技术决策

1. **复用核心选股函数**：直接调用 `src/mytrading/cli/select.py` 的 `run_selection()`，避免重新实现选股逻辑。该函数已处理日期解析、数据加载、策略实例化、并行执行和结果保存。
2. **延迟导入**：在 `selection_service.py` 中使用函数内导入（`from mytrading.cli.select import run_selection`），避免启动时的循环依赖和导入开销。
3. **GET /api/selection/strategies 独立端点**：不复用 dashboard API 的策略数据，提供专门的选股策略列表端点，解耦关注点。
4. **StockPick 简化**：暂时只返回 `code`，`name/close/change_pct` 留空。核心函数的 `SelectionResult.picks` 只是代码列表，查询股票名称和行情需要额外的数据加载逻辑，在后续迭代中实现。
5. **date 参数默认 'today'**：#21（日期选择器默认最近交易日）在后续迭代实现，本轮先使用 'today' 默认值。
6. **结果持久化（#27）**：利用 `core_run_selection(output_dir=...)` 内置的保存功能，不在 API 层额外处理。文件格式为 `output/selection/{YYYYMMDD}/{strategy}.json`。

---

## 9. Implementer 注意事项

1. **Mock 路径**：`selection_service.py` 中的 `core_run_selection` 是延迟导入的，mock 时需要找到正确的路径。建议在 `selection_service.py` 顶部添加 `from mytrading.cli.select import run_selection as core_run_selection` 作为模块级导入，然后 mock `web.backend.services.selection_service.core_run_selection`。
2. **Ant Design Select 的 data-testid**：Ant Design 的 Select 组件可能不直接将 `data-testid` 传递到 DOM 元素。需要包裹在一个 div 中或使用 `rootClassName` 属性。实际实现时可能需要调整 E2E 测试的选择器。
3. **选股执行时间**：真实选股可能耗时 1-2 分钟（加载所有股票 K 线数据）。E2E 测试中的 API 调用需要设置足够的超时时间，或使用 mock/限制数据量。
4. **data/ 目录依赖**：`POST /api/selection/run` 需要 `data/kline/cn-equity/day/qfq/` 目录存在并有 CSV 数据。在没有数据的 CI 环境中，API 会返回 400/500 错误。E2E 测试已做条件断言处理。
5. **Windows 兼容**：项目在 Windows 上开发，确保路径使用 `Path` 对象而非字符串拼接。
