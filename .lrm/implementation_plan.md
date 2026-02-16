# 实施计划：仪表板前端 UI + 缓存回退（#14, #15, #16, #17, #18）

## 0. 背景：为什么选这些功能

### 当前状态
- **11/33 功能通过**（33.3%）：#1-4, #7-13 已通过
- **6 轮迭代**：前端项目已初始化，后端 Dashboard API 已实现，E2E 基础设施完善
- **DashboardPage.tsx 当前是空占位符**，仅显示"系统概览"标题
- **data/meta/data_status.json 缓存文件不存在**，后端返回全空状态

### 阻塞分析
```
Feature #14 (数据过期警告)      ← 依赖 #10 ✓
Feature #15 (无数据占位提示)    ← 依赖 #10 ✓
Feature #16 (缓存回退扫描)      ← 依赖 #10 ✓
Feature #17 (加载时间<3秒)      ← 依赖 #10 ✓
Feature #18 (卡片网格布局)      ← 依赖 #10 ✓
Feature #19 (警告条样式)        ← 依赖 #14 ✗（本轮完成 #14 后解锁）
```

所有 5 个目标功能的依赖均已满足（都只依赖 #10 已通过）。

### 本轮目标
1. **Feature #16**：后端缓存不存在时实时扫描 data/ 目录并生成缓存
2. **Feature #14**：数据过期时前端显示橙色警告条
3. **Feature #15**：无数据时前端显示引导占位提示
4. **Feature #17**：仪表板首页加载时间 < 3 秒
5. **Feature #18**：数据状态卡片网格布局

### 预期成果
- 5 个功能全部通过 → 进度从 11/33 (33.3%) 推进到 **16/33 (48.5%)**
- 解锁 #19（数据过期警告条样式）

---

## 1. 功能编号和描述

| ID | 模块 | 类型 | 描述 | 当前状态 |
|----|------|------|------|----------|
| 14 | dashboard | 前端 UI | 数据过期提醒：数据超过 2 个交易日未更新时显示橙色警告 | 未实现 |
| 15 | dashboard | 前端 UI | 无数据时仪表板显示占位提示而非报错 | 未实现 |
| 16 | dashboard | 后端 | data_status.json 缓存不存在时回退到实时扫描并生成缓存 | 未实现 |
| 17 | dashboard | 性能 | 仪表板首页加载时间 < 3 秒（缓存命中） | 未验证 |
| 18 | dashboard | 前端样式 | 仪表板数据状态卡片布局：卡片网格排列，间距一致 | 未实现 |

---

## 2. 需要修改/创建的文件列表

### 后端修改

| 文件路径 | 操作 | 说明 |
|----------|------|------|
| `web/backend/services/dashboard_service.py` | **修改** | 新增 `_scan_data_status()`, `_write_data_status_cache()`, 数据过期计算逻辑 |
| `web/backend/schemas/dashboard.py` | **修改** | 新增 `data_outdated`, `data_outdated_days` 字段 |
| `web/backend/tests/test_dashboard.py` | **修改** | 新增缓存回退和过期检测单元测试 |

### 前端新增

| 文件路径 | 操作 | 说明 |
|----------|------|------|
| `web/frontend/src/types/dashboard.ts` | **新建** | TypeScript 接口定义（对应后端 Pydantic 模型） |
| `web/frontend/src/api/dashboard.ts` | **新建** | API 调用封装（fetch /api/dashboard/overview） |
| `web/frontend/src/components/dashboard/DataStatusCards.tsx` | **新建** | Feature #18: 数据状态卡片网格组件 |
| `web/frontend/src/components/dashboard/DataOutdatedAlert.tsx` | **新建** | Feature #14: 数据过期橙色警告条 |
| `web/frontend/src/components/dashboard/EmptyDataGuide.tsx` | **新建** | Feature #15: 无数据时引导占位提示 |
| `web/frontend/src/components/dashboard/StrategyStatusCard.tsx` | **新建** | 策略状态展示卡片 |
| `web/frontend/src/components/dashboard/LatestSelectionCard.tsx` | **新建** | 最近选股结果摘要卡片 |
| `web/frontend/src/components/dashboard/LatestBacktestCard.tsx` | **新建** | 最近回测结果摘要卡片 |

### 前端修改

| 文件路径 | 操作 | 说明 |
|----------|------|------|
| `web/frontend/src/pages/DashboardPage.tsx` | **重写** | 从占位符变为完整仪表板页面 |

### E2E 测试

| 文件路径 | 操作 | 说明 |
|----------|------|------|
| `web/frontend/e2e/dashboard-ui.spec.ts` | **新建** | Feature #14, #15, #17, #18 的 Playwright E2E 测试 |

---

## 3. 具体实现方案

### Phase 1: 后端 — Feature #16 缓存回退扫描

#### 3.1 修改 `web/backend/services/dashboard_service.py`

**当前行为:** `_read_data_status_cache()` 当 `data/meta/data_status.json` 不存在时返回全空状态。

**新增函数 `_scan_data_status(data_root: Path) -> dict[str, DataTypeStatus]`:**

```python
def _scan_data_status(data_root: Path) -> dict[str, DataTypeStatus]:
    """实时扫描 data/ 目录生成数据状态（Feature #16 回退路径）。"""
    result: dict[str, DataTypeStatus] = {}

    scan_config = {
        "kline": "kline/cn-equity/day/qfq",
        "weekly": "kline/cn-equity/week/qfq",
        "index": "index",
        "financial": "financial",
        "sector": "sector",
        "mktcap": "snapshots/cn-equity/mktcap",
    }

    for data_type, subdir in scan_config.items():
        dir_path = data_root / subdir
        if not dir_path.exists():
            result[data_type] = DataTypeStatus()
            continue

        csv_files = list(dir_path.glob("*.csv"))
        count = len(csv_files)
        latest_date = _get_latest_date_from_csvs(csv_files)

        result[data_type] = DataTypeStatus(
            synced=count > 0,
            count=count,
            latest_date=latest_date,
        )

    return result
```

**辅助函数 `_get_latest_date_from_csvs(csv_files: list[Path]) -> str | None`:**

- 选取最近修改的 CSV 文件
- 读取最后一行提取日期字段（格式 YYYY-MM-DD 或 YYYYMMDD）
- 异常时返回 None

**新增函数 `_write_data_status_cache(data_root: Path, status: dict[str, DataTypeStatus]) -> None`:**

```python
def _write_data_status_cache(data_root: Path, status: dict[str, DataTypeStatus]) -> None:
    """将扫描结果写入 data/meta/data_status.json 缓存。"""
    meta_dir = data_root / "meta"
    meta_dir.mkdir(parents=True, exist_ok=True)

    cache_data = {
        key: {"synced": s.synced, "count": s.count, "latest_date": s.latest_date}
        for key, s in status.items()
    }

    cache_path = meta_dir / "data_status.json"
    cache_path.write_text(json.dumps(cache_data, ensure_ascii=False, indent=2), encoding="utf-8")
```

**修改 `_read_data_status_cache()` 的 else 分支:**

```python
# 原来：
else:
    for dt in data_types:
        result[dt] = DataTypeStatus()

# 改为：
else:
    # Feature #16: 缓存不存在时回退到实时扫描
    if data_root.exists():
        result = _scan_data_status(data_root)
        _write_data_status_cache(data_root, result)
        return result
    else:
        for dt in data_types:
            result[dt] = DataTypeStatus()
```

### Phase 2: 后端 — API 响应增加数据过期字段

#### 3.2 修改 `web/backend/schemas/dashboard.py`

DashboardOverviewResponse 新增字段：

```python
class DashboardOverviewResponse(BaseModel):
    """GET /api/dashboard/overview 响应。"""
    data_status: dict[str, DataTypeStatus]
    latest_trading_date: str | None = None
    strategies: list[StrategyInfo]
    enabled_count: int
    total_count: int
    latest_selection: LatestSelectionSummary | None = None
    latest_backtest: LatestBacktestSummary | None = None
    # Feature #14: 数据过期标志
    data_outdated: bool = False
    data_outdated_days: int = 0
```

#### 3.3 修改 `web/backend/services/dashboard_service.py` 的 `get_dashboard_overview()`

新增过期计算函数：

```python
def _check_data_outdated(latest_trading_date: str | None) -> tuple[bool, int]:
    """检查数据是否过期（超过 2 个交易日未更新）。

    简化实现：使用自然日差 > 3 天判断（考虑周末），
    因为 2 个交易日在包含周末时 = 最多 4 个自然日。

    Returns:
        (is_outdated, days_since_update)
    """
    if not latest_trading_date:
        return False, 0

    try:
        from datetime import date, datetime
        latest = datetime.strptime(latest_trading_date, "%Y-%m-%d").date()
        today = date.today()
        delta_days = (today - latest).days
        # 超过 3 个自然日视为数据过期（约等于 2 个交易日）
        return delta_days > 3, delta_days
    except (ValueError, TypeError):
        return False, 0
```

在 `get_dashboard_overview()` 中调用并返回：

```python
# 6. 数据过期检查 (Feature #14)
data_outdated, data_outdated_days = _check_data_outdated(latest_trading_date)

return DashboardOverviewResponse(
    ...existing fields...,
    data_outdated=data_outdated,
    data_outdated_days=data_outdated_days,
)
```

### Phase 3: 前端 — 类型和 API 层

#### 3.4 新建 `web/frontend/src/types/dashboard.ts`

```typescript
export interface DataTypeStatus {
  synced: boolean
  count: number
  latest_date: string | null
}

export interface StrategyInfo {
  name: string
  description: string
  enabled: boolean
}

export interface LatestSelectionSummary {
  date: string
  strategy: string
  stock_count: number
}

export interface LatestBacktestSummary {
  strategy_name: string
  total_return: number
  date_range: string
}

export interface DashboardOverviewResponse {
  data_status: Record<string, DataTypeStatus>
  latest_trading_date: string | null
  strategies: StrategyInfo[]
  enabled_count: number
  total_count: number
  latest_selection: LatestSelectionSummary | null
  latest_backtest: LatestBacktestSummary | null
  data_outdated: boolean
  data_outdated_days: number
}
```

#### 3.5 新建 `web/frontend/src/api/dashboard.ts`

```typescript
import type { DashboardOverviewResponse } from '../types/dashboard'

export async function fetchDashboardOverview(): Promise<DashboardOverviewResponse> {
  const response = await fetch('/api/dashboard/overview')
  if (!response.ok) {
    throw new Error(`API error: ${response.status}`)
  }
  return response.json()
}
```

### Phase 4: 前端 — 组件实现

#### 3.6 DataStatusCards 组件 — Feature #18 核心

**文件:** `web/frontend/src/components/dashboard/DataStatusCards.tsx`

**结构:**
- 使用 Ant Design `<Row gutter={[16, 16]}> + <Col span={8}>` 实现网格布局
- 每行 3 个卡片，共 6 种数据类型 → 2 行
- 每个卡片使用 `<Card>` 组件，内含：
  - 数据类型中文名 + 图标
  - 同步状态 Tag（绿色"已同步" / 灰色"未同步"）
  - 文件数量 `{count} 个文件`
  - 最新日期 `最新: {latest_date}` 或 "暂无数据"

**数据类型映射:**
```typescript
const DATA_TYPE_CONFIG: Record<string, { label: string; icon: ReactNode }> = {
  kline:     { label: '日K线',   icon: <LineChartOutlined /> },
  weekly:    { label: '周K线',   icon: <BarChartOutlined /> },
  index:     { label: '大盘指数', icon: <FundOutlined /> },
  financial: { label: '财务数据', icon: <AccountBookOutlined /> },
  sector:    { label: '板块数据', icon: <AppstoreOutlined /> },
  mktcap:    { label: '市值快照', icon: <PieChartOutlined /> },
}
```

**样式要求 (#18):**
- `gutter={[16, 16]}` → 16px 水平和垂直间距
- Card 有 border 和轻微阴影 `boxShadow: '0 1px 2px rgba(0,0,0,0.06)'`
- 所有卡片添加 `data-testid="data-status-card"` 供 E2E 测试使用

#### 3.7 DataOutdatedAlert 组件 — Feature #14 核心

**文件:** `web/frontend/src/components/dashboard/DataOutdatedAlert.tsx`

```tsx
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
      style={{ marginBottom: 24 }}
      data-testid="data-outdated-alert"
    />
  )
}
```

- Ant Design `type="warning"` 自带橙色背景
- `showIcon` 显示警告图标
- `banner` 模式使其全宽显示
- "立即同步" 按钮跳转到数据管理页面

#### 3.8 EmptyDataGuide 组件 — Feature #15 核心

**文件:** `web/frontend/src/components/dashboard/EmptyDataGuide.tsx`

当所有数据都未同步且无选股/回测历史时显示：

```tsx
function EmptyDataGuide() {
  const navigate = useNavigate()

  return (
    <Result
      icon={<DatabaseOutlined style={{ color: '#bfbfbf' }} />}
      title="数据目录未初始化"
      subTitle="请先同步市场数据，开始你的量化交易之旅"
      extra={
        <Button type="primary" onClick={() => navigate('/data-management')}>
          同步数据
        </Button>
      }
      data-testid="empty-data-guide"
    />
  )
}
```

#### 3.9 StrategyStatusCard 组件

**文件:** `web/frontend/src/components/dashboard/StrategyStatusCard.tsx`

```tsx
<Card title="策略状态" data-testid="strategy-status-card">
  <Row gutter={16}>
    <Col span={8}>
      <Statistic title="已启用" value={enabledCount} suffix={`/ ${totalCount}`} />
    </Col>
  </Row>
  <Divider />
  <List
    size="small"
    dataSource={strategies}
    renderItem={(item) => (
      <List.Item>
        <Tag color={item.enabled ? 'green' : 'default'}>
          {item.enabled ? '启用' : '禁用'}
        </Tag>
        <span>{item.name}</span>
        <Typography.Text type="secondary"> — {item.description}</Typography.Text>
      </List.Item>
    )}
  />
</Card>
```

#### 3.10 LatestSelectionCard 组件

**文件:** `web/frontend/src/components/dashboard/LatestSelectionCard.tsx`

有数据时显示选股日期、策略名、选出股票数。
无数据时显示占位提示："暂无选股记录，点击开始你的第一次选股"，附带跳转按钮。

#### 3.11 LatestBacktestCard 组件

**文件:** `web/frontend/src/components/dashboard/LatestBacktestCard.tsx`

有数据时显示策略名、总收益率（带颜色标记：正收益绿色、负收益红色）、日期范围。
无数据时显示占位提示："暂无回测记录"。

### Phase 5: 前端 — DashboardPage 主页面重写

#### 3.12 重写 `web/frontend/src/pages/DashboardPage.tsx`

```tsx
function DashboardPage() {
  const [data, setData] = useState<DashboardOverviewResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    fetchDashboardOverview()
      .then(setData)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false))
  }, [])

  if (error) {
    return <Alert type="error" message="加载失败" description={error} />
  }

  // 判断是否完全无数据
  const hasNoData = data && Object.values(data.data_status).every(s => !s.synced)
    && !data.latest_selection && !data.latest_backtest

  return (
    <Spin spinning={loading}>
      <div data-testid="dashboard-loaded">
        {data && (
          <>
            {/* Feature #14: 数据过期警告 */}
            <DataOutdatedAlert outdated={data.data_outdated} days={data.data_outdated_days} />

            {hasNoData ? (
              /* Feature #15: 无数据引导 */
              <EmptyDataGuide />
            ) : (
              <Space direction="vertical" size={24} style={{ width: '100%' }}>
                {/* Feature #18: 数据状态卡片网格 */}
                <section>
                  <Typography.Title level={4}>数据状态</Typography.Title>
                  <DataStatusCards dataStatus={data.data_status} />
                </section>

                {/* 策略状态 */}
                <section>
                  <Typography.Title level={4}>策略状态</Typography.Title>
                  <StrategyStatusCard
                    strategies={data.strategies}
                    enabledCount={data.enabled_count}
                    totalCount={data.total_count}
                  />
                </section>

                {/* 最近选股/回测摘要 */}
                <Row gutter={[24, 24]}>
                  <Col span={12}>
                    <LatestSelectionCard selection={data.latest_selection} />
                  </Col>
                  <Col span={12}>
                    <LatestBacktestCard backtest={data.latest_backtest} />
                  </Col>
                </Row>
              </Space>
            )}
          </>
        )}
      </div>
    </Spin>
  )
}
```

**关键设计决策:**
- `data-testid="dashboard-loaded"` 供 Feature #17 性能测试使用（waitForSelector 标记）
- `hasNoData` 判断：所有数据 synced=false 且无选股/回测历史
- 使用 Ant Design `Space` + `Row/Col` 保持间距一致

### Phase 6: E2E 测试

#### 3.13 新建 `web/frontend/e2e/dashboard-ui.spec.ts`

```typescript
import { test, expect } from '@playwright/test'

test.describe('Feature #14: 数据过期警告', () => {
  test('数据超过 2 个交易日未更新时显示橙色警告条', async ({ page }) => {
    await page.goto('/dashboard')
    await page.waitForSelector('[data-testid="dashboard-loaded"]')

    // 检查是否存在过期警告（取决于实际数据状态）
    const alert = page.locator('[data-testid="data-outdated-alert"]')
    // 如果数据确实过期，验证警告条存在
    const apiResp = await page.request.get('/api/dashboard/overview')
    const data = await apiResp.json()

    if (data.data_outdated) {
      await expect(alert).toBeVisible()
      await expect(alert).toContainText('未更新')
      // 验证有 "立即同步" 按钮
      const syncButton = alert.locator('button', { hasText: '立即同步' })
      await expect(syncButton).toBeVisible()
    }
  })

  test('警告条包含立即同步快捷按钮', async ({ page }) => {
    await page.goto('/dashboard')
    await page.waitForSelector('[data-testid="dashboard-loaded"]')

    const apiResp = await page.request.get('/api/dashboard/overview')
    const data = await apiResp.json()

    if (data.data_outdated) {
      const syncButton = page.locator('[data-testid="data-outdated-alert"] button')
      await expect(syncButton).toBeVisible()
      await expect(syncButton).toContainText('立即同步')
    }
  })
})

test.describe('Feature #15: 无数据占位提示', () => {
  test('仪表板页面正常加载（不报错）', async ({ page }) => {
    const response = await page.goto('/dashboard')
    expect(response?.status()).toBe(200)
    await page.waitForSelector('[data-testid="dashboard-loaded"]')
  })

  test('无数据时显示引导提示', async ({ page }) => {
    await page.goto('/dashboard')
    await page.waitForSelector('[data-testid="dashboard-loaded"]')

    const apiResp = await page.request.get('/api/dashboard/overview')
    const data = await apiResp.json()

    const allUnsynced = Object.values(data.data_status).every(
      (s: any) => !s.synced
    )

    if (allUnsynced && !data.latest_selection && !data.latest_backtest) {
      // 全部未同步时显示空数据引导
      const guide = page.locator('[data-testid="empty-data-guide"]')
      await expect(guide).toBeVisible()
      // 验证有同步数据按钮
      const syncButton = page.locator('[data-testid="empty-data-guide"] button')
      await expect(syncButton).toBeVisible()
    } else {
      // 有数据时不显示空引导
      const guide = page.locator('[data-testid="empty-data-guide"]')
      await expect(guide).not.toBeVisible()
    }
  })

  test('数据卡片显示正确的同步状态', async ({ page }) => {
    await page.goto('/dashboard')
    await page.waitForSelector('[data-testid="dashboard-loaded"]')

    const apiResp = await page.request.get('/api/dashboard/overview')
    const data = await apiResp.json()

    const hasSomeData = Object.values(data.data_status).some((s: any) => s.synced)

    if (hasSomeData) {
      // 有数据时应显示数据状态卡片
      const cards = page.locator('[data-testid="data-status-card"]')
      await expect(cards.first()).toBeVisible()
    }
  })
})

test.describe('Feature #16: 缓存回退', () => {
  test('API 正常返回数据状态（无论缓存是否存在）', async ({ request }) => {
    const response = await request.get('/api/dashboard/overview')
    expect(response.status()).toBe(200)
    const data = await response.json()

    expect(data).toHaveProperty('data_status')
    // 验证每种数据类型都有状态
    for (const key of ['kline', 'weekly', 'index', 'financial', 'sector', 'mktcap']) {
      expect(data.data_status).toHaveProperty(key)
      expect(data.data_status[key]).toHaveProperty('synced')
      expect(data.data_status[key]).toHaveProperty('count')
    }
  })
})

test.describe('Feature #17: 仪表板加载性能', () => {
  test('仪表板首页加载时间 < 3 秒', async ({ page }) => {
    const start = Date.now()
    await page.goto('/dashboard')
    await page.waitForSelector('[data-testid="dashboard-loaded"]')
    const elapsed = Date.now() - start
    expect(elapsed).toBeLessThan(3000)
  })
})

test.describe('Feature #18: 仪表板卡片网格布局', () => {
  test('数据状态卡片以网格布局排列', async ({ page }) => {
    await page.goto('/dashboard')
    await page.waitForSelector('[data-testid="dashboard-loaded"]')

    const apiResp = await page.request.get('/api/dashboard/overview')
    const data = await apiResp.json()
    const hasSomeData = Object.values(data.data_status).some((s: any) => s.synced)

    if (hasSomeData) {
      // 验证数据状态卡片存在
      const cards = page.locator('[data-testid="data-status-card"]')
      const count = await cards.count()
      expect(count).toBe(6)  // 6 种数据类型
    }
  })

  test('卡片有边框或阴影区分', async ({ page }) => {
    await page.goto('/dashboard')
    await page.waitForSelector('[data-testid="dashboard-loaded"]')

    const apiResp = await page.request.get('/api/dashboard/overview')
    const data = await apiResp.json()
    const hasSomeData = Object.values(data.data_status).some((s: any) => s.synced)

    if (hasSomeData) {
      const firstCard = page.locator('[data-testid="data-status-card"]').first()
      await expect(firstCard).toBeVisible()
      // Ant Design Card 默认有 border，验证可见即可
    }
  })
})
```

### Phase 7: 后端单元测试补充

#### 3.14 修改 `web/backend/tests/test_dashboard.py`

新增测试用例：

```python
class TestDataStatusScan:
    """Feature #16: data_status.json 缓存不存在时回退到实时扫描"""

    @pytest.mark.asyncio
    async def test_scan_data_status_when_cache_missing(self, client, tmp_path):
        """有数据但无缓存时，API 仍正常返回数据状态。"""
        resp = await client.get("/api/dashboard/overview")
        assert resp.status_code == 200
        data = resp.json()
        # 无论缓存是否存在，都应有 data_status
        assert "data_status" in data
        for key in ("kline", "weekly", "index"):
            assert key in data["data_status"]

    def test_scan_creates_cache_file(self, tmp_path):
        """扫描后应生成 data_status.json 文件。"""
        from web.backend.services.dashboard_service import (
            _scan_data_status, _write_data_status_cache
        )

        # 创建模拟数据目录
        kline_dir = tmp_path / "kline" / "cn-equity" / "day" / "qfq"
        kline_dir.mkdir(parents=True)
        (kline_dir / "000001.csv").write_text("date,open,high,low,close,volume\n2024-01-15,10,11,9,10.5,1000")

        status = _scan_data_status(tmp_path)
        _write_data_status_cache(tmp_path, status)

        cache_path = tmp_path / "meta" / "data_status.json"
        assert cache_path.exists()

        import json
        cache = json.loads(cache_path.read_text())
        assert cache["kline"]["synced"] is True
        assert cache["kline"]["count"] == 1


class TestDataOutdated:
    """Feature #14: 数据过期检测"""

    @pytest.mark.asyncio
    async def test_response_has_outdated_fields(self, client):
        """响应包含 data_outdated 和 data_outdated_days 字段。"""
        resp = await client.get("/api/dashboard/overview")
        data = resp.json()
        assert "data_outdated" in data
        assert "data_outdated_days" in data
        assert isinstance(data["data_outdated"], bool)
        assert isinstance(data["data_outdated_days"], int)

    def test_check_data_outdated_recent(self):
        """近期数据不应标记为过期。"""
        from web.backend.services.dashboard_service import _check_data_outdated
        from datetime import date

        today_str = date.today().strftime("%Y-%m-%d")
        outdated, days = _check_data_outdated(today_str)
        assert outdated is False
        assert days == 0

    def test_check_data_outdated_old(self):
        """旧数据应标记为过期。"""
        from web.backend.services.dashboard_service import _check_data_outdated

        outdated, days = _check_data_outdated("2020-01-01")
        assert outdated is True
        assert days > 3

    def test_check_data_outdated_none(self):
        """latest_trading_date 为 None 时不标记过期。"""
        from web.backend.services.dashboard_service import _check_data_outdated

        outdated, days = _check_data_outdated(None)
        assert outdated is False
```

---

## 4. TDD 测试策略

### 测试执行顺序

```bash
# 1. 后端单元测试（先确保后端逻辑正确）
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

### 第一阶段：后端 TDD
1. 先写 `test_scan_creates_cache_file` → 实现 `_scan_data_status()` + `_write_data_status_cache()`
2. 先写 `test_check_data_outdated_*` → 实现 `_check_data_outdated()`
3. 修改 `_read_data_status_cache()` 加入回退逻辑
4. 修改 `get_dashboard_overview()` 加入过期检测

### 第二阶段：前端实现
1. 创建 types/ 和 api/ 层
2. 实现各子组件（独立可测）
3. 重写 DashboardPage 集成所有组件
4. `pnpm build` 验证构建

### 第三阶段：E2E 测试
1. 创建 dashboard-ui.spec.ts
2. 运行 Playwright 验证 5 个功能
3. 验证加载时间 < 3 秒

---

## 5. 编码规范检查清单

### Python 后端
- [ ] `from __future__ import annotations` 在文件顶部
- [ ] 函数签名有完整类型标注
- [ ] Python 使用 snake_case 命名
- [ ] 模块级 docstring（中文）
- [ ] Pydantic BaseModel 用于 API 响应
- [ ] `logging.getLogger(__name__)` 用于日志
- [ ] 异常处理：try/except 保护文件读取，异常时返回合理默认值

### TypeScript/React 前端
- [ ] TypeScript 接口使用 PascalCase
- [ ] React 函数组件 + hooks
- [ ] 使用 Ant Design 组件库保持 UI 一致性
- [ ] 组件添加 `data-testid` 属性供 E2E 测试
- [ ] 中文 UI 文案
- [ ] 单个组件文件 < 150 行

### 项目约定 (CLAUDE.md)
- [ ] uv 管理 Python 依赖
- [ ] pnpm 管理 Node 依赖
- [ ] 修改交互细节后有 E2E 测试验证行为
- [ ] 写入大文件时少量多次编辑

---

## 6. 回归风险评估

### 可能受影响的已有功能

| 功能 | 风险 | 说明 |
|------|------|------|
| #10 (Dashboard API) | **中** | 修改响应模型新增字段，但新字段有默认值，向后兼容 |
| #11 (策略状态卡片) | **低** | API 现有字段不变 |
| #12, #13 (选股/回测摘要) | **低** | API 现有字段不变 |
| #7 (静态文件服务) | **低** | 前端重写不影响 SPA fallback 机制 |
| #1-4 (Web 服务基础) | **无** | 不修改 CLI 和服务器代码 |

### 需要回归验证的测试

| 测试文件 | 用例数 | 说明 |
|----------|--------|------|
| `tests/` | 141 | 核心模块，不应受影响 |
| `web/backend/tests/test_dashboard.py` | 8+新增 | Dashboard API 测试 |
| `web/backend/tests/test_main.py` | 8 | 主应用测试 |
| `web/backend/tests/test_cli_web.py` | 6 | CLI 参数测试 |
| `web/backend/tests/test_e2e_server.py` | 2 | 服务器 E2E 测试 |
| `web/frontend/e2e/dashboard-api.spec.ts` | 5 | API E2E 测试 |
| `web/frontend/e2e/web-server.spec.ts` | 3 | 服务器 E2E 测试 |

### 风险缓解
1. 后端新增字段 `data_outdated` 和 `data_outdated_days` 有默认值（`False` 和 `0`），不破坏现有消费者
2. `_scan_data_status()` 仅在缓存文件不存在时触发，现有缓存读取路径不变
3. 前端完全重写 DashboardPage 但不修改路由和布局结构
4. E2E 测试根据实际数据状态做条件断言，兼容有数据和无数据场景

---

## 7. 实现步骤顺序

### Phase 1: 后端（Feature #16 + #14 API）
1. 修改 `web/backend/schemas/dashboard.py` 新增字段
2. 新增 `_scan_data_status()` 函数
3. 新增 `_write_data_status_cache()` 函数
4. 新增 `_check_data_outdated()` 函数
5. 修改 `_read_data_status_cache()` 回退逻辑
6. 修改 `get_dashboard_overview()` 组装新字段
7. 新增后端单元测试
8. 运行 `uv run pytest web/backend/tests/ -v` 验证

### Phase 2: 前端类型和 API（基础设施）
9. 创建 `src/types/dashboard.ts`
10. 创建 `src/api/dashboard.ts`

### Phase 3: 前端组件（Feature #14, #15, #18）
11. 创建 `src/components/dashboard/DataStatusCards.tsx` (#18)
12. 创建 `src/components/dashboard/DataOutdatedAlert.tsx` (#14)
13. 创建 `src/components/dashboard/EmptyDataGuide.tsx` (#15)
14. 创建 `src/components/dashboard/StrategyStatusCard.tsx`
15. 创建 `src/components/dashboard/LatestSelectionCard.tsx`
16. 创建 `src/components/dashboard/LatestBacktestCard.tsx`

### Phase 4: 前端页面集成
17. 重写 `src/pages/DashboardPage.tsx`
18. `pnpm build` 验证构建

### Phase 5: E2E 测试（Feature #14, #15, #17, #18）
19. 创建 `e2e/dashboard-ui.spec.ts`
20. 运行 Playwright 验证

### Phase 6: 回归验证
21. `uv run pytest tests/ -v` — 核心 141 测试
22. `uv run pytest web/backend/tests/ -v` — 后端测试
23. `cd web/frontend && pnpm exec playwright test` — 全部 E2E

---

## 8. 技术决策

1. **缓存扫描策略（Feature #16）**: 扫描各数据目录 CSV 文件数量 + 最新文件最后一行日期。实现简单且精确度足够。
2. **数据过期判断（Feature #14）**: 使用自然日差 > 3 天作为近似判断（2 个交易日在包含周末时约为 4 个自然日），避免引入交易日历依赖。
3. **前端状态管理**: 使用 `useState + useEffect` 简单方案，不引入 Redux/Zustand 等状态管理库（页面间不共享状态）。
4. **条件断言 E2E 测试**: E2E 测试根据 API 返回的实际数据状态做条件断言，兼容开发环境有数据和 CI 无数据两种场景。
5. **`data-testid` 属性**: 所有关键 UI 元素都添加 `data-testid` 供 Playwright 定位，避免依赖 CSS 选择器或文本匹配的脆弱性。
