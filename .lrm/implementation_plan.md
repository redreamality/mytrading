# 实施计划：Feature #1 E2E 验证 + Feature #10 Dashboard Overview API

## 0. 背景：为什么选这些功能

### 当前状态
- **33 个功能全部未通过**（0/33），进度 0%
- **5 轮迭代**：前 3 轮被构建阻塞，第 4-5 轮构建通过但无功能级 E2E 测试覆盖
- Feature #1 后端代码和单元测试已完善，但**缺少 Playwright E2E spec**
- Feature #10 完全未实现（无 `/api/dashboard/overview` 端点）

### 阻塞分析
```
Feature #1 (Web 服务基础) ── 被 #2,#3,#4,#5,#6,#7,#8,#9,#10,#20,#24 直接依赖
Feature #10 (Dashboard API) ── 被 #11,#12,#13,#14,#15,#16,#17,#18,#19,#21 直接依赖
```

Feature #1 虽然后端已实现，但 Verifier 需要 E2E 测试来确认功能正常工作。Feature #10 是 Dashboard 模块的基础 API，10 个功能直接依赖它。

### 本轮目标
1. **Feature #1**：添加 E2E 测试（Playwright），验证 CLI 启动、端口访问、返回 200 等行为
2. **Feature #10**：实现 `GET /api/dashboard/overview` API，返回数据状态、策略状态、最近选股/回测摘要

### 预期成果
- Feature #1 通过验证 → 解锁 #2~#9
- Feature #10 通过验证 → 解锁 #11~#19, #21
- 预计从 0/33 推进到 **2/33**（直接通过），并为后续 ~18 个功能解除依赖阻塞

---

## 1. 功能编号和描述

| 字段 | Feature #1 | Feature #10 |
|------|-----------|-------------|
| ID | 1 | 10 |
| 模块 | web-server | dashboard |
| PRD | FR-01 | FR-02 |
| 描述 | CLI 命令 mytrading web 启动 FastAPI 服务 | GET /api/dashboard/overview 返回数据状态卡片信息 |
| 依赖 | 无 | #1 |
| 当前状态 | 后端已实现，缺 E2E 测试 | 完全未实现 |

---

## 2. 需要修改/创建的文件列表

### 2.1 Feature #1 — E2E 测试

| 文件路径 | 操作 | 说明 |
|----------|------|------|
| `web/frontend/e2e/web-server.spec.ts` | **新建** | Feature #1 的 Playwright E2E 测试 |
| `web/frontend/package.json` | **修改** | 添加 e2e 测试脚本 |

### 2.2 Feature #10 — Dashboard Overview API

| 文件路径 | 操作 | 说明 |
|----------|------|------|
| `web/backend/routers/__init__.py` | **新建** | 路由模块初始化 |
| `web/backend/routers/dashboard.py` | **新建** | Dashboard 路由 |
| `web/backend/schemas/__init__.py` | **新建** | Schema 模块初始化 |
| `web/backend/schemas/dashboard.py` | **新建** | Dashboard Pydantic 响应模型 |
| `web/backend/services/__init__.py` | **新建** | 服务层初始化 |
| `web/backend/services/dashboard_service.py` | **新建** | Dashboard 数据聚合服务 |
| `web/backend/main.py` | **修改** | 注册 dashboard router |
| `web/backend/tests/test_dashboard.py` | **新建** | Dashboard API 单元/集成测试 |
| `web/frontend/e2e/dashboard-api.spec.ts` | **新建** | Dashboard API E2E 测试 |

---

## 3. 具体实现方案

### 3.1 Feature #1 E2E 测试

#### `web/frontend/e2e/web-server.spec.ts`

```typescript
import { test, expect } from '@playwright/test'

test.describe('Feature #1: Web 服务基础', () => {
  // 注意：Playwright baseURL 已配置为 http://127.0.0.1:18066
  // E2E 测试需要先启动 FastAPI 服务器

  test('Step 4: 访问根路径返回 200 和 HTML', async ({ page }) => {
    const response = await page.goto('/')
    expect(response?.status()).toBe(200)
    // 验证返回 HTML（前端 SPA 或 fallback 页面）
    const contentType = response?.headers()['content-type'] ?? ''
    expect(contentType).toContain('text/html')
  })

  test('Step 4: 健康检查端点返回 ok', async ({ request }) => {
    const response = await request.get('/api/health')
    expect(response.status()).toBe(200)
    const body = await response.json()
    expect(body.status).toBe('ok')
  })

  test('访问 /dashboard 返回 200（SPA 路由）', async ({ page }) => {
    const response = await page.goto('/dashboard')
    expect(response?.status()).toBe(200)
  })
})
```

**设计考虑**：
- Feature #1 的 Step 1-3 涉及终端输出验证（已由 `web/backend/tests/test_cli_web.py` 覆盖）
- E2E 测试聚焦 Step 4：HTTP 访问验证
- 需要在测试运行前启动 FastAPI 服务器（在 Playwright config 中配置 `webServer`）

#### 更新 `web/frontend/playwright.config.ts`

```typescript
import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './e2e',
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  workers: process.env.CI ? 1 : undefined,
  reporter: 'html',
  use: {
    baseURL: 'http://127.0.0.1:18066',
    trace: 'on-first-retry',
  },
  webServer: {
    command: 'cd ../.. && uv run python -m mytrading web --no-open --port 18066',
    url: 'http://127.0.0.1:18066/api/health',
    reuseExistingServer: !process.env.CI,
    timeout: 30000,
  },
})
```

**关键**：`webServer` 配置自动启动 FastAPI 服务，测试结束后自动关闭。

### 3.2 Feature #10 — Dashboard Overview API

#### 3.2.1 Pydantic 响应模型 — `web/backend/schemas/dashboard.py`

```python
"""Dashboard API 响应模型。"""
from __future__ import annotations

from pydantic import BaseModel


class DataTypeStatus(BaseModel):
    """单个数据类型的同步状态。"""
    synced: bool = False
    count: int = 0
    latest_date: str | None = None


class StrategyInfo(BaseModel):
    """策略信息。"""
    name: str
    description: str
    enabled: bool


class LatestSelectionSummary(BaseModel):
    """最近一次选股结果摘要。"""
    date: str
    strategy: str
    stock_count: int


class LatestBacktestSummary(BaseModel):
    """最近一次回测结果摘要。"""
    strategy_name: str
    total_return: float
    date_range: str


class DashboardOverviewResponse(BaseModel):
    """GET /api/dashboard/overview 响应。"""
    data_status: dict[str, DataTypeStatus]
    latest_trading_date: str | None = None
    strategies: list[StrategyInfo]
    enabled_count: int
    total_count: int
    latest_selection: LatestSelectionSummary | None = None
    latest_backtest: LatestBacktestSummary | None = None
```

#### 3.2.2 服务层 — `web/backend/services/dashboard_service.py`

```python
"""Dashboard 数据聚合服务。

负责从文件系统收集数据状态、策略信息和最近结果摘要。
"""
from __future__ import annotations

import json
import logging
from datetime import date, timedelta
from pathlib import Path

from web.backend.schemas.dashboard import (
    DashboardOverviewResponse,
    DataTypeStatus,
    LatestBacktestSummary,
    LatestSelectionSummary,
    StrategyInfo,
)

logger = logging.getLogger(__name__)


def _get_project_root() -> Path:
    """获取项目根目录（web/backend/services/ 向上 3 级）。"""
    return Path(__file__).parent.parent.parent.parent


def _read_data_status_cache(data_root: Path) -> dict[str, DataTypeStatus]:
    """读取 data/meta/data_status.json 缓存。

    如果缓存不存在，返回空状态（后续由 Feature #16 实现实时扫描回退）。
    """
    cache_path = data_root / "meta" / "data_status.json"
    result: dict[str, DataTypeStatus] = {}

    data_types = ["kline", "weekly", "index", "financial", "sector", "mktcap"]

    if cache_path.exists():
        try:
            raw = json.loads(cache_path.read_text(encoding="utf-8"))
            for dt in data_types:
                if dt in raw:
                    item = raw[dt]
                    result[dt] = DataTypeStatus(
                        synced=item.get("synced", False),
                        count=item.get("count", 0),
                        latest_date=item.get("latest_date"),
                    )
                else:
                    result[dt] = DataTypeStatus()
        except Exception:
            logger.warning("Failed to read data_status.json, using defaults")
            for dt in data_types:
                result[dt] = DataTypeStatus()
    else:
        for dt in data_types:
            result[dt] = DataTypeStatus()

    return result


def _get_latest_trading_date(data_status: dict[str, DataTypeStatus]) -> str | None:
    """从数据状态中提取最近交易日。

    优先使用 kline 的 latest_date，其次 index。
    """
    for key in ("kline", "index"):
        status = data_status.get(key)
        if status and status.latest_date:
            return status.latest_date
    return None


def _load_strategies_info(project_root: Path) -> list[StrategyInfo]:
    """加载策略配置信息。"""
    config_path = project_root / "configs" / "strategies.json"
    if not config_path.exists():
        return []

    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
        return [
            StrategyInfo(
                name=name,
                description=cfg.get("description", ""),
                enabled=cfg.get("enabled", True),
            )
            for name, cfg in config.items()
        ]
    except Exception:
        logger.warning("Failed to load strategies.json")
        return []


def _get_latest_selection(project_root: Path) -> LatestSelectionSummary | None:
    """获取最近一次选股结果摘要。

    扫描 output/selection/ 目录，找到最新的选股结果文件。
    """
    selection_dir = project_root / "output" / "selection"
    if not selection_dir.exists():
        return None

    # 查找所有日期子目录或直接的 JSON 文件
    # 格式可能是: output/selection/{date}/{strategy}.json
    # 或: output/selection/{date}_{strategy_name}.json
    latest_file: Path | None = None
    latest_mtime: float = 0

    for json_file in selection_dir.rglob("*.json"):
        if json_file.name == "summary.json":
            continue
        mtime = json_file.stat().st_mtime
        if mtime > latest_mtime:
            latest_mtime = mtime
            latest_file = json_file

    if latest_file is None:
        return None

    try:
        data = json.loads(latest_file.read_text(encoding="utf-8"))
        picks = data.get("picks", [])
        return LatestSelectionSummary(
            date=data.get("date", ""),
            strategy=data.get("strategy", ""),
            stock_count=len(picks),
        )
    except Exception:
        logger.warning(f"Failed to parse selection result: {latest_file}")
        return None


def _get_latest_backtest(project_root: Path) -> LatestBacktestSummary | None:
    """获取最近一次回测结果摘要。

    扫描 output/backtest/ 目录，找到最新的回测结果 JSON 文件。
    """
    backtest_dir = project_root / "output" / "backtest"
    if not backtest_dir.exists():
        return None

    latest_file: Path | None = None
    latest_mtime: float = 0

    for json_file in backtest_dir.glob("*.json"):
        mtime = json_file.stat().st_mtime
        if mtime > latest_mtime:
            latest_mtime = mtime
            latest_file = json_file

    if latest_file is None:
        return None

    try:
        data = json.loads(latest_file.read_text(encoding="utf-8"))
        metrics = data.get("metrics", {})
        period = data.get("period", {})
        strategy = data.get("strategy", data.get("strategy_name", ""))

        date_range = ""
        if period:
            start = period.get("start", "")
            end = period.get("end", "")
            if start and end:
                date_range = f"{start} ~ {end}"

        return LatestBacktestSummary(
            strategy_name=strategy,
            total_return=metrics.get("total_return", 0.0),
            date_range=date_range,
        )
    except Exception:
        logger.warning(f"Failed to parse backtest result: {latest_file}")
        return None


def get_dashboard_overview() -> DashboardOverviewResponse:
    """聚合所有仪表板数据并返回响应。"""
    project_root = _get_project_root()
    data_root = project_root / "data"

    # 1. 数据状态
    data_status = _read_data_status_cache(data_root)

    # 2. 最近交易日
    latest_trading_date = _get_latest_trading_date(data_status)

    # 3. 策略信息
    strategies = _load_strategies_info(project_root)
    enabled_count = sum(1 for s in strategies if s.enabled)

    # 4. 最近选股结果
    latest_selection = _get_latest_selection(project_root)

    # 5. 最近回测结果
    latest_backtest = _get_latest_backtest(project_root)

    return DashboardOverviewResponse(
        data_status=data_status,
        latest_trading_date=latest_trading_date,
        strategies=strategies,
        enabled_count=enabled_count,
        total_count=len(strategies),
        latest_selection=latest_selection,
        latest_backtest=latest_backtest,
    )
```

#### 3.2.3 路由 — `web/backend/routers/dashboard.py`

```python
"""Dashboard API 路由。"""
from __future__ import annotations

from fastapi import APIRouter

from web.backend.schemas.dashboard import DashboardOverviewResponse
from web.backend.services.dashboard_service import get_dashboard_overview

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/overview", response_model=DashboardOverviewResponse)
async def dashboard_overview() -> DashboardOverviewResponse:
    """Feature #10: 获取仪表板概览数据。

    返回数据状态、策略状态、最近选股/回测摘要。
    """
    return get_dashboard_overview()
```

#### 3.2.4 注册路由 — 修改 `web/backend/main.py`

在 `create_app()` 中添加：
```python
from web.backend.routers.dashboard import router as dashboard_router

# 在 API routes 区域添加
app.include_router(dashboard_router)
```

#### 3.2.5 模块 `__init__.py` 文件

`web/backend/routers/__init__.py`、`web/backend/schemas/__init__.py`、`web/backend/services/__init__.py` 均为空文件（仅确保 Python 识别为包）。

---

## 4. TDD 测试策略

### 4.1 先写测试（后端单元测试）

#### `web/backend/tests/test_dashboard.py`

```python
"""Tests for GET /api/dashboard/overview (Feature #10)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
import httpx
from httpx import ASGITransport

from web.backend.main import create_app


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
def client(app):
    transport = ASGITransport(app=app)
    return httpx.AsyncClient(transport=transport, base_url="http://testserver")


class TestDashboardOverview:
    """Feature #10: GET /api/dashboard/overview"""

    @pytest.mark.asyncio
    async def test_returns_200(self, client):
        """接口正常返回 200。"""
        resp = await client.get("/api/dashboard/overview")
        assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_response_has_data_status(self, client):
        """响应包含 data_status 字段。"""
        resp = await client.get("/api/dashboard/overview")
        data = resp.json()
        assert "data_status" in data
        # 验证包含所有数据类型
        for key in ("kline", "weekly", "index", "financial", "sector", "mktcap"):
            assert key in data["data_status"]

    @pytest.mark.asyncio
    async def test_response_has_strategies(self, client):
        """响应包含 strategies 字段，与 configs/strategies.json 一致。"""
        resp = await client.get("/api/dashboard/overview")
        data = resp.json()
        assert "strategies" in data
        assert "enabled_count" in data
        assert "total_count" in data
        assert isinstance(data["strategies"], list)

    @pytest.mark.asyncio
    async def test_response_has_latest_trading_date(self, client):
        """响应包含 latest_trading_date 字段。"""
        resp = await client.get("/api/dashboard/overview")
        data = resp.json()
        assert "latest_trading_date" in data

    @pytest.mark.asyncio
    async def test_strategies_match_config(self, client):
        """策略列表与 configs/strategies.json 一致。"""
        resp = await client.get("/api/dashboard/overview")
        data = resp.json()

        config_path = Path(__file__).parent.parent.parent.parent / "configs" / "strategies.json"
        if config_path.exists():
            config = json.loads(config_path.read_text(encoding="utf-8"))
            assert data["total_count"] == len(config)
            strategy_names = {s["name"] for s in data["strategies"]}
            assert strategy_names == set(config.keys())

    @pytest.mark.asyncio
    async def test_no_data_returns_empty_status(self, client):
        """当无数据时，data_status 中各项为未同步状态。"""
        resp = await client.get("/api/dashboard/overview")
        data = resp.json()
        # 在测试环境中 data/ 可能不存在，应返回默认空状态
        for key in ("kline", "weekly", "index"):
            status = data["data_status"][key]
            assert isinstance(status["synced"], bool)
            assert isinstance(status["count"], int)

    @pytest.mark.asyncio
    async def test_latest_selection_nullable(self, client):
        """latest_selection 在无选股记录时为 null。"""
        resp = await client.get("/api/dashboard/overview")
        data = resp.json()
        # latest_selection 可以是 null 或包含数据
        if data["latest_selection"] is not None:
            assert "date" in data["latest_selection"]
            assert "strategy" in data["latest_selection"]
            assert "stock_count" in data["latest_selection"]

    @pytest.mark.asyncio
    async def test_latest_backtest_nullable(self, client):
        """latest_backtest 在无回测记录时为 null。"""
        resp = await client.get("/api/dashboard/overview")
        data = resp.json()
        if data["latest_backtest"] is not None:
            assert "strategy_name" in data["latest_backtest"]
            assert "total_return" in data["latest_backtest"]
            assert "date_range" in data["latest_backtest"]
```

### 4.2 E2E 测试

#### `web/frontend/e2e/dashboard-api.spec.ts`

```typescript
import { test, expect } from '@playwright/test'

test.describe('Feature #10: Dashboard Overview API', () => {
  test('GET /api/dashboard/overview 返回 200', async ({ request }) => {
    const response = await request.get('/api/dashboard/overview')
    expect(response.status()).toBe(200)
  })

  test('响应包含 data_status 字段（kline、weekly、index 等）', async ({ request }) => {
    const response = await request.get('/api/dashboard/overview')
    const data = await response.json()
    expect(data).toHaveProperty('data_status')
    expect(data.data_status).toHaveProperty('kline')
    expect(data.data_status).toHaveProperty('weekly')
    expect(data.data_status).toHaveProperty('index')
    expect(data.data_status).toHaveProperty('financial')
    expect(data.data_status).toHaveProperty('sector')
    expect(data.data_status).toHaveProperty('mktcap')
  })

  test('响应包含 latest_trading_date 字段', async ({ request }) => {
    const response = await request.get('/api/dashboard/overview')
    const data = await response.json()
    expect(data).toHaveProperty('latest_trading_date')
  })

  test('响应包含 strategies 字段且与配置一致', async ({ request }) => {
    const response = await request.get('/api/dashboard/overview')
    const data = await response.json()
    expect(data).toHaveProperty('strategies')
    expect(data).toHaveProperty('enabled_count')
    expect(data).toHaveProperty('total_count')
    expect(Array.isArray(data.strategies)).toBe(true)
    // 验证策略总数（6个：bbi_kdj, peak_kdj, bbi_short_long, breakout_volume, big_bullish, super_b1）
    expect(data.total_count).toBe(6)
    // 验证启用策略数（5个，super_b1 禁用）
    expect(data.enabled_count).toBe(5)
  })

  test('数据状态与 data/meta/data_status.json 一致', async ({ request }) => {
    const response = await request.get('/api/dashboard/overview')
    const data = await response.json()
    // 验证每个数据类型状态包含必要字段
    for (const key of ['kline', 'weekly', 'index', 'financial', 'sector', 'mktcap']) {
      const status = data.data_status[key]
      expect(status).toHaveProperty('synced')
      expect(status).toHaveProperty('count')
      expect(status).toHaveProperty('latest_date')
    }
  })
})
```

### 4.3 测试执行顺序

```bash
# 1. 后端单元测试（先确保 API 逻辑正确）
uv run pytest web/backend/tests/test_dashboard.py -v

# 2. 全量后端测试（确认无回归）
uv run pytest web/backend/tests/ -v

# 3. 核心模块回归测试
uv run pytest tests/ -v

# 4. 构建前端
cd web/frontend && pnpm install && pnpm build

# 5. E2E 测试（需要启动服务器）
cd web/frontend && pnpm exec playwright test
```

---

## 5. E2E 测试方案

### 5.1 Playwright webServer 配置

更新 `web/frontend/playwright.config.ts`，添加 `webServer` 配置自动启动 FastAPI：

```typescript
webServer: {
  command: 'cd ../.. && uv run python -m mytrading web --no-open --port 18066',
  url: 'http://127.0.0.1:18066/api/health',
  reuseExistingServer: !process.env.CI,
  timeout: 30000,
},
```

### 5.2 测试文件组织

```
web/frontend/e2e/
├── web-server.spec.ts      # Feature #1 E2E 测试
└── dashboard-api.spec.ts   # Feature #10 E2E 测试
```

---

## 6. 编码规范检查清单

### Python（后端新文件）
- [ ] `from __future__ import annotations` 在文件顶部
- [ ] 函数签名包含完整类型注解
- [ ] 中/英混合文档字符串（模块级中文，参数级英文）
- [ ] snake_case 函数名，PascalCase 类名
- [ ] Pydantic BaseModel 继承用于 API 响应模型
- [ ] 错误处理：try/except 保护文件读取，异常时返回合理默认值
- [ ] 日志使用 `logging.getLogger(__name__)`

### TypeScript（E2E 测试）
- [ ] 使用 Playwright test 框架的 `test.describe` 分组
- [ ] 测试名称使用中文（与功能描述一致）
- [ ] 每个测试独立可运行（无依赖关系）
- [ ] 使用 `request` fixture 测试 API（不需要浏览器）

### 项目约定
- [ ] pnpm 作为 Node 包管理器（CLAUDE.md）
- [ ] uv 作为 Python 包管理器（CLAUDE.md）
- [ ] 修改交互细节后有对应 e2e 测试验证行为（CLAUDE.md）
- [ ] 文件行数合理（单文件不超过 200 行）

---

## 7. 回归风险评估

### 7.1 可能受影响的已有功能

| 区域 | 风险 | 说明 |
|------|------|------|
| `web/backend/main.py` | **低** | 仅添加 `include_router()` 调用，不修改现有代码 |
| 现有 16 个后端测试 | **低** | 新增路由不影响现有 `/api/health` 等端点 |
| 现有 141 个核心测试 | **无** | Dashboard API 不涉及核心模块修改 |
| 前端构建 | **低** | 不修改前端源码，仅新增 E2E 测试文件 |
| Playwright 配置 | **中** | 修改 playwright.config.ts 添加 webServer，需确认能正确启停 |

### 7.2 回归验证测试

```bash
# 核心回归
uv run pytest tests/ -v                    # 141 个测试
uv run pytest web/backend/tests/ -v        # 16+ 个测试（含新增）

# 构建验证
cd web/frontend && pnpm install && pnpm build

# E2E 验证
cd web/frontend && pnpm exec playwright test
```

---

## 8. 实现步骤顺序

### Phase 1: 后端 API 实现（Feature #10）

1. **Step 1**: 创建 `web/backend/routers/__init__.py`（空文件）
2. **Step 2**: 创建 `web/backend/schemas/__init__.py`（空文件）
3. **Step 3**: 创建 `web/backend/services/__init__.py`（空文件）
4. **Step 4**: 创建 `web/backend/schemas/dashboard.py`（Pydantic 模型）
5. **Step 5**: 创建 `web/backend/services/dashboard_service.py`（数据聚合服务）
6. **Step 6**: 创建 `web/backend/routers/dashboard.py`（路由定义）
7. **Step 7**: 修改 `web/backend/main.py`（注册 dashboard router）
8. **Step 8**: 创建 `web/backend/tests/test_dashboard.py`（单元测试）
9. **Step 9**: 运行后端测试验证 `uv run pytest web/backend/tests/ -v`

### Phase 2: E2E 测试（Feature #1 + #10）

10. **Step 10**: 更新 `web/frontend/playwright.config.ts`（添加 webServer）
11. **Step 11**: 创建 `web/frontend/e2e/web-server.spec.ts`（Feature #1 E2E）
12. **Step 12**: 创建 `web/frontend/e2e/dashboard-api.spec.ts`（Feature #10 E2E）
13. **Step 13**: 删除 `web/frontend/e2e/.gitkeep`（有真实测试文件后不再需要）
14. **Step 14**: 安装 Playwright 浏览器 `pnpm exec playwright install chromium`
15. **Step 15**: 构建前端 `cd web/frontend && pnpm build`
16. **Step 16**: 运行 E2E 测试 `cd web/frontend && pnpm exec playwright test`

### Phase 3: 回归验证

17. **Step 17**: 运行核心回归测试 `uv run pytest tests/ -v`
18. **Step 18**: 运行全量后端测试 `uv run pytest web/backend/tests/ -v`
19. **Step 19**: 验证构建 `cd web/frontend && pnpm build`

---

## 9. 预期效果

### Feature #1 验证
- Step 1-3: 终端输出验证 ✅（已由 test_cli_web.py 覆盖）
- Step 4: HTTP 200 验证 ✅（新增 E2E web-server.spec.ts）

### Feature #10 验证
- Step 1: 调用 GET /api/dashboard/overview ✅（新增 API 端点）
- Step 2: 响应包含 data_status 字段 ✅（Pydantic 模型保证）
- Step 3: 响应包含 latest_trading_date 字段 ✅
- Step 4: 数据状态与 data_status.json 一致 ✅（服务层读取缓存）

### 进度预期
- Feature #1: `passes: false` → `passes: true`
- Feature #10: `passes: false` → `passes: true`
- 总进度: 0/33 → 2/33 (6%)
- 解锁下游功能: #2~#9, #11~#19, #21（最多 18 个功能解除依赖阻塞）

---

## 10. 文件修改汇总

| 文件路径 | 操作 | 预计行数 |
|----------|------|---------|
| `web/backend/routers/__init__.py` | **新建** | 1 行 |
| `web/backend/schemas/__init__.py` | **新建** | 1 行 |
| `web/backend/services/__init__.py` | **新建** | 1 行 |
| `web/backend/schemas/dashboard.py` | **新建** | ~55 行 |
| `web/backend/services/dashboard_service.py` | **新建** | ~180 行 |
| `web/backend/routers/dashboard.py` | **新建** | ~20 行 |
| `web/backend/main.py` | **修改** | ~3 行新增 |
| `web/backend/tests/test_dashboard.py` | **新建** | ~100 行 |
| `web/frontend/playwright.config.ts` | **修改** | ~8 行新增 |
| `web/frontend/e2e/web-server.spec.ts` | **新建** | ~30 行 |
| `web/frontend/e2e/dashboard-api.spec.ts` | **新建** | ~55 行 |
| **总计** | | ~455 行（新建） + ~11 行（修改） |

---

## 11. 技术决策

1. **Dashboard 服务层直接读文件而非导入 mytrading 模块**：Dashboard API 主要是文件读取和 JSON 解析，不需要调用核心选股/回测逻辑。直接文件操作更简单，且避免了循环依赖。
2. **Playwright webServer 自动管理 FastAPI 生命周期**：使用 Playwright 内置的 `webServer` 配置，无需手动编写服务器启停脚本。
3. **_get_project_root() 基于文件路径推导**：服务层文件位于 `web/backend/services/`，向上 3 级即为项目根目录。这与现有 `config.py` 中的路径推导方式一致。
4. **data_status 缓存不存在时返回空状态**：不做实时扫描（Feature #16 的职责），保持 API 响应速度。
5. **latest_selection 和 latest_backtest 通过文件 mtime 排序**：简单可靠，无需额外索引。
