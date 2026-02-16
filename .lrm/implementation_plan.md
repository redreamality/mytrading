# 实施计划：选股模块增强 + 历史记录 API + 优雅关闭 (#5, #21, #25, #26, #28, #29, #32, #33)

## 0. 背景：为什么选这些功能

### 当前状态
- **16/33 功能通过**（48.5%）：#1-4, #7-13, #20, #22-24, #27
- **8 轮迭代**：选股模块核心已实现（策略列表、复权选择、执行选股、持久化）
- **剩余 17 个功能中，8 个依赖已全部满足**，可立即实施

### 依赖分析
```
Feature #5  (Ctrl+C 优雅关闭)         ← 依赖 #1 ✓
Feature #21 (日期选择器默认最近交易日)  ← 依赖 #10✓, #20✓
Feature #25 (spinner + 计时器)         ← 依赖 #24✓
Feature #26 (按钮防重复提交)           ← 依赖 #24✓
Feature #28 (90天自动清理)             ← 依赖 #27✓
Feature #29 (非交易日回退 + Toast)     ← 依赖 #24✓
Feature #32 (历史选股记录列表 API)     ← 依赖 #27✓
Feature #33 (选股详情 API)             ← 依赖 #27✓
```

### 本轮实施后解锁
- #19 (数据过期警告条样式) ← 依赖 #14（仍需 #14 先通过）
- #30, #31 在后续迭代实施（需数据管理模块支撑）

### 预期成果
- 8 个功能全部通过 → 总进度 **24/33**（72.7%）
- 选股模块基本完整（仅剩 #30, #31 涉及数据同步联动）
- 后端提供完整的选股历史 API
- 用户可查看历史选股记录

---

## 1. 功能编号和描述

| ID | 模块 | 类型 | 描述 | 验收标准 |
|----|------|------|------|----------|
| 5 | web-server | functional | Ctrl+C 优雅关闭 | 发送 SIGINT 后无错误输出，端口释放 |
| 21 | selection | functional | 日期选择器默认最近交易日 | 默认值 = `GET /api/dashboard/overview` 的 `latest_trading_date` |
| 25 | selection | functional | spinner + 已耗时计时器 | 选股中显示 spinner + 秒数递增，完成后消失 |
| 26 | selection | functional | 执行期间按钮禁用 | 点击后立即禁用，完成后恢复 |
| 28 | selection | functional | 90天自动清理 | 执行选股后自动删除 >90 天的旧文件 |
| 29 | selection | functional | 非交易日回退 + Toast | 选择周末自动回退到周五，Toast 提示 |
| 32 | selection | functional | GET /api/selection/history | 返回选股历史列表，含 strategy/date/stock_count |
| 33 | selection | functional | GET /api/selection/{id} | 返回某次选股的完整详细结果 |

---

## 2. 需要修改/创建的文件列表

### 后端修改

| 文件路径 | 操作 | 说明 |
|----------|------|------|
| `web/backend/services/selection_service.py` | **修改** | 新增 `cleanup_old_results()` (#28), `get_selection_history()` (#32), `get_selection_detail()` (#33), `_adjust_to_trading_day()` (#29) |
| `web/backend/routers/selection.py` | **修改** | 新增 `GET /history`, `GET /{item_id:path}` 路由 |
| `web/backend/schemas/selection.py` | **修改** | 新增 `SelectionHistoryItem`, `SelectionDetailResponse`, `SelectionRunResponse` 扩展字段 |
| `web/backend/tests/test_selection.py` | **修改** | 新增 history/detail/cleanup/trading_day 单元测试 |

### 前端修改

| 文件路径 | 操作 | 说明 |
|----------|------|------|
| `web/frontend/src/pages/SelectionPage.tsx` | **修改** | 添加日期选择器 (#21), spinner+计时器 (#25), 按钮禁用 (#26), Toast (#29) |
| `web/frontend/src/api/selection.ts` | **修改** | 新增 `fetchHistory()`, `fetchDetail()` API 函数 |
| `web/frontend/src/types/selection.ts` | **修改** | 新增 `SelectionHistoryItem`, `SelectionDetailResponse` 类型 |

### E2E 测试

| 文件路径 | 操作 | 说明 |
|----------|------|------|
| `web/frontend/e2e/selection.spec.ts` | **修改** | 新增 #21, #25, #26, #29 E2E 测试 |
| `web/frontend/e2e/selection-history.spec.ts` | **新建** | #32, #33 API E2E 测试 |
| `web/frontend/e2e/web-server.spec.ts` | **修改** | 新增 #5 Ctrl+C 优雅关闭测试 |

### 可能需要检查/确认

| 文件路径 | 操作 | 说明 |
|----------|------|------|
| `src/mytrading/cli/web.py` | **查看** | 确认 uvicorn 已正确处理 SIGINT (#5) |
| `web/frontend/src/api/dashboard.ts` | **查看** | 确认已有 `fetchDashboardOverview` 函数 (#21) |
| `web/frontend/package.json` | **查看** | 确认 dayjs 依赖已存在（Ant Design 5 内置） |

---

## 3. 具体实现方案

### Phase 1: Feature #5 — Ctrl+C 优雅关闭

**现状分析**: uvicorn 默认已注册 SIGINT/SIGTERM 信号处理器，会优雅关闭服务。关键是确保：
1. uvicorn 的信号处理器未被覆盖
2. 关闭时无未处理异常输出（无 Traceback）
3. 端口正确释放

**实现**: 查看 `src/mytrading/cli/web.py`，确认 uvicorn.run() 调用未禁用信号处理。如需修改，确保传递 `install_signal_handlers=True`（默认行为）。

**E2E 测试**: 在 `web-server.spec.ts` 新增测试，使用 `spawn` 启动独立服务进程，发送 SIGINT，验证无 Traceback 输出且退出码正常。

**Windows 注意**: Windows 上 SIGINT 行为不同，可能需要用 `process.kill('SIGINT')` 或 `taskkill`。如 E2E 不稳定，退而使用后端单元测试覆盖。

### Phase 2: Feature #28 — 90天自动清理

**新增函数** `cleanup_old_results(output_dir: Path | None = None) -> int`:
- 扫描 `output/selection/` 下所有 `.json` 文件
- 删除 `mtime` 早于 90 天前的文件
- 清理遗留空目录
- 返回删除文件数

**集成点**: 在 `run_selection()` 末尾调用，用 try/except 包裹避免影响正常流程。

### Phase 3: Feature #29 — 非交易日回退

**新增函数** `_adjust_to_trading_day(date_str: str) -> tuple[str, str | None]`:
- 周六 → 回退 1 天到周五
- 周日 → 回退 2 天到周五
- 其他 / "today" → 不变
- 返回 `(adjusted_date, original_date_if_adjusted)`

**Schema 扩展**: `SelectionRunResponse` 新增 `date_adjusted: bool`, `original_date: str | None`, `adjusted_date: str | None`

**前端 Toast**: 响应中 `date_adjusted=true` 时显示 `message.info()`

### Phase 4: Feature #21 — 日期选择器

**前端修改**:
- `useState<string>('')` 替换 `useState<string>('today')`
- `useEffect` 加载 `/api/dashboard/overview` 获取 `latest_trading_date` 作为默认值
- 使用 Ant Design `DatePicker` + `dayjs` 实现日期选择
- `data-testid="date-picker"` 用于 E2E 测试

**布局**: 日期选择器放在「参数设置」卡片中，与复权方式同一行（各占 Col span=12）

### Phase 5: Feature #25 — Spinner + 计时器

**前端修改**:
- 新增 `elapsedSeconds` state + `timerRef` ref
- `startTimer()` / `stopTimer()` 函数
- `handleRunSelection` 中调用 `startTimer()` / `stopTimer()`
- loading 状态时显示 `<Card data-testid="selection-loading">` 包含 `<Spin>` + `<Typography.Text data-testid="elapsed-timer">`
- `useEffect` cleanup 确保 timer 不泄漏

### Phase 6: Feature #26 — 执行期间按钮禁用

**现状**: 已实现！`isRunDisabled = selectedStrategies.length === 0 || loading` 已包含 loading 条件。
**只需添加 E2E 测试验证行为**。

### Phase 7: Feature #32 & #33 — 历史记录 API

**Schema 新增**:
```python
class SelectionHistoryItem(BaseModel):
    id: str  # 格式 "{date_dir}/{strategy}"
    strategy: str
    date: str
    stock_count: int
    elapsed_seconds: float | None = None
    created_at: str | None = None

class SelectionDetailResponse(BaseModel):
    strategy: str
    date: str
    picks: list[str]
    total_stocks: int
    elapsed_seconds: float
```

**服务新增**:
- `get_selection_history()`: 扫描 `output/selection/` 所有 JSON（跳过 summary.json），按日期降序
- `get_selection_detail(item_id)`: 读取 `output/selection/{item_id}.json`，不存在返回 None

**路由新增**:
- `GET /api/selection/history` → `list[SelectionHistoryItem]`
- `GET /api/selection/{item_id:path}` → `SelectionDetailResponse`（404 if not found）

**⚠️ 路由顺序**: `/strategies` → `/run` → `/history` → `/{item_id:path}`（path converter 贪婪匹配，必须最后）

---

## 4. TDD 测试策略

### 后端单元测试（新增到 test_selection.py）

| 测试类 | 功能 | 测试用例 |
|--------|------|----------|
| `TestCleanupOldResults` | #28 | old_files_deleted, empty_dirs_removed, no_files_no_error |
| `TestAdjustToTradingDay` | #29 | saturday→friday, sunday→friday, weekday_no_change, today_no_change |
| `TestGetSelectionHistory` | #32 | returns_200, returns_list, history_item_fields, sorted_descending |
| `TestGetSelectionDetail` | #33 | nonexistent_404, existing_200_with_fields |

### E2E 测试

| 测试文件 | 功能 | 测试用例 |
|----------|------|----------|
| `selection.spec.ts` 新增 | #21 | 日期选择器默认值为最近交易日 |
| `selection.spec.ts` 新增 | #25 | 选股中 spinner + 计时器可见 |
| `selection.spec.ts` 新增 | #26 | 执行期间按钮禁用 |
| `selection.spec.ts` 新增 | #29 | （需条件测试，依赖日期选择） |
| `selection-history.spec.ts` 新建 | #32 | 历史列表 200、字段完整、降序排列 |
| `selection-history.spec.ts` 新建 | #33 | 详情 200、字段完整、404 不存在 |
| `web-server.spec.ts` 新增 | #5 | SIGINT 优雅关闭无 Traceback |

---

## 5. 编码规范检查清单

### Python 后端
- [ ] `from __future__ import annotations` 在文件顶部
- [ ] 函数签名有完整类型标注
- [ ] snake_case 命名
- [ ] 模块/函数使用中文 docstring
- [ ] Pydantic BaseModel 用于请求/响应验证
- [ ] `logging.getLogger(__name__)` 用于日志
- [ ] 异常处理：try/except + HTTPException
- [ ] 文件行数合理（每文件 < 200 行）
- [ ] 路由注册顺序正确（/history 在 /{item_id:path} 之前）

### TypeScript/React 前端
- [ ] TypeScript 接口使用 PascalCase
- [ ] React 函数组件 + hooks
- [ ] Ant Design 组件保持 UI 一致性
- [ ] 组件有 `data-testid` 属性
- [ ] 中文 UI 文案
- [ ] `useRef` 管理 timer，`useEffect` cleanup
- [ ] dayjs 与 Ant Design DatePicker 集成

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
| #1-4 Web 服务基础 | **极低** | #5 仅添加 E2E 验证 |
| #7-9 静态文件/中间件 | **极低** | 不修改 |
| #10-13 仪表板 API | **极低** | 不修改 dashboard 代码 |
| #20 策略多选列表 | **低** | SelectionPage 修改，需验证 checkbox 不变 |
| #22 复权方式下拉框 | **低** | 参数卡片新增日期列，布局变化 |
| #23 按钮禁用状态 | **低** | isRunDisabled 逻辑不变 |
| #24 选股 API | **中** | run_selection 末尾新增 cleanup + 日期回退 |
| #27 结果持久化 | **低** | 持久化逻辑不变 |

### 需要回归验证的测试

| 测试 | 预期 |
|------|------|
| `uv run pytest tests/ -v` | 141/141 pass |
| `uv run pytest web/backend/tests/ -v` | 全部 pass（含新增） |
| `cd web/frontend && pnpm build` | 构建成功 |
| `e2e/web-server.spec.ts` | pass（含 #5 新增） |
| `e2e/dashboard-api.spec.ts` | 5/5 pass |
| `e2e/dashboard-ui.spec.ts` | pass |
| `e2e/selection.spec.ts` | pass（含新增） |
| `e2e/selection-history.spec.ts` | pass（新建） |

---

## 7. 实施步骤顺序

### Step 1: 后端 Schema 扩展
- `web/backend/schemas/selection.py`：新增模型 + 扩展字段

### Step 2: 后端服务扩展
- `web/backend/services/selection_service.py`：新增 4 个函数，修改 run_selection

### Step 3: 后端路由扩展
- `web/backend/routers/selection.py`：新增 2 个路由（注意顺序）

### Step 4: 后端单元测试
- `web/backend/tests/test_selection.py`：新增 4 个测试类
- 运行验证

### Step 5: 后端回归验证
- `uv run pytest web/backend/tests/ -v` && `uv run pytest tests/ -v`

### Step 6: 前端类型和 API 扩展
- `types/selection.ts` + `api/selection.ts`

### Step 7: 前端 SelectionPage 增强
- 日期选择器 (#21) + spinner/计时器 (#25) + Toast (#29)
- 确认 dayjs 可用

### Step 8: 前端构建验证
- `pnpm build`

### Step 9: Ctrl+C 优雅关闭 (#5)
- 检查 cli/web.py
- 编写 E2E 测试

### Step 10: E2E 测试
- 修改 selection.spec.ts
- 新建 selection-history.spec.ts
- 修改 web-server.spec.ts

### Step 11: 全量回归
- 后端全量 + E2E 全量 + 构建验证

---

## 8. 技术决策

1. **非交易日回退仅处理周末**：不考虑法定节假日，需要交易日历数据源。周末覆盖最常见场景。
2. **90 天清理在选股后触发**：简单，无需定时任务或额外基础设施。
3. **历史记录 API 扫描文件系统**：个人工具场景，文件量有限，不引入数据库。
4. **item_id 格式 `{date_dir}/{strategy}`**：利用文件系统路径作为自然 ID。
5. **DatePicker 使用 dayjs**：Ant Design 5 内置支持。
6. **Feature #5 兼容性**：Windows 上 SIGINT 行为不同，可能需后端单元测试兜底。
7. **路由顺序**：`/{item_id:path}` 必须最后注册，避免贪婪匹配吞噬 `/history`。
8. **SelectionRunResponse 向后兼容**：新增字段有默认值。

---

## 9. Implementer 注意事项

1. **路由注册顺序**: `/strategies` → `/run` → `/history` → `/{item_id:path}`
2. **Windows SIGINT**: 如 E2E 不稳定，用后端单元测试覆盖
3. **dayjs**: 检查 package.json，Ant Design 5 应已包含
4. **DatePicker data-testid**: 可能需包裹 div 传递
5. **Timer 内存泄漏**: useEffect cleanup 必须调用 stopTimer()
6. **cleanup 异常安全**: try/except 包裹，不影响选股
7. **E2E 超时**: 选股测试需 `test.setTimeout(600000)`
8. **条件断言**: 无数据时用 if 条件判断
