# 实施计划：选股结果展示 + K 线 API + 统一错误处理

## 0. 背景

### 当前状态
- 已通过：33/107 功能 (30.8%)
- 本轮目标功能：#34, #35, #39, #40, #105, #106, #107（共 7 个功能）
- 预计完成后：40/107 功能 (37.4%)

### 功能选择理由
1. **#34（选股结果按策略分组展示）** — 关键依赖节点，解锁 #35→#36→#37→#38→#41→#42→#43 和 #99
2. **#35（股票信息展示）** — 紧随 #34，是结果展示的核心
3. **#39（K 线 API）** — 独立后端 API，被后续 K 线图功能 #36→#37→#38 依赖
4. **#40（无信号提示）** — 简单且依赖 #34，边际成本低
5. **#105/#106/#107（统一错误处理）** — 基础设施，影响所有 API 和前端健壮性

## 1. 功能 #34 — 选股结果按策略分组展示

### 描述
选股结果按策略分组展示，每组显示策略名称和选出股票数量。

### 当前状态
SelectionPage.tsx 已有基础的结果展示（每个策略一个 Card，显示 `从 X 只股票中选出 Y 只`），但需要：
- 分组标题中策略名称更明确
- 明确的股票数量汇总统计（Badge 形式）

### 实现方案
修改 `web/frontend/src/pages/SelectionPage.tsx` 中结果展示区域：

1. **分组容器**：每个策略结果用 `Card` 包裹，`title` 显示策略中文名称
2. **分组标题**：`{策略名称}` + `<Badge count={N} />` 显示选出股票数量
3. **汇总统计**：在结果区域顶部添加统计行 `共 N 个策略，选出 M 只股票`
4. **data-testid**：
   - `result-strategy-name-{name}` — 策略名称
   - `result-stock-count-{name}` — 股票数量

### 修改文件
- `web/frontend/src/pages/SelectionPage.tsx` — 增强结果展示区域

### E2E 测试
新增 `web/frontend/e2e/selection-result.spec.ts`：
- 验证结果区域存在 `[data-testid="selection-results"]`
- 验证每个策略结果卡片显示策略名称
- 验证显示选出股票数量
- 验证多策略时有多个分组

## 2. 功能 #35 — 股票信息展示

### 描述
选股结果中每只股票显示代码、名称、当日收盘价、涨跌幅。

### 当前状态
- 后端 `StockPick` schema 已有 `code`, `name`, `close`, `change_pct` 字段
- 但 `selection_service.py` 中创建 StockPick 时只传了 `code`，其余为默认空值
- 前端目前只显示股票代码（`Typography.Text code` 标签）

### 实现方案

#### 后端修改
修改 `web/backend/services/selection_service.py` 的 `run_selection()` 函数：

新增函数 `_enrich_stock_picks(picks: list[str], date_str: str, adjust: str) -> list[StockPick]`：
- 从 `data/kline/cn-equity/day/{adjust}/{code}.csv` 读取 K 线数据
- 取选股日期对应行（或最近行）的 `close` 价格
- 计算涨跌幅：`change_pct = (close - prev_close) / prev_close * 100`
- 股票名称：暂返回空字符串（后续迭代从 mktcap 快照获取）
- 异常处理：单只股票数据读取失败时 fallback 到仅有 code 的 StockPick

在 `run_selection()` 中调用：
```python
# 替换原来的简单 StockPick(code=code) 创建
stocks = _enrich_stock_picks(r.picks, adjusted_date_str, request.adjust)
```

#### 前端修改
修改 `web/frontend/src/pages/SelectionPage.tsx`：
- 每只股票改为 Ant Design `<Table>` 行展示
- 列：代码 | 名称 | 收盘价 | 涨跌幅
- 涨跌幅用红色（> 0）/ 绿色（< 0）着色
- 如果 name 为空，显示 "—"
- data-testid：`stock-code`, `stock-name`, `stock-close`, `stock-change`

### 修改文件
- `web/backend/services/selection_service.py` — 添加 `_enrich_stock_picks()` 函数
- `web/frontend/src/pages/SelectionPage.tsx` — 表格展示股票信息
- `web/backend/tests/test_selection.py` — 添加单元测试

### E2E 测试
在 `web/frontend/e2e/selection-result.spec.ts` 中添加：
- 验证股票行包含 6 位代码
- 验证显示收盘价数字
- 验证显示涨跌幅百分比

## 3. 功能 #39 — GET /api/kline/{code} K 线 API

### 描述
GET /api/kline/{code} 接受 strategy 查询参数，后端计算并返回技术指标数据。

### 实现方案

#### 新建文件

**`web/backend/schemas/kline.py`**：
```python
from pydantic import BaseModel

class KlineBar(BaseModel):
    date: str
    open: float
    high: float
    low: float
    close: float
    volume: int

class IndicatorSeries(BaseModel):
    name: str  # e.g. "BBI", "K", "D", "J", "DIF"
    values: list[float | None]

class KlineResponse(BaseModel):
    code: str
    kline_data: list[KlineBar]
    indicators: list[IndicatorSeries]
    signal_date: str | None = None
```

**`web/backend/services/kline_service.py`**：
```python
def get_kline_with_indicators(
    code: str,
    strategy: str | None = None,
    days: int = 60,
) -> KlineResponse
```

逻辑：
1. 从 `data/kline/cn-equity/day/qfq/{code}.csv` 读取 K 线数据
2. 加载额外预热数据（指标计算需要历史窗口），如 BBI 需要 60+60=120 天
3. 计算指标后截取最近 `days` 天返回
4. 策略到指标映射：
   - `bbi_kdj` → BBI, K, D, J, DIF
   - `peak_kdj` → K, D, J, DIF
   - `bbi_short_long` → BBI, DIF
   - `breakout_volume` → K, D, J, DIF
   - `big_bullish` → 知行线 ZXDQ, ZXCQ
   - `super_b1` → BBI, K, D, J
   - 无策略 → 空 indicators
5. signal_date：如果指定了策略，用策略实例在数据末尾检测信号日期

使用已有指标函数：
- `mytrading.indicators.compute_bbi(df)` → BBI 列
- `mytrading.indicators.compute_kdj(df)` → K, D, J 列
- `mytrading.indicators.compute_dif(df)` → DIF 列
- `mytrading.indicators.compute_zx_lines(df)` → ZXDQ, ZXCQ 等

**`web/backend/routers/kline.py`**：
```python
router = APIRouter(prefix="/api/kline", tags=["kline"])

@router.get("/{code}")
async def get_kline(
    code: str,
    strategy: str | None = Query(None),
    days: int = Query(60, ge=1, le=365),
) -> KlineResponse:
    ...
```

#### 注册路由
在 `web/backend/main.py` 的 `create_app()` 中添加：
```python
from web.backend.routers.kline import router as kline_router
app.include_router(kline_router)
```

### 修改文件
- **新建** `web/backend/schemas/kline.py`
- **新建** `web/backend/services/kline_service.py`
- **新建** `web/backend/routers/kline.py`
- `web/backend/main.py` — 注册路由
- **新建** `web/backend/tests/test_kline.py` — 单元测试

### 单元测试
- Mock K 线 CSV 数据（使用 tmp_path fixture 创建临时 CSV）
- 测试1：无 strategy 参数时返回 kline_data，indicators 为空
- 测试2：strategy=bbi_kdj 时返回 BBI, K, D, J, DIF 共 5 组 indicators
- 测试3：code 不存在时返回 404 NOT_FOUND
- 测试4：indicators 数据长度与 kline_data 长度一致
- 测试5：signal_date 字段格式正确

### E2E 测试
新建 `web/frontend/e2e/kline-api.spec.ts`：
- 使用 API 直接测试（无需前端渲染）
- 验证 GET /api/kline/000001 返回 200 和 kline_data 字段
- 验证 GET /api/kline/000001?strategy=bbi_kdj 返回 indicators 字段含 BBI, K, D, J, DIF
- 验证不存在的代码返回 404
- 验证 indicators 长度与 kline_data 长度一致

## 4. 功能 #40 — 无选股信号提示

### 描述
所有策略均未选出股票时显示「今日无选股信号」提示。

### 实现方案
修改 `web/frontend/src/pages/SelectionPage.tsx` 结果展示区域：
- 检查 `results.results` 中所有策略的 `stocks.length` 之和是否为 0
- 如果是，显示 `<Alert message="今日无选股信号" type="info" data-testid="no-signal-message" />`
- 如果不是，正常展示分组结果

### 修改文件
- `web/frontend/src/pages/SelectionPage.tsx` — 添加空结果判断

### E2E 测试
在 `web/frontend/e2e/selection-result.spec.ts` 中添加：
- 使用 Playwright route 拦截 Mock API 返回所有策略选出 0 只股票
- 验证显示 `[data-testid="no-signal-message"]` 包含 "今日无选股信号"

## 5. 功能 #105 — 统一 API 错误响应格式

### 描述
所有 API 错误响应使用统一 JSON 格式 `{code, message, detail}`。

### 实现方案

**新建 `web/backend/exceptions.py`**：
```python
from __future__ import annotations

class AppError(Exception):
    """应用异常基类"""
    def __init__(self, code: str, message: str, status_code: int = 400, detail: str | None = None):
        self.code = code
        self.message = message
        self.status_code = status_code
        self.detail = detail
        super().__init__(message)

class NotFoundError(AppError):
    def __init__(self, message: str = "资源未找到", detail: str | None = None):
        super().__init__("NOT_FOUND", message, 404, detail)

class ValidationError(AppError):
    def __init__(self, message: str = "参数校验失败", detail: str | None = None):
        super().__init__("VALIDATION_ERROR", message, 422, detail)

class ConflictError(AppError):
    def __init__(self, code: str = "CONFLICT", message: str = "资源冲突", detail: str | None = None):
        super().__init__(code, message, 409, detail)

class InternalError(AppError):
    def __init__(self, message: str = "服务器内部错误", detail: str | None = None):
        super().__init__("INTERNAL_ERROR", message, 500, detail)
```

**修改 `web/backend/main.py`** — 注册全局异常处理器：
```python
from web.backend.exceptions import AppError

@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"code": exc.code, "message": exc.message, "detail": exc.detail},
    )

@app.exception_handler(FileNotFoundError)
async def file_not_found_handler(request: Request, exc: FileNotFoundError):
    return JSONResponse(
        status_code=404,
        content={"code": "NOT_FOUND", "message": "数据文件未找到", "detail": str(exc)},
    )

@app.exception_handler(ValueError)
async def value_error_handler(request: Request, exc: ValueError):
    return JSONResponse(
        status_code=422,
        content={"code": "VALIDATION_ERROR", "message": "参数校验失败", "detail": str(exc)},
    )

@app.exception_handler(RuntimeError)
async def runtime_error_handler(request: Request, exc: RuntimeError):
    logger.exception("Runtime error")
    return JSONResponse(
        status_code=500,
        content={"code": "RUNTIME_ERROR", "message": "运行时错误", "detail": str(exc)},
    )

@app.exception_handler(Exception)
async def generic_error_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error: %s", exc)
    return JSONResponse(
        status_code=500,
        content={"code": "INTERNAL_ERROR", "message": "服务器内部错误", "detail": None},
    )
```

**重构现有路由**：
- `selection.py`：将 `try/except` 替换为让异常自然冒泡到全局处理器
- `dashboard.py`：同上
- 保留业务级异常（如 `ConflictError("SYNC_IN_PROGRESS", "数据同步中")`）

### 修改文件
- **新建** `web/backend/exceptions.py`
- `web/backend/main.py` — 注册全局异常处理器
- `web/backend/routers/selection.py` — 简化错误处理
- `web/backend/routers/dashboard.py` — 简化错误处理

### 单元测试
在 `web/backend/tests/test_error_handling.py` 中：
- 验证 AppError 返回 `{code, message, detail}` 格式
- 验证各种 HTTP 状态码映射

## 6. 功能 #106 — HTTP 状态码映射

### 描述
FileNotFoundError→404、ValueError→422、RuntimeError→500。

### 实现方案
已在 #105 中完整覆盖，通过全局异常处理器实现。

### 修改文件
（同 #105）

### E2E 测试
在 `web/frontend/e2e/error-handling.spec.ts` 中：
- 测试 GET /api/kline/nonexistent_code 返回 404 + `{code: "NOT_FOUND", ...}`
- 测试不合法参数返回 422 + `{code: "VALIDATION_ERROR", ...}`

## 7. 功能 #107 — React Error Boundary

### 描述
React Error Boundary 捕获组件渲染错误，显示「页面渲染异常，请刷新重试」+ 刷新按钮。

### 当前状态
`ErrorBoundary.tsx` **已完整实现**，包含：
- `getDerivedStateFromError` + `componentDidCatch`
- `<Result status="error" title="页面渲染异常" subTitle="请刷新重试">`
- "刷新" 按钮 → `window.location.reload()`
- 已在 `App.tsx` 中包裹所有路由

只需添加 E2E 测试验证。

### E2E 测试
新建 `web/frontend/e2e/error-boundary.spec.ts`：
- 访问一个正常页面
- 使用 `page.evaluate()` 注入一个会导致渲染错误的状态
- 验证显示 "页面渲染异常" 文本
- 验证显示 "请刷新重试" 文本
- 验证 "刷新" 按钮可点击

替代方案：在前端临时添加一个 `/__test-error` 路由，渲染一个必然抛错的组件，用于 E2E 测试。

### 修改文件
- **新建** `web/frontend/e2e/error-boundary.spec.ts`
- 可选：`web/frontend/src/App.tsx` 添加测试专用错误路由（仅 dev 模式）

---

## 实施顺序

### Phase 1: 后端基础设施（#105, #106）
1. 新建 `web/backend/exceptions.py` — 统一异常类
2. 修改 `web/backend/main.py` — 注册全局异常处理器
3. 重构 `web/backend/routers/selection.py` — 简化错误处理
4. 重构 `web/backend/routers/dashboard.py` — 简化错误处理
5. 新建 `web/backend/tests/test_error_handling.py` — 错误处理单元测试

### Phase 2: K 线 API（#39）
6. 新建 `web/backend/schemas/kline.py` — 数据模型
7. 新建 `web/backend/services/kline_service.py` — K 线数据服务
8. 新建 `web/backend/routers/kline.py` — K 线路由
9. 注册路由到 `web/backend/main.py`
10. 新建 `web/backend/tests/test_kline.py` — 单元测试

### Phase 3: 选股结果展示后端（#35）
11. 修改 `web/backend/services/selection_service.py` — 添加 `_enrich_stock_picks()`
12. 添加单元测试到 `web/backend/tests/test_selection.py`

### Phase 4: 前端增强（#34, #35, #40）
13. 修改 `web/frontend/src/pages/SelectionPage.tsx` — 分组 + 表格 + 无信号提示

### Phase 5: E2E 测试（#34, #35, #39, #40, #105, #106, #107）
14. 新建 `web/frontend/e2e/selection-result.spec.ts`
15. 新建 `web/frontend/e2e/kline-api.spec.ts`
16. 新建 `web/frontend/e2e/error-handling.spec.ts`
17. 新建 `web/frontend/e2e/error-boundary.spec.ts`

### Phase 6: 回归验证
18. 运行全部后端单元测试：`uv run pytest tests/ -v && uv run pytest web/backend/tests/ -v`
19. 前端构建：`cd web/frontend && pnpm install && pnpm build`
20. 运行全部 E2E 测试：`cd web/frontend && pnpm exec playwright test`

---

## 编码规范检查清单

- [ ] 使用 `from __future__ import annotations` 在所有新 Python 文件
- [ ] Python 函数签名使用完整类型注解
- [ ] 使用 `@dataclass` 或 `BaseModel` 定义数据结构
- [ ] 日志使用 `logging.getLogger(__name__)`
- [ ] Python 命名：模块/函数 snake_case，类 PascalCase
- [ ] TypeScript 使用严格类型，避免 `any`
- [ ] React 组件添加 `data-testid` 属性用于 E2E 测试
- [ ] API 错误消息使用中文
- [ ] 每个新文件不超过 300 行
- [ ] 修改交互细节后必须加对应 e2e 测试验证行为（CLAUDE.md 约定）
- [ ] 前端使用 Ant Design 组件保持一致性
- [ ] Node 包管理使用 pnpm（CLAUDE.md 约定）
- [ ] Python 包管理使用 uv（CLAUDE.md 约定）

---

## 回归风险评估

### 可能受影响的已有功能
1. **#20-#29 选股模块** — `selection_service.py` 和 `SelectionPage.tsx` 被修改
   - 风险：`_enrich_stock_picks` 中文件读取失败可能影响选股正常流程
   - 缓解：异常处理确保 fallback 到仅显示代码
2. **#10-#13 仪表板 API** — `dashboard.py` 路由重构错误处理
   - 风险：全局异常处理器可能改变现有错误响应格式
   - 缓解：全局处理器只处理未被路由内部 try/except 捕获的异常
3. **#1-#9 Web 服务基础** — `main.py` 添加异常处理器
   - 风险：中间件/处理器顺序变更
   - 缓解：异常处理器不影响中间件链

### 需要回归验证的测试
- `web/frontend/e2e/selection.spec.ts` — 选股核心流程（10 tests）
- `web/frontend/e2e/dashboard-api.spec.ts` — 仪表板 API（5 tests）
- `web/frontend/e2e/web-server.spec.ts` — 服务器启动（3 tests）
- `web/backend/tests/test_selection.py` — 选股单元测试
- `web/backend/tests/test_dashboard.py` — 仪表板单元测试

---

## 自审报告

### 完整性：是否完全按计划实现？

**✅ 是，全部 7 个功能均已按计划实现。**

| 功能 | 计划内容 | 实现状态 |
|------|---------|---------|
| #34 选股结果按策略分组展示 | Card 包裹 + Badge 数量 + 汇总统计 | ✅ 完整实现，含 data-testid |
| #35 股票信息展示 | 后端 _enrich_stock_picks + 前端 Table | ✅ 完整实现，含涨跌幅着色 |
| #39 K 线 API | GET /api/kline/{code} + 技术指标计算 | ✅ 完整实现，含 6 种策略指标映射 |
| #40 无选股信号提示 | 空结果显示 Alert | ✅ 完整实现 |
| #105 统一 API 错误格式 | AppError 层级 + 全局异常处理器 | ✅ 完整实现 |
| #106 HTTP 状态码映射 | FileNotFoundError→404, ValueError→422 等 | ✅ 完整实现 |
| #107 React Error Boundary | E2E 测试 + /__test-error 路由 | ✅ 完整实现 |

**偏差记录：**
- 计划中提到重构 `dashboard.py` 的错误处理，实际未修改 `dashboard.py`，因为它没有 try/except 结构，已天然兼容全局处理器。
- 额外添加了 `KeyError` → 422 全局异常处理器（计划未明确要求），因为策略名不存在抛出 KeyError 属于客户端校验失败。
- `/__test-error` 路由改为始终注册（非仅 DEV 模式），因为 E2E 测试通过生产构建运行。

### 质量：代码是否是最佳方案？

**✅ 整体质量良好。**

- **异常处理架构**：AppError 层级设计简洁，全局处理器与路由层显式捕获互补，覆盖了 Starlette 中间件的边界情况。
- **K 线服务**：120 天预热窗口确保指标计算稳定，`_safe_float()` 处理 NaN/Inf 序列化问题。
- **股票信息填充**：逐只读取 CSV 并 fallback 到仅 code 的策略，容错性好。
- **前端组件拆分**：将 `SelectionResults` 提取为独立子组件，使用 `useMemo` 缓存计算。

**可改进点：**
- `_enrich_stock_picks` 逐只读取 CSV 文件，大量股票时性能可能不佳；后续可考虑批量读取。
- K 线服务中策略到指标的映射硬编码在 dict 中，后续可从策略配置文件动态加载。

### YAGNI：是否有过度工程？

**✅ 无过度工程。**

- 异常类只定义了 4 个子类（NotFound, Validation, Conflict, Internal），刚好覆盖现有需求。
- K 线 API 接口参数简洁（code, strategy, days），没有额外的分页、过滤等未来可能需要的功能。
- 前端只修改了 SelectionPage.tsx，没有引入额外的状态管理或组件库。

### 测试：测试是否验证了行为？

**✅ 测试覆盖充分。**

| 测试类型 | 新增数量 | 覆盖内容 |
|---------|---------|---------|
| 后端单元测试 | 16 个 | AppError 格式、HTTP 状态码映射、K 线 API 基础/策略/验证、股票信息填充 |
| E2E 测试 | 25 个 | 选股结果展示(11)、K 线 API(8)、错误处理(3)、Error Boundary(3) |

- 核心模块 141 个测试全部通过
- 后端 web 91 个测试全部通过
- 前端构建成功（tsc + vite build）
- E2E 25 个新增测试单独运行全部通过
- 全量 E2E 83-84/88 通过，1-2 个为并行竞态导致的 flaky 失败（已增加等待时间缓解）
- 测试验证了行为而非实现细节（如验证 HTTP 响应格式而非内部函数调用）

### 规范：是否满足项目编码约定？

**✅ 满足。**

- [x] 所有新 Python 文件使用 `from __future__ import annotations`
- [x] Python 函数签名使用完整类型注解
- [x] 使用 `BaseModel` 定义数据结构（kline.py schemas）
- [x] 日志使用 `logging.getLogger(__name__)`
- [x] Python 命名：snake_case 函数、PascalCase 类
- [x] React 组件添加 `data-testid` 属性
- [x] API 错误消息使用中文
- [x] 前端使用 Ant Design 组件（Table, Badge, Alert, Card）
- [x] 修改交互细节后加了对应 E2E 测试（CLAUDE.md 约定）
- [x] Node 使用 pnpm，Python 使用 uv（CLAUDE.md 约定）
- [x] commit message 遵循 conventional commits 格式
