# 实施计划: Iteration 19 — 回测对比 + 数据管理增强 + 集成 E2E

## 概述

**当前进度**: 92/107 (86%)
**本轮目标**: 实现全部剩余 15 个功能（#69-73 回测对比 + #87-92 数据管理增强 + #100-103 集成 E2E），预计完成后达到 107/107 (100%)
**核心策略**: 按模块分 3 个 Phase 推进，每个 Phase 内按依赖链顺序实现

**三大模块**:
1. **回测对比** (#69-73) — 对比 API、权益曲线叠加图、指标对比表、勾选按钮、日期范围处理
2. **数据管理增强** (#87-92) — 同步进度显示、自动刷新、跨页面禁用、非阻塞 UI、网络错误、状态恢复
3. **集成 E2E 测试** (#100-103) — 完整回测流程、策略配置持久化、数据同步流程、回测对比流程

---

## 目标功能列表

### A. 回测对比模块（5 个功能，#69-73）

| ID | 描述 | 依赖 | 需创建/修改 |
|----|------|------|------------|
| #69 | POST /api/backtest/compare 接受 2~4 个回测 ID，返回对比数据 | #53✓ | 后端 API + 前端 API 函数 |
| #70 | 对比页面权益曲线叠加图中每条曲线颜色不同，有图例标注 | #69 | 新建 ComparisonPage + ComparisonEquityCurve |
| #71 | 指标对比表并列展示各回测核心指标，高亮每个指标的最优值 | #69 | 新建 ComparisonMetricsTable |
| #72 | 勾选少于 2 个时「对比分析」按钮禁用，超过 4 个时 Toast 提示 | #56✓ | 修改 BacktestHistoryList |
| #73 | 对比的回测日期范围不同时，各自以自身时间范围绘制曲线 | #70 | ComparisonEquityCurve 逻辑 |

### B. 数据管理增强模块（6 个功能，#87-92）

| ID | 描述 | 依赖 | 需创建/修改 |
|----|------|------|------------|
| #87 | 数据同步期间界面显示实时进度（当前阶段 + 已耗时），按钮禁用防重复触发 | #86✓ | 修改后端 sync 服务 + 前端进度 UI |
| #88 | 同步完成后自动刷新数据状态卡片并更新 data_status.json 缓存 | #86✓ | 前端轮询刷新逻辑 |
| #89 | 同步期间选股页面和回测页面的执行按钮禁用并提示 | #86✓,#24✓,#49✓ | 修改 SelectionPage + BacktestPage |
| #90 | 同步期间用户可继续浏览其他页面（不阻塞 UI） | #86✓ | 前端异步架构验证 |
| #91 | 网络不可用时同步失败显示错误信息及失败原因 | #86✓ | 修改后端错误传递 + 前端错误展示 |
| #92 | 关闭页面重新打开后，通过 GET /api/data/sync/status 恢复同步进行中的状态 | #86✓ | 修改后端状态持久化 + 前端初始化逻辑 |

### C. 集成 E2E 测试模块（4 个功能，#100-103）

| ID | 描述 | 依赖 | 需创建 |
|----|------|------|--------|
| #100 | e2e 测试：完整回测流程（配置参数→提交→等待→验证结果图表） | #62✓ | backtest-full-flow.spec.ts |
| #101 | e2e 测试：策略配置修改保存后刷新页面验证持久化 | #78✓ | strategy-persist.spec.ts |
| #102 | e2e 测试：数据同步流程（点击同步→查看进度→验证完成状态） | #86✓ | data-sync-flow.spec.ts |
| #103 | e2e 测试：回测结果对比（选择多个→对比→验证图��） | #69 | backtest-compare.spec.ts |

---

## 需要修改/创建的文件列表

### 新建文件

| 文件路径 | 功能覆盖 | 说明 |
|---------|---------|------|
| `web/frontend/src/pages/BacktestComparisonPage.tsx` | #70, #71, #73 | 回测对比结果展示页面 |
| `web/frontend/src/components/backtest/ComparisonEquityCurve.tsx` | #70, #73 | 叠加权益曲线图（ECharts，多线+图例） |
| `web/frontend/src/components/backtest/ComparisonMetricsTable.tsx` | #71 | 指标对比表（高亮最优值） |
| `web/frontend/src/types/comparison.ts` | #69-73 | 对比相关 TypeScript 类型 |
| `web/frontend/e2e/backtest-compare.spec.ts` | #69, #70, #71, #72, #73, #103 | 回测对比 E2E 测试 |
| `web/frontend/e2e/backtest-full-flow.spec.ts` | #100 | 完整回测流程 E2E |
| `web/frontend/e2e/strategy-persist.spec.ts` | #101 | 策略配置持久化 E2E |
| `web/frontend/e2e/data-sync-flow.spec.ts` | #102 | 数据同步流程 E2E |
| `web/frontend/e2e/data-sync-progress.spec.ts` | #87, #88, #90, #91, #92 | 同步进度增强 E2E |
| `web/frontend/e2e/data-sync-cross-page.spec.ts` | #89 | 跨页面同步禁用 E2E |

### 修改文件

| 文件路径 | 功能覆盖 | 修改内容 |
|---------|---------|---------|
| `web/backend/routers/backtest.py` | #69 | 新增 `POST /api/backtest/compare` 端点 |
| `web/backend/services/backtest_service.py` | #69 | 新增 `compare_backtest_results()` 函数 |
| `web/backend/schemas/backtest.py` | #69 | 新增 `BacktestCompareRequest/Response` |
| `web/backend/tests/test_backtest.py` | #69 | 新增对比 API 单元测试 |
| `web/backend/routers/data.py` | #87, #91, #92 | 增强 sync-status 端点，添加 progress/error 字段 |
| `web/backend/services/data_service.py` | #87, #88, #91, #92 | 增强同步状态管理，支持进度阶段、错误信息、缓存刷新 |
| `web/backend/schemas/data.py` | #87, #91, #92 | 增强 SyncStatusResponse，添加 progress/error/stage 字段 |
| `web/backend/tests/test_data.py` | #87, #91, #92 | 新增同步进度/错误/恢复测试 |
| `web/frontend/src/App.tsx` | #70 | 新增 `/backtest/compare` 路由 |
| `web/frontend/src/components/backtest/BacktestHistoryList.tsx` | #72 | 添加 Checkbox 列 + 对比按钮 |
| `web/frontend/src/api/backtest.ts` | #69 | 新增 `compareBacktestResults()` 函数 |
| `web/frontend/src/types/backtest.ts` | #69 | import 对比类型（如需要可内联） |
| `web/frontend/src/pages/DataManagementPage.tsx` | #87, #88, #90, #91 | 同步进度 UI、自动刷新、错误显示 |
| `web/frontend/src/components/data/DataTypeCard.tsx` | #88 | 同步后刷新 |
| `web/frontend/src/api/data.ts` | #87, #92 | 增强 fetchSyncStatus 返回进度信息 |
| `web/frontend/src/types/data.ts` | #87, #91, #92 | 增强 SyncStatusResponse 类型 |
| `web/frontend/src/pages/SelectionPage.tsx` | #89 | 同步期间禁用选股按钮 |
| `web/frontend/src/pages/BacktestPage.tsx` | #89 | 同步期间禁用回测按钮 |

---

## 具体实现方案

### Phase 1: 回测对比模块 (#69-73)

#### Step 1.1: 后端对比 API (#69)

**文件**: `web/backend/schemas/backtest.py`

新增 schema：

```python
class BacktestCompareRequest(BaseModel):
    """POST /api/backtest/compare 请求体。"""
    result_ids: list[str] = Field(..., min_length=2, max_length=4)

class BacktestCompareItem(BaseModel):
    """对比中的单个回测结果。"""
    result_id: str
    strategy: str
    start_date: str
    end_date: str
    metrics: dict[str, Any]
    equity_curve: list[list[Any]]  # [[date, value], ...]
    params: dict[str, Any] | None = None

class BacktestCompareResponse(BaseModel):
    """POST /api/backtest/compare 响应。"""
    items: list[BacktestCompareItem]
    metric_keys: list[str]  # 用于前端生成表头
```

**文件**: `web/backend/services/backtest_service.py`

新增函数：

```python
def compare_backtest_results(result_ids: list[str]) -> dict[str, Any]:
    """获取多个回测结果用于对比。

    Feature #69: 接受 2~4 个 result_id，返回每个结果的 metrics + equity_curve。

    Args:
        result_ids: 回测结果 ID 列表（2~4 个）

    Returns:
        包含 items 和 metric_keys 的字典

    Raises:
        NotFoundError: 任意 result_id 不存在
    """
    items = []
    for rid in result_ids:
        result = get_backtest_result(rid)
        items.append({
            "result_id": rid,
            "strategy": result.get("strategy", ""),
            "start_date": result.get("period", {}).get("start", ""),
            "end_date": result.get("period", {}).get("end", ""),
            "metrics": result.get("metrics", {}),
            "equity_curve": result.get("equity_curve", []),
            "params": result.get("params"),
        })

    metric_keys = [
        "total_return", "annualized_return", "win_rate", "max_drawdown",
        "sharpe_ratio", "total_trades", "winning_trades", "losing_trades",
        "avg_return_per_trade", "avg_holding_days", "profit_factor",
    ]
    return {"items": items, "metric_keys": metric_keys}
```

**文件**: `web/backend/routers/backtest.py`

新增端点：

```python
@router.post("/compare")
async def compare_backtest(request: BacktestCompareRequest) -> dict:
    """Feature #69: 对比 2~4 个回测结果。"""
    return compare_backtest_results(request.result_ids)
```

#### Step 1.2: 前端勾选与对比按钮 (#72)

**文件**: `web/frontend/src/components/backtest/BacktestHistoryList.tsx`

修改内容：
1. 添加 `selectedIds: string[]` state
2. 在 Table 添加 `rowSelection` 配置：
   - `type: 'checkbox'`
   - `selectedRowKeys: selectedIds`
   - `onChange: (keys) => setSelectedIds(keys)`
   - `getCheckboxProps: (record) => ({ disabled: record.is_corrupted })`
3. 在策略筛选行旁边添加对比按钮：
   ```tsx
   <Button
     data-testid="compare-btn"
     type="primary"
     disabled={selectedIds.length < 2}
     onClick={handleCompare}
   >
     对比分析 ({selectedIds.length})
   </Button>
   ```
4. `handleCompare` 逻辑：
   - `selectedIds.length > 4` → `message.warning('最多选择 4 个回测记录进行对比')`
   - `selectedIds.length >= 2 && selectedIds.length <= 4` → `navigate(`/backtest/compare?ids=${selectedIds.join(',')}`)`
5. 为每个 checkbox 添加 `data-testid="compare-checkbox-{result_id}"`

#### Step 1.3: 前端类型和 API (#69)

**文件**: `web/frontend/src/types/comparison.ts`

```typescript
export interface BacktestCompareItem {
  result_id: string
  strategy: string
  start_date: string
  end_date: string
  metrics: Record<string, number>
  equity_curve: [string, number][]
  params: Record<string, any> | null
}

export interface BacktestCompareResponse {
  items: BacktestCompareItem[]
  metric_keys: string[]
}
```

**文件**: `web/frontend/src/api/backtest.ts`

新增函数：

```typescript
export async function compareBacktestResults(
  resultIds: string[],
): Promise<BacktestCompareResponse> {
  const resp = await fetch('/api/backtest/compare', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ result_ids: resultIds }),
  })
  if (!resp.ok) throw new Error(`回测对比失败: ${resp.status}`)
  return resp.json()
}
```

#### Step 1.4: 回测对比页面 (#70, #71, #73)

**文件**: `web/frontend/src/pages/BacktestComparisonPage.tsx`

组件结构：
```tsx
function BacktestComparisonPage() {
  // 从 URL query params 解析 ids
  const [searchParams] = useSearchParams()
  const ids = searchParams.get('ids')?.split(',') ?? []

  // 调用 compareBacktestResults(ids)
  // 加载中显示 Spin
  // 加载完显示：
  //   1. ComparisonEquityCurve (权益曲线叠加)
  //   2. ComparisonMetricsTable (指标对比表)
}
```

data-testid 设计：
- `comparison-page` — 页面容器
- `comparison-loading` — 加载状态
- `comparison-error` — 错误状态

**文件**: `web/frontend/src/components/backtest/ComparisonEquityCurve.tsx`

Feature #70 + #73 实现：
- 使用 ECharts 折线图
- 每条曲线一个 series，不同颜色（预定义调色板：#1890ff, #52c41a, #faad14, #ff4d4f）
- 有 legend 标注策略名 + 日期范围
- Feature #73: 每条曲线使用自身的时间范围，ECharts x 轴使用 `type: 'time'`，自动适配不同日期范围
- 包含 dataZoom 缩放和 tooltip

data-testid 设计：
- `comparison-equity-chart` — 图表容器
- 图表内 canvas 由 ECharts 渲染

**文件**: `web/frontend/src/components/backtest/ComparisonMetricsTable.tsx`

Feature #71 实现：
- Ant Design Table，行为指标、列为各回测结果
- 每行高亮最优值：
  - `total_return`, `annualized_return`, `win_rate`, `sharpe_ratio`, `profit_factor`, `winning_trades` — 越大越好（高亮最大值）
  - `max_drawdown`, `losing_trades` — 越小越好（高亮最小值）
  - `total_trades`, `avg_holding_days`, `avg_return_per_trade` — 中性，不高亮或高亮最大值
- 高亮用 `color: #52c41a` + `font-weight: bold`

data-testid 设计：
- `comparison-metrics-table` — 表格容器
- `comparison-metric-row-{key}` — 每行指标
- `comparison-best-{key}` — 最优值单元格

#### Step 1.5: 路由注册

**文件**: `web/frontend/src/App.tsx`

添加：
```tsx
import BacktestComparisonPage from './pages/BacktestComparisonPage'
// ...
<Route path="/backtest/compare" element={<BacktestComparisonPage />} />
```

---

### Phase 2: 数据管理增强模块 (#87-92)

#### Step 2.1: 后端同步状态增强 (#87, #91, #92)

**文件**: `web/backend/schemas/data.py`

增强 `SyncStatusResponse`：

```python
class SyncStatusResponse(BaseModel):
    """数据同步状态（增强版）。"""
    is_syncing: bool = False
    message: str = ""
    stage: str | None = None         # #87: 当前阶段名称
    elapsed_seconds: float = 0.0     # #87: 已耗时
    error: str | None = None         # #91: 错误信息
    failed_reason: str | None = None # #91: 失败原因
```

**文件**: `web/backend/services/data_service.py`

增强同步状态管理：

```python
# 增强进程内同步状态
_sync_state: dict[str, Any] = {
    "is_syncing": False,
    "stage": None,
    "start_time": None,
    "error": None,
    "failed_reason": None,
}

def get_sync_status_detail() -> dict[str, Any]:
    """Feature #87/#92: 获取详细同步状态。"""
    state = _sync_state.copy()
    if state["is_syncing"] and state["start_time"]:
        state["elapsed_seconds"] = time.time() - state["start_time"]
    else:
        state["elapsed_seconds"] = 0.0
    return state

def set_sync_stage(stage: str) -> None:
    """Feature #87: 更新同步阶段。"""
    _sync_state["stage"] = stage

async def _background_sync() -> None:
    """增强版后台同步：含阶段更新和错误捕获。"""
    try:
        _sync_state["start_time"] = time.time()
        _sync_state["error"] = None
        _sync_state["failed_reason"] = None
        await asyncio.to_thread(_run_sync_blocking)
    except Exception as e:
        # Feature #91: 记录错误信息
        _sync_state["error"] = str(e)
        _sync_state["failed_reason"] = _classify_error(e)
    finally:
        _sync_state["is_syncing"] = False
        _sync_state["stage"] = None
        logger.info("数据同步任务完成")
        # Feature #88: 触发缓存刷新
        _refresh_data_status_cache()

def _classify_error(e: Exception) -> str:
    """Feature #91: 分类网络错误。"""
    error_str = str(e).lower()
    if any(kw in error_str for kw in ("connection", "timeout", "network", "dns", "socket")):
        return "网络连接失败，请检查网络设置"
    return f"同步失败: {e}"

def _refresh_data_status_cache() -> None:
    """Feature #88: 同步完成后刷新 data_status.json 缓存。"""
    try:
        from web.backend.services.dashboard_service import refresh_data_status_cache
        project_root = _get_project_root()
        refresh_data_status_cache(project_root / "data")
    except Exception:
        logger.exception("刷新数据状态缓存失败")
```

**文件**: `web/backend/routers/data.py`

增强端点：

```python
@router.get("/sync-status", response_model=SyncStatusResponse)
async def get_sync_status() -> SyncStatusResponse:
    """Feature #87/#91/#92: 获取详细同步状态。"""
    status = get_sync_status_detail()
    return SyncStatusResponse(
        is_syncing=status["is_syncing"],
        message="数据同步中，请等待同步完成后再执行选股" if status["is_syncing"] else "",
        stage=status.get("stage"),
        elapsed_seconds=status.get("elapsed_seconds", 0.0),
        error=status.get("error"),
        failed_reason=status.get("failed_reason"),
    )
```

#### Step 2.2: 前端同步进度显示 (#87)

**文件**: `web/frontend/src/types/data.ts`

增强类型：

```typescript
export interface SyncStatusResponse {
  is_syncing: boolean
  message: string
  stage: string | null      // #87: 当前阶段
  elapsed_seconds: number   // #87: 已耗时
  error: string | null      // #91: 错误信息
  failed_reason: string | null // #91: 失败原因
}
```

**文件**: `web/frontend/src/pages/DataManagementPage.tsx`

修改内容：
1. 同步期间每 2 秒轮询 `GET /api/data/sync-status`
2. 显示当前阶段和已耗时：
   ```tsx
   {syncing && (
     <div data-testid="sync-progress">
       <Progress percent={...} status="active" />
       <span data-testid="sync-stage">{syncStatus?.stage || '初始化...'}</span>
       <span data-testid="sync-elapsed">{formatElapsed(syncStatus?.elapsed_seconds)}</span>
     </div>
   )}
   ```
3. 按钮 disabled 依赖 syncing state（已有）

data-testid 设计：
- `sync-progress` — 进度容器
- `sync-stage` — 当前阶段文本
- `sync-elapsed` — 已耗时文本
- `start-sync-btn` — 同步按钮（已有）

#### Step 2.3: 同步完成自动刷新 (#88)

**文件**: `web/frontend/src/pages/DataManagementPage.tsx`

轮询逻辑中检测同步结束：

```typescript
useEffect(() => {
  if (!syncing) return
  const timer = setInterval(async () => {
    const status = await fetchSyncStatus()
    setSyncStatus(status)
    if (!status.is_syncing) {
      setSyncing(false)
      clearInterval(timer)
      // Feature #88: 自动刷新数据状态
      loadData()
      if (status.error) {
        message.error(status.failed_reason || '同步失败')
      } else {
        message.success('数据同步完成')
      }
    }
  }, 2000)
  return () => clearInterval(timer)
}, [syncing])
```

#### Step 2.4: 跨页面同步禁用 (#89)

**说明**: SelectionPage 和 BacktestPage 已有 sync-status 检查逻辑（Feature #31, #55），验证其是否在同步期间显示禁用提示。

**文件**: `web/frontend/src/pages/SelectionPage.tsx` — 检查已有 `fetchSyncStatus` 调用和禁用逻辑
**文件**: `web/frontend/src/pages/BacktestPage.tsx` — 检查已有 `is_syncing` 检查和禁用逻辑

如果已实现：仅需 E2E 测试验证。
如果未实现：
- SelectionPage: 添加 `[data-testid="sync-blocking-tip"]` 提示
- BacktestPage: 添加 `[data-testid="sync-blocking-tip"]` 提示

#### Step 2.5: 非阻塞 UI (#90)

**说明**: React SPA 架构天然支持非阻塞 UI——同步在后端异步执行，前端轮询状态。用户可以自由导航到其他页面。

E2E 测试验证：同步中导航到其他页面→返回→同步状态仍然保持。

#### Step 2.6: 网络错误显示 (#91)

**文件**: `web/frontend/src/pages/DataManagementPage.tsx`

```tsx
{syncStatus?.error && (
  <Alert
    data-testid="sync-error-alert"
    type="error"
    message="同步失败"
    description={syncStatus.failed_reason || syncStatus.error}
    showIcon
    closable
  />
)}
```

#### Step 2.7: 状态恢复 (#92)

**说明**: 前端 `DataManagementPage` 在 `useEffect` 中已调用 `fetchSyncStatus()`，检查 `is_syncing` 并恢复 syncing 状态。需确认后端 `is_syncing()` 在进程重启后仍能通过文件锁检测。

后端已有 `_get_sync_lock_path()` 文件锁逻辑，前端已有初始化时调用 sync-status。需确保：
1. `_run_sync_blocking()` 开始时创建锁文件
2. `_background_sync()` 的 finally 块中删除锁文件
3. 前端初始化时检测到 is_syncing=true 则启动轮询

---

### Phase 3: 集成 E2E 测试模块 (#100-103)

#### Step 3.1: Feature #100 — 完整回测流程 E2E

**文件**: `web/frontend/e2e/backtest-full-flow.spec.ts`

测试用例（3-4 个）：
1. **完整回测流程** — 导航到回测页面 → 选择策略 → 填写日期和参数 → Mock POST /api/backtest/run → Mock SSE 返回 completed → 跳转到结果页 → 验证指标卡片和权益曲线图可见
2. **回测结果图表验证** — Mock 结果详情 → 验证 MetricsCards 11 个指标 + EquityCurveChart canvas + DrawdownChart canvas + MonthlyHeatmap + TradeTable 行数
3. **参数校验拦截** — 填写无效参数 → 验证表单校验提示 → 提交按钮 disabled

#### Step 3.2: Feature #101 — 策略配置持久化 E2E

**文件**: `web/frontend/e2e/strategy-persist.spec.ts`

测试用例（2-3 个）：
1. **修改策略参数后刷新验证持久化** — 导航到策略配置页 → Mock PUT API 成功 → 修改参数并保存 → Mock GET API 返回新值 → 刷新页面 → 验证参数值已更新
2. **禁用策略后刷新验证** — 切换开关禁用策略 → Mock PUT + GET → 刷新 → 验证开关状态

#### Step 3.3: Feature #102 — 数据同步流程 E2E

**文件**: `web/frontend/e2e/data-sync-flow.spec.ts`

测试用例（2-3 个）：
1. **完整同步流程** — 导航到数据管理页 → 点击同步按钮 → Mock POST /api/data/sync 成功 → Mock sync-status 返回 is_syncing + stage + elapsed → 验证进度显示 → Mock sync-status 返回 is_syncing=false → 验证成功提示 + 卡片刷新
2. **同步失败显示错误** — 同上，但 sync-status 最终返回 error → 验证错误 Alert

#### Step 3.4: Feature #103 — 回测对比 E2E

**文件**: `web/frontend/e2e/backtest-compare.spec.ts`

测试用例（5-8 个）：
1. **勾选少于 2 个时按钮禁用** — Mock 历史列表 → 勾选 1 个 → 验证对比按钮 disabled
2. **勾选 2 个时按钮启用** — 勾选 2 个 → 验证按钮 enabled
3. **勾选超过 4 个时 Toast 提示** — 勾选 5 个 → 点击对比 → 验证 Toast "最多选择 4 个"
4. **对比页面加载** — 导航到 /backtest/compare?ids=a,b → Mock POST /api/backtest/compare → 验证页面容器可见
5. **权益曲线叠加图** — 验证 comparison-equity-chart 可见 + canvas 存在
6. **指标对比表** — 验证 comparison-metrics-table 可见 + 行数 = 11
7. **最优值高亮** — 验证 comparison-best-total_return 元素有高亮样式
8. **不同日期范围曲线** — Mock 两条日期范围不同的数据 → 验证两条曲线都渲染

---

## TDD 测试策略

### 实施顺序

1. **后端先行**:
   - 实现 `compare_backtest_results()` + 增强 `data_service.py`
   - 运行 `uv run pytest web/backend/tests/ -v` 确保全部通过

2. **前端构建**:
   - 新增组件和页面
   - `cd web/frontend && pnpm install && pnpm build` 确保编译通过

3. **E2E 逐模块**:
   - Phase 1: `backtest-compare.spec.ts`
   - Phase 2: `data-sync-progress.spec.ts` + `data-sync-cross-page.spec.ts` + `data-sync-flow.spec.ts`
   - Phase 3: `backtest-full-flow.spec.ts` + `strategy-persist.spec.ts`

4. **全量回归**:
   - `cd web/frontend && pnpm exec playwright test`

### 关键依赖链

```
回测对比链:
#69 (API) → #70 (曲线图), #71 (对比表) → #73 (日期范围)
#72 (勾选按钮) — 独立，可并行
#103 (E2E) → #69

数据管理增强链:
#87 (进度) → #88 (自动刷新), #92 (恢复)
#89 (跨页禁用) — 独立
#90 (非阻塞 UI) — 架构验证
#91 (错误显示) — 独立
#102 (E2E) → #86✓

集成 E2E:
#100 → #62✓ (已通过)
#101 → #78✓ (已通过)
```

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
- [ ] ECharts 图表组件有明确的容器尺寸（min-height: 350px）
- [ ] Ant Design 组件的 data-testid 放在正确的 DOM 层级
- [ ] 对比页面预定义调色板有足够对比度
- [ ] 增强的 SyncStatusResponse 保持向后兼容（新字段有默认值）

---

## 回归风险评估

### 高风险

1. **BacktestHistoryList.tsx 修改（#72）** — 添加 rowSelection 可能影响现有表格行为
   - 缓解：rowSelection 是 Ant Design Table 内置功能，与现有功能互不干扰
   - 回归验证：`backtest-history.spec.ts`

2. **data_service.py 增强（#87-92）** — 修改同步状态管理可能影响 is_syncing 逻辑
   - 缓解：保持 `is_syncing()` 接口兼容，新增 `get_sync_status_detail()` 而非修改
   - 回归验证：`data-management.spec.ts`、`selection-nodata.spec.ts`

3. **SyncStatusResponse 增强** — 新增字段可能影响前端解析
   - 缓解：所有新字段有默认值（None/0.0），前端使用可选链
   - 回归验证：所有涉及 sync-status 的 E2E

### 中风险

4. **App.tsx 路由添加** — 新路由不应影响现有路由
   - 缓解：仅增加路由，不修改现有
   - 回归验证：`navigation.spec.ts`

5. **DataManagementPage.tsx 增强** — 轮询逻辑可能引入副作用
   - 缓解：轮询只在 syncing=true 时启动，有 cleanup
   - 回归验证：`data-management.spec.ts`

### 低风险

6. **新建页面和组件** — 独立文件，不影响现有功能
7. **新建 E2E 测试文件** — 只读测试，不影响应用

### 必须回归验证的测试文件

**已通过功能回归**:
- `backtest-history.spec.ts` — #56-61（因 BacktestHistoryList 修改）
- `data-management.spec.ts` — #83-86（因 data_service 增强）
- `selection-nodata.spec.ts` — #30-31（因 sync-status 响应变化）
- `navigation.spec.ts` — #104（因路由添加）
- `backtest.spec.ts` — #44-47, #55（因 BacktestPage 可能修改）
- `selection.spec.ts` — #20-24（因 SelectionPage 可能修改）
- `web-server.spec.ts` — #1-5, #7-9（基础服务）
- 其余所有 E2E（全量回归）

---

## 技术决策

1. **对比 API 设计**: 使用 POST 而非 GET，因为 result_ids 可能很长且有 2~4 个限制，POST body 更适合
2. **ECharts x 轴 time 类型**: Feature #73 要求不同日期范围各自绘制，使用 `xAxis.type: 'time'` 让 ECharts 自动处理时间轴对齐
3. **调色板**: 4 种预定义颜色 `#1890ff, #52c41a, #faad14, #ff4d4f`，足够区分 2~4 条曲线
4. **轮询 vs SSE**: 数据同步进度用轮询（每 2 秒），因为同步可能跨页面持续，SSE 会在导航时断开
5. **向后兼容**: SyncStatusResponse 新增字段全部有默认值，老前端不会崩溃
6. **文件锁持久化**: 使用 `.sync_lock` 文件确保进程重启后仍能检测同步状态（Feature #92）
7. **最优值高亮算法**: 对于 max_drawdown 等"越小越好"的指标，使用反向比较；对于 total_return 等"越大越好"的指标，使用正向比较
8. **勾选上限**: 前端在点击对比按钮时检查数量（而非禁止第 5 个勾选），用户体验更友好
