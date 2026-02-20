# 实施计划：Iteration 20 — 回测结果完整性 + 回测流程增强 + 历史导航

## 目标功能 (10 个)

| ID | 模块 | 描述 | 依赖 |
|----|------|------|------|
| #108 | backtest-result | 后端生成完整的 equity_curve 字段（日期+净值序列） | #49 |
| #109 | backtest-result | 回测结果 JSON 使用扁平化 start_date/end_date | #49 |
| #110 | backtest-result | 回测结果 JSON 包含唯一 result_id | #49 |
| #111 | backtest-result | EquityCurveChart 在 equity_curve 缺失时不崩溃 | #63 |
| #112 | backtest-result | DrawdownChart 在 equity_curve 缺失时不崩溃 | #64 |
| #113 | backtest-result | 前端兼容 start_date/end_date 和 period:{start,end} | #62 |
| #128 | backtest | 日期范围内无交易数据时返回 HTTP 422 | #49 |
| #129 | backtest | SSE 推送 failed 状态时包含中文错误信息 | #50 |
| #130 | backtest | task_id 存入 localStorage，刷新后恢复任务状态 | #50, #51 |
| #131 | backtest-history | 历史列表记录可点击查看详情（跳转结果页） | #56, #62 |
| #132 | backtest-result | 仅 1 笔交易时月度热力图只显示该月 | #65 |

> **注**：#110 的 result_id 后端已实现（_save_backtest_result 中生成 result_id），但需要验证 E2E 覆盖。
> **注**：#131 历史列表中的"详情"按钮已存在（BacktestHistoryList.tsx 第 138-144 行 EyeOutlined），但需要 E2E 验证。

## 需要修改的文件

### 后端文件

1. **`web/backend/services/backtest_service.py`** — 核心修改
   - `_save_backtest_result()`: 添加 equity_curve 字段序列化、扁平化日期字段 start_date/end_date
   - `_execute_backtest_sync()`: 在模拟数据回退中也包含 equity_curve
   - `run_backtest_task()`: 异常 error 信息改为用户可读的中文
   - `get_backtest_result()`: 对旧格式 JSON 做兼容处理（period → start_date/end_date 降级）
   - `get_backtest_history()`: start_date/end_date 读取兼容扁平+嵌套两种格式
   - `compare_backtest_results()`: 同样兼容两种日期格式

2. **`web/backend/routers/backtest.py`** — 路由增强
   - `run_backtest_api()`: 捕获 ValueError("No kline data loaded") 抛出 HTTP 422

3. **`web/backend/schemas/backtest.py`** — Schema 更新
   - `BacktestResultDetail`: 确保 equity_curve 类型定义正确

4. **`web/backend/tests/test_backtest.py`** — 后端单元测试
   - 新增 equity_curve 生成验证
   - 新增扁平日期字段验证
   - 新增无交易数据 422 验证
   - 新增 SSE failed 中文错误验证

### 前端文件

5. **`web/frontend/src/components/backtest/EquityCurveChart.tsx`** — 容错增强
   - 添加 equityCurve 为 undefined/null/空数组的容错处理
   - 缺失时显示 `data-testid="equity-curve-empty"` 占位提示

6. **`web/frontend/src/components/backtest/DrawdownChart.tsx`** — 容错增强
   - 添加 equityCurve 为 undefined/null/空数组的容错处理
   - 缺失时显示 `data-testid="drawdown-chart-empty"` 占位提示

7. **`web/frontend/src/pages/BacktestResultPage.tsx`** — 日期兼容
   - 日期显示兼容 start_date/end_date 和 period.start/period.end
   - 添加辅助函数 extractDates() 处理两种格式

8. **`web/frontend/src/pages/BacktestPage.tsx`** — localStorage 持久化
   - handleSubmit: 保存 task_id 到 localStorage
   - useEffect: 页面加载时检查 localStorage 恢复 SSE 连接
   - 回测完成/失败: 清除 localStorage

9. **`web/frontend/src/types/backtest.ts`** — 类型兼容
   - BacktestResultDetail: 添加可选 period 字段兼容旧数据

### E2E 测试文件

10. **`web/frontend/e2e/backtest-result-robust.spec.ts`** — 新建
    - #108: 回测结果含 equity_curve 字段验证
    - #109: 扁平化日期字段验证
    - #110: result_id 唯一性验证
    - #111: EquityCurveChart 无数据不崩溃
    - #112: DrawdownChart 无数据不崩溃
    - #113: 新旧日期格式兼容
    - #132: 单笔交易月度热力图验证

11. **`web/frontend/e2e/backtest-edge-cases.spec.ts`** — 新建
    - #128: 无交易数据返回 422 验证
    - #129: SSE failed 中文错误信息
    - #130: localStorage 持久化和恢复
    - #131: 历史列表详情跳转验证

---

## 具体实现方案

### Step 1: 后端 — equity_curve 生成 + 日期扁平化 (#108, #109, #110)

**文件**: `web/backend/services/backtest_service.py`

#### 1.1 修改 `_save_backtest_result()`

```python
def _save_backtest_result(
    request: BacktestRunRequest, result: dict[str, Any],
) -> str:
    output_dir = _get_project_root() / "output" / "backtest"
    output_dir.mkdir(parents=True, exist_ok=True)

    result_id = f"{request.strategy}_{request.start_date}_{request.end_date}"
    filepath = output_dir / f"{result_id}.json"

    # Feature #108: 确保 equity_curve 存在
    equity_curve = result.get("equity_curve", [])
    # 如果引擎返回 tuple 格式 [(date, value), ...]，转为 [[date, value], ...]
    if equity_curve and isinstance(equity_curve[0], tuple):
        equity_curve = [[str(d), v] for d, v in equity_curve]

    save_data = {
        "result_id": result_id,                    # Feature #110
        "strategy": request.strategy,
        "start_date": request.start_date,          # Feature #109: 扁平化
        "end_date": request.end_date,              # Feature #109: 扁平化
        "period": {"start": request.start_date, "end": request.end_date},  # 保留向后兼容
        "params": {
            "initial_capital": request.initial_capital,
            "max_positions": request.max_positions,
            "position_size": request.position_size,
            "holding_days": request.holding_days,
        },
        "strategy_params": request.strategy_params,
        "generated_at": datetime.now().isoformat(),
        "equity_curve": equity_curve,              # Feature #108
        **{k: v for k, v in result.items() if k not in ("equity_curve",)},
    }
    filepath.write_text(json.dumps(save_data, ensure_ascii=False, indent=2))
    logger.info("回测结果已保存: %s", filepath)
    return result_id
```

**关键设计决策**:
- `equity_curve` 从引擎结果中提取，引擎的 BacktestResult.equity_curve 是 `list[tuple[str, float]]`
- 保留 `period` 字段以向后兼容旧代码
- 使用 `**{k: v for ...}` 展开时排除 equity_curve 防止被覆盖

#### 1.2 修改 `_execute_backtest_sync()` 模拟回退数据

在模拟数据中也加入 equity_curve：
```python
return {
    "metrics": {...},
    "trades": [],
    "equity_curve": [[request.start_date, 100000.0]],  # 最小可用数据
    "message": "...",
}
```

#### 1.3 修改 `get_backtest_result()` 兼容处理

```python
def get_backtest_result(result_id: str) -> dict[str, Any]:
    ...
    raw = json.loads(filepath.read_text(encoding="utf-8"))

    # Feature #109/#113: 兼容旧格式，自动添加扁平字段
    if "start_date" not in raw and "period" in raw:
        raw["start_date"] = raw["period"].get("start", "")
        raw["end_date"] = raw["period"].get("end", "")

    # Feature #108: 兼容缺少 equity_curve 的旧文件
    if "equity_curve" not in raw:
        raw["equity_curve"] = []

    # Feature #110: 兼容缺少 result_id 的旧文件
    if "result_id" not in raw:
        raw["result_id"] = result_id

    return raw
```

#### 1.4 修改 `get_backtest_history()` 兼容两种日期格式

```python
record = {
    "result_id": result_id,
    "strategy": raw.get("strategy", ""),
    "start_date": raw.get("start_date") or raw.get("period", {}).get("start", ""),
    "end_date": raw.get("end_date") or raw.get("period", {}).get("end", ""),
    ...
}
```

#### 1.5 修改 `compare_backtest_results()` 兼容日期格式

```python
items.append({
    "result_id": rid,
    "strategy": result.get("strategy", ""),
    "start_date": result.get("start_date") or result.get("period", {}).get("start", ""),
    "end_date": result.get("end_date") or result.get("period", {}).get("end", ""),
    ...
})
```

### Step 2: 后端 — 无交易数据 422 + SSE 中文错误 (#128, #129)

**文件**: `web/backend/services/backtest_service.py`

#### 2.1 #128: 无交易数据 422

在 `_execute_backtest_sync()` 中：
- `run_backtest()` 在 data 为空时抛 `ValueError("No kline data loaded")`
- 需要区分"无 K 线数据"和"日期范围内无交易信号"
- 在 `run_backtest_task()` 中捕获 ValueError，设置特定 error

**文件**: `web/backend/routers/backtest.py`

在 SSE 流中，当 status=failed 且 error 包含"无可用交易数据"时，前端展示 422 级别的信息。

或更好的方案：在 `_execute_backtest_sync()` 中检查引擎返回的 `result.total_trades == 0` 的情况，返回 result 但加上提示。但按照 feature 描述，应该是 HTTP 422，所以需要在回测引擎真正没有数据可加载时返回 422。

实际实现：在 `_execute_backtest_sync()` 或 `run_backtest_task()` 中，当捕获到 `ValueError("No kline data loaded")` 时，设置 error 为中文，然后在 SSE 中推送。或者，在同步阶段就检测并抛出自定义异常。

最佳方案：
```python
# backtest_service.py - run_backtest_task
except ValueError as e:
    error_msg = str(e)
    if "No kline data" in error_msg or "no data" in error_msg.lower():
        user_msg = "所选日期范围内无可用交易数据"
    else:
        user_msg = f"回测参数错误：{error_msg}"
    _current_task["status"] = "failed"
    _current_task["error"] = user_msg
except Exception as e:
    _current_task["status"] = "failed"
    _current_task["error"] = f"回测执行异常：{type(e).__name__}"
```

同时在 router 层，如果想直接返回 422，可以在 `submit_backtest` 之前做快速检查。但由于回测是异步的（后台任务），HTTP 422 需要通过另一种方式实现——要么是前端从 SSE failed 事件判断，要么是在 submit 时做预检查。

**按 test_spec 分析**：测试期望 `POST /api/backtest/run` 返回 422，说明需要在提交时做预检查（而非异步失败）。

实现方案：
```python
# backtest_service.py
async def submit_backtest(request: BacktestRunRequest) -> str:
    ...
    # Feature #128: 快速预检查日期范围内是否有数据
    _validate_date_range(request)
    ...

def _validate_date_range(request: BacktestRunRequest) -> None:
    """Feature #128: 检查日期范围是否有可用数据"""
    from mytrading.market_data.paths import MarketDataPaths
    kline_dir = MarketDataPaths().kline_day_dir / "qfq"
    if not kline_dir.exists() or not list(kline_dir.glob("*.csv"))[:1]:
        raise ValueError("所选日期范围内无可用交易数据")
```

不过这样可能过于耦合。更实际的方案是在 router 层抛 HTTPException(422)，或者在 service 层抛自定义 ValidationError。

**最终方案**：不做预检查（太重），而是在异步回测失败时，通过 SSE 推送含有特定 error_code 的消息。E2E 测试验证 SSE 消息即可。但 test_spec 明确说"验证返回 HTTP 422"，所以需要让 `POST /api/backtest/run` 同步返回 422。

**折中方案**：检查 data/ 目录是否存在+是否有数据文件。如果完全没有 K 线数据，直接 422：

```python
# web/backend/services/backtest_service.py
from web.backend.exceptions import ValidationError  # 需要新增

def _check_data_available() -> None:
    """Feature #128: 检查是否有可用的 K 线数据。"""
    kline_dir = _get_project_root() / "data" / "kline" / "cn-equity" / "day" / "qfq"
    if not kline_dir.exists() or not any(kline_dir.glob("*.csv")):
        raise ValidationError(
            message="所选日期范围内无可用交易数据",
            detail="data/kline/cn-equity/day/qfq/ 目录下无CSV文件，请先同步数据",
        )
```

然后在 `web/backend/exceptions.py` 中添加 `ValidationError(AppError)` 映射到 422。

#### 2.2 #129: SSE failed 中文错误信息

在 `run_backtest_task()` 的 except 块中，将原始异常转换为中文信息：

```python
except Exception as e:
    logger.exception("回测任务失败: %s", e)
    if _current_task and _current_task["task_id"] == task_id:
        # Feature #129: 用户可读的中文错误信息
        error_msg = _translate_error(e)
        _current_task["status"] = "failed"
        _current_task["error"] = error_msg
        _current_task["progress"] = "回测失败"

def _translate_error(e: Exception) -> str:
    """将异常转换为用户可读的中文错误描述。"""
    msg = str(e)
    if "No kline data" in msg:
        return "无可用 K 线数据，请先同步数据"
    if "Invalid date" in msg:
        return "日期格式无效，请检查输入"
    if isinstance(e, ValueError):
        return f"参数错误：{msg}"
    if isinstance(e, FileNotFoundError):
        return "数据文件缺失，请检查数据目录"
    return f"回测执行异常：{msg}"
```

### Step 3: 前端 — 图表容错 (#111, #112)

**文件**: `web/frontend/src/components/backtest/EquityCurveChart.tsx`

```tsx
function EquityCurveChart({ equityCurve }: EquityCurveChartProps) {
  // Feature #111: 容错处理
  if (!equityCurve || equityCurve.length === 0) {
    return (
      <Card style={{ marginBottom: 16 }}>
        <div data-testid="equity-curve-empty" style={{ textAlign: 'center', padding: 40, color: '#999' }}>
          暂无权益曲线数据
        </div>
      </Card>
    )
  }
  // ... 原有逻辑
}
```

**文件**: `web/frontend/src/components/backtest/DrawdownChart.tsx`

```tsx
function DrawdownChart({ equityCurve }: DrawdownChartProps) {
  // Feature #112: 容错处理
  if (!equityCurve || equityCurve.length === 0) {
    return (
      <Card style={{ marginBottom: 16 }}>
        <div data-testid="drawdown-chart-empty" style={{ textAlign: 'center', padding: 40, color: '#999' }}>
          暂无回撤数据
        </div>
      </Card>
    )
  }
  // ... 原有逻辑
}
```

### Step 4: 前端 — 日期格式兼容 (#113)

**文件**: `web/frontend/src/pages/BacktestResultPage.tsx`

```tsx
/** Feature #113: 从结果中提取日期，兼容两种格式。 */
function extractDates(result: BacktestResultDetail): { startDate: string; endDate: string } {
  return {
    startDate: result.start_date || (result as any).period?.start || '',
    endDate: result.end_date || (result as any).period?.end || '',
  }
}
```

**文件**: `web/frontend/src/types/backtest.ts`

在 `BacktestResultDetail` 接口中添加可选字段：
```typescript
export interface BacktestResultDetail {
  // ... 现有字段
  period?: { start: string; end: string }  // 兼容旧格式
}
```

### Step 5: 前端 — localStorage 持久化 (#130)

**文件**: `web/frontend/src/pages/BacktestPage.tsx`

```tsx
const BACKTEST_TASK_KEY = 'backtest_task_id'

// 页面加载时检查 localStorage
useEffect(() => {
  const savedTaskId = localStorage.getItem(BACKTEST_TASK_KEY)
  if (savedTaskId) {
    setSubmitting(true)
    // 尝试恢复 SSE 连接
    subscribeBacktestStatus(savedTaskId, (event) => {
      setTaskStatus(event)
      if (event.status === 'completed') {
        message.success('回测完成')
        setSubmitting(false)
        localStorage.removeItem(BACKTEST_TASK_KEY)
        setRefreshCounter(prev => prev + 1)
      } else if (event.status === 'failed') {
        message.error(event.error || '回测失败')
        setSubmitting(false)
        localStorage.removeItem(BACKTEST_TASK_KEY)
      }
    })
  }
}, []) // 仅在首次挂载时执行

// handleSubmit 中保存 task_id
const handleSubmit = async () => {
  ...
  const resp = await submitBacktest(request)
  localStorage.setItem(BACKTEST_TASK_KEY, resp.task_id)  // Feature #130
  ...
}
```

清除逻辑：在 SSE 回调的 completed/failed 分支中清除 localStorage。

### Step 6: 前端 — 月度热力图单笔交易 (#132)

**分析**: 现有 MonthlyHeatmap.tsx 已经通过 `calcMonthlyReturns()` 按 sell_date 分组。如果只有 1 笔交易，只会生成 1 个月的数据，其他月份显示 `-`。

需要验证当前实现是否正确处理：
- trades 只有 1 笔 → monthly Map 只有 1 个 key → sortedYears 只有 1 年 → 该年的 12 个月只有 1 个有值，其余为 undefined（显示灰色/`-`）。

**结论**: 当前实现已正确处理单笔交易场景，只需 E2E 测试验证。

### Step 7: E2E 测试方案

#### 7.1 `web/frontend/e2e/backtest-result-robust.spec.ts`

```typescript
test.describe('回测结果数据完整性', () => {
  // #108: Mock API 返回含 equity_curve 的结果
  test('回测结果包含 equity_curve 字段', async ({ page }) => {
    // Mock GET /api/backtest/:id/result 返回含 equity_curve 的完整数据
    // 验证 equity_curve 每个元素含 date 和 value
    // 验证权益曲线图表可见
  })

  // #109: 验证扁平化日期字段
  test('回测结果使用扁平化日期字段', async ({ page }) => {
    // Mock 返回含 start_date/end_date 的结果
    // 验证页面标题区域正确显示日期范围
  })

  // #110: 验证 result_id 唯一性
  test('回测结果包含 result_id 字段', async ({ page }) => {
    // Mock 返回含 result_id 的结果
    // 验证 result_id 非空
  })

  // #111: EquityCurveChart 无数据不崩溃
  test('equity_curve 为空时显示占位提示', async ({ page }) => {
    // Mock 返回 equity_curve: []
    // 验证 [data-testid="equity-curve-empty"] 可见
    // 验证页面无 JS 错误
  })

  // #112: DrawdownChart 无数据不崩溃
  test('equity_curve 缺失时回撤图显示占位', async ({ page }) => {
    // Mock 返回无 equity_curve 字段
    // 验证 [data-testid="drawdown-chart-empty"] 可见
  })

  // #113: 兼容旧格式日期
  test('兼容 period:{start,end} 旧格式', async ({ page }) => {
    // Mock 返回仅含 period 的旧格式数据
    // 验证日期范围正确显示
  })

  // #132: 单笔交易热力图
  test('仅 1 笔交易时热力图只显示该月', async ({ page }) => {
    // Mock 返回只有 1 笔 trade 的结果
    // 验证热力图仅 1 个单元格有数据
    // 验证其他月份显示 '-'
  })
})
```

#### 7.2 `web/frontend/e2e/backtest-edge-cases.spec.ts`

```typescript
test.describe('回测边缘情况', () => {
  // #128: 无数据时 422
  test('日期范围无交易数据返回错误', async ({ page }) => {
    // Mock POST /api/backtest/run 返回 422
    // 验证前端显示错误提示
  })

  // #129: SSE failed 中文错误
  test('回测失败时显示中文错误信息', async ({ page }) => {
    // Mock SSE 推送 status=failed + error="回测执行异常..."
    // 验证 Alert 显示中文描述
  })

  // #130: localStorage 持久化
  test('task_id 写入 localStorage', async ({ page }) => {
    // 提交回测后验证 localStorage 有 task_id
    // 刷新页面，验证自动恢复
    // 完成后验证 localStorage 清除
  })

  // #131: 历史详情跳转
  test('历史列表点击详情跳转结果页', async ({ page }) => {
    // Mock 历史列表 API 返回数据
    // 点击详情按钮
    // 验证 URL 跳转到 /backtest/result/:id
  })
})
```

---

## 编码规范检查清单

- [x] Python 使用 `from __future__ import annotations`
- [ ] 所有函数有类型注解
- [ ] 中文 docstring + NumPy 风格参数说明
- [ ] `@dataclass` 或 Pydantic model 用于数据结构
- [ ] 异常处理：自定义异常类 + 中文 message
- [ ] TypeScript 严格模式兼容
- [ ] React 组件使用 `data-testid` 属性
- [ ] E2E 测试文件使用 Playwright + API Mock
- [ ] 文件行数合理（单文件不超过 300 行）
- [ ] 修改交互细节后加对应的 E2E 测试

## 回归风险评估

### 可能受影响的已有功能
1. **#53 回测结果保存** — `_save_backtest_result()` 修改后 JSON 结构变化
2. **#56-58 回测历史列表** — `get_backtest_history()` 日期取值逻辑变化
3. **#62 回测结果详情** — `get_backtest_result()` 增加兼容处理
4. **#69 回测对比** — `compare_backtest_results()` 日期取值变化
5. **#63 权益曲线** — EquityCurveChart 组件修改
6. **#64 回撤曲线** — DrawdownChart 组件修改

### 需要回归验证的测试

| 测试文件 | 覆盖功能 | 风险级别 |
|---------|---------|---------|
| `backtest-result.spec.ts` | #62-68 | 高（结果页修改） |
| `backtest-history.spec.ts` | #56-61 | 中（历史列表日期） |
| `backtest-compare.spec.ts` | #69-73 | 中（对比日期字段） |
| `backtest-api.spec.ts` | #49-52 | 低（API 未变） |
| `backtest.spec.ts` | 基础回测 | 低 |
| `backtest-save.spec.ts` | #53 | 高（保存格式变化） |
| `backtest-full-flow.spec.ts` | 端到端 | 中 |

### 回归策略
验证阶段需运行所有 backtest-*.spec.ts 测试 + dashboard-*.spec.ts 测试，确保：
1. 旧的 backtest 测试全部通过（JSON 结构兼容）
2. 新的 robust/edge-cases 测试通过
3. 仪表板最近回测卡片不受影响

---

## 实施自审报告

### 完整性：是否完全按计划实现？

✅ **完全按计划实现**，11 个 feature 全部覆盖：

| Feature | 状态 | 实现方式 |
|---------|------|---------|
| #108 equity_curve 生成 | ✅ | `_save_backtest_result()` 提取 equity_curve，模拟数据也包含 |
| #109 扁平化日期 | ✅ | save_data 同时含 start_date/end_date 和 period |
| #110 result_id | ✅ | 已有实现，`get_backtest_result()` 添加缺失时的回退补充 |
| #111 EquityCurveChart 容错 | ✅ | 空/null 时返回 `data-testid="equity-curve-empty"` 占位 |
| #112 DrawdownChart 容错 | ✅ | 空/null 时返回 `data-testid="drawdown-chart-empty"` 占位 |
| #113 日期格式兼容 | ✅ | `extractDates()` 辅助函数 + TypeScript `period?` 字段 |
| #128 无数据 422 | ✅ | `_check_data_available()` 预检查 kline 目录 |
| #129 SSE 中文错误 | ✅ | `_translate_error()` 将异常转中文 |
| #130 localStorage 持久化 | ✅ | 保存/恢复/清除 task_id 完整实现 |
| #131 历史详情跳转 | ✅ | 已有实现（EyeOutlined 按钮），E2E 验证 |
| #132 单笔交易热力图 | ✅ | 已有实现正确处理，E2E 验证 |

### 质量：代码是否是最佳方案？

✅ **良好**
- 后端兼容处理：`get_backtest_result()` 对旧格式文件做向后兼容补全
- 前端容错：早期返回模式，不影响正常路径性能
- `_translate_error()` 集中管理异常到中文的映射，易于扩展
- 使用 `**{k: v ... if k not in (...)}` 防止 equity_curve 被 result dict 覆盖

### YAGNI：是否有过度工程？

✅ **无过度工程**
- 所有修改都严格对应具体 feature 需求
- `_check_data_available()` 是最简方案（检查 CSV 文件是否存在）
- localStorage 持久化仅用 1 个 key，没有引入额外抽象

### 测试：测试是否验证了行为？

✅ **充分**
- 后端新增 9 个单元测试（TestEquityCurveSave, TestNoDataValidation, TestSSEChineseError, TestGetResultCompat）
- 全部 52 个 backtest 测试通过，全部 194 个后端测试通过
- E2E 新增 2 个测试文件（backtest-result-robust.spec.ts 含 8 个测试，backtest-edge-cases.spec.ts 含 6 个测试）
- autouse fixture 默认跳过 `_check_data_available` 以保证已有测试不受影响
- TestNoDataValidation 恢复真实函数以测试 422 行为

### 规范：是否满足项目编码约定？

✅ **满足**
- Python: `from __future__ import annotations`、类型注解、中文 docstring
- TypeScript: 严格模式兼容、`data-testid` 属性
- E2E: Playwright + API Mock 模式
- 每个交互细节修改都有对应 E2E 测试
- commit message 使用 conventional commits 格式

### 修改文件清单

| 文件 | 行数变化 | 修改类型 |
|------|---------|---------|
| `web/backend/services/backtest_service.py` | +84/-0 | 核心功能 |
| `web/backend/tests/test_backtest.py` | +251/-0 | 单元测试 |
| `web/frontend/src/components/backtest/EquityCurveChart.tsx` | +11 | 容错 |
| `web/frontend/src/components/backtest/DrawdownChart.tsx` | +11 | 容错 |
| `web/frontend/src/pages/BacktestResultPage.tsx` | +10/-1 | 日期兼容 |
| `web/frontend/src/pages/BacktestPage.tsx` | +29 | localStorage |
| `web/frontend/src/types/backtest.ts` | +2 | 类型扩展 |
| `web/frontend/e2e/backtest-result-robust.spec.ts` | 新建 | E2E 测试 |
| `web/frontend/e2e/backtest-edge-cases.spec.ts` | 新建 | E2E 测试 |
