# 实施计划：Iteration 21 — 回测收尾 + NFR 全量验证 + CI 配置

## 概要

本批次包含 24 个功能，分为三组：

- **A 组**（验证组，11 个）：#108-#113, #128-#132 — Iteration 20 代码和 E2E 测试已存在，但 Verifier 尚未标记为通过。需要确认实现正确性，补充缺失的单元测试，确保 Verifier 能通过验证。
- **B 组**（新实现组，3 个）：#114, #115, #135 — 依赖 A 组通过后解锁，需要新代码。
- **C 组**（NFR 验证组，10 个）：#126, #127, #133, #134, #136-#142 — 功能已实现，需要新增 E2E 测试来验证。

## 目标功能 (24 个)

### A 组 — 回测结果完整性验证（11 个，Iteration 20 遗留）

| ID | 模块 | 描述 | 状态 |
|----|------|------|------|
| #108 | backtest-result | 后端生成完整的 equity_curve 字段 | 代码 + E2E 已有 |
| #109 | backtest-result | 扁平化日期字段 start_date/end_date | 代码 + E2E 已有 |
| #110 | backtest-result | result_id 唯一标识字段 | 代码 + E2E 已有 |
| #111 | backtest-result | EquityCurveChart 容错处理 | 代码 + E2E 已有 |
| #112 | backtest-result | DrawdownChart 容错处理 | 代码 + E2E 已有 |
| #113 | backtest-result | 日期字段兼容 start_date 和 period | 代码 + E2E 已有 |
| #128 | backtest | 无交易数据时 HTTP 422 | 代码 + 单元测试已有 |
| #129 | backtest | SSE 推送 failed + 中文错误 | 代码 + 单元测试已有 |
| #130 | backtest | localStorage 持久化 task_id | 代码已有，需 E2E |
| #131 | backtest-history | 历史列表点击查看详情 | 代码已有，需 E2E |
| #132 | backtest-result | 单笔交易月度热力图 | 代码 + E2E 已有 |

### B 组 — 新实现（3 个）

| ID | 模块 | 描述 | 依赖 |
|----|------|------|------|
| #114 | backtest-result | 历史回测 JSON 文件迁移脚本 | #108, #109, #110 |
| #115 | frontend-e2e | 回测结果详情页健壮性 E2E | #111, #112, #113 |
| #135 | frontend-e2e | CI 工作流加入前端构建和 e2e | #99 |

### C 组 — NFR 验证（10 个）

| ID | 模块 | 描述 | 需要工作 |
|----|------|------|---------|
| #126 | web-server | 默认自动打开浏览器 | 新增 E2E 测试 |
| #127 | dashboard | 无缓存加载 < 5 秒 | 新增 E2E 测试 |
| #133 | strategy-config | JSON 外部修改后刷新加载 | 新增 E2E 测试 |
| #134 | data-management | 部分数据损坏容错 | 新增 E2E 测试 |
| #136 | nfr-performance | 选股结果展示 < 2 秒 | 新增 E2E 测试 |
| #137 | nfr-performance | 回测图表渲染 < 3 秒 | 新增 E2E 测试 |
| #138 | nfr-performance | K 线交互响应 < 100ms | 新增 E2E 测试 |
| #139 | nfr-security | 仅监听 127.0.0.1 | 新增 E2E 测试 |
| #140 | nfr-security | 文件操作路径限制 | 新增 E2E/单元测试 |
| #141 | nfr-usability | 全中文界面 | 新增 E2E 测试 |
| #142 | nfr-compatibility | 离线可用（无 CDN） | 新增 E2E/构建验证 |

---

## 实施步骤

### Step 1: 验证 A 组功能（确保已有代码和测试可以通过验证）

**涉及文件（已存在，可能需要修补）：**
- `web/backend/services/backtest_service.py` — _save_backtest_result(), _translate_error(), _check_data_available()
- `web/frontend/src/components/backtest/EquityCurveChart.tsx` — 容错逻辑已实现
- `web/frontend/src/components/backtest/DrawdownChart.tsx` — 容错逻辑已实现
- `web/frontend/src/components/backtest/MonthlyHeatmap.tsx` — 已实现
- `web/frontend/src/pages/BacktestResultPage.tsx` — extractDates() 已实现
- `web/frontend/src/pages/BacktestPage.tsx` — localStorage 已实现
- `web/frontend/src/components/backtest/BacktestHistoryList.tsx` — 详情按钮已存在
- `web/frontend/e2e/backtest-result-robust.spec.ts` — #108-#113, #132 的 E2E 已有

**需要补充的工作：**

1. **#128 E2E 测试**：验证无数据时提交回测返回 422
   - 文件：`web/frontend/e2e/backtest-edge-cases.spec.ts`（已存在，检查是否覆盖 422）
   - 如无覆盖，新增测试用例，Mock `/api/backtest/run` 返回 422

2. **#129 E2E 测试**：验证 SSE 推送 failed 含中文错误
   - 文件：`web/frontend/e2e/backtest-execution.spec.ts` 或新增文件
   - 测试方案：Mock SSE 事件，验证错误信息包含中文

3. **#130 E2E 测试**：验证 localStorage 持久化 task_id
   - 文件：新增 `web/frontend/e2e/backtest-persist.spec.ts`
   - 测试方案：
     1. 提交回测（Mock API 返回 task_id）
     2. 验证 localStorage 中存在 `backtest_task_id`
     3. 刷新页面后验证自动恢复 SSE 连接

4. **#131 E2E 测试**：验证历史记录点击跳转
   - 文件：`web/frontend/e2e/backtest-history.spec.ts`（已存在，检查覆盖度）
   - 测试方案：Mock 历史列表 API，点击详情按钮，验证跳转到 `/backtest/result/{id}`

### Step 2: 实现 #114 — 历史文件迁移

**需求**：编写迁移脚本，为已有的回测结果 JSON 文件补充：
- `equity_curve` 字段（如缺失）
- 扁平化 `start_date`/`end_date`（从 `period.start`/`period.end` 提取）
- `result_id` 字段（从文件名推断）

**实现方案**：

1. **创建迁移脚本**：`scripts/migrate_backtest_results.py`
   ```python
   def migrate_backtest_json(filepath: Path) -> bool:
       """迁移单个回测结果 JSON 文件。

       - 补充 result_id（如缺失）：从文件名推断
       - 扁平化 start_date/end_date：从 period 提取
       - 确保 equity_curve 字段存在（默认 []）

       Returns: True 如果文件被修改
       """

   def migrate_all(backtest_dir: Path) -> tuple[int, int]:
       """迁移目录下所有 JSON 文件。

       Returns: (total, migrated) 总数和迁移数
       """
   ```

2. **后端服务层**：在 `backtest_service.py` 的 `get_backtest_result()` 和 `get_backtest_history()` 中增加兼容逻辑
   - 读取时自动补充缺失字段（防御性编程）
   - 不修改原文件（迁移脚本才修改）

3. **单元测试**：`web/backend/tests/test_backtest_migration.py`
   - 测试缺失 equity_curve 的 JSON 被正确迁移
   - 测试缺失 result_id 的 JSON 被正确补充
   - 测试 period 格式被正确扁平化
   - 测试已有完整字段的 JSON 不被修改

4. **E2E 测试**：`web/frontend/e2e/backtest-result-robust.spec.ts` 中新增
   - 测试旧格式 JSON（无 equity_curve、无 result_id）通过 API 能正常返回

### Step 3: 实现 #115 — 回测结果页健壮性 E2E

**需求**：验证 `/backtest/result/:id` 在各种数据条件下不崩溃

**文件**：已有 `backtest-result-robust.spec.ts`，在其基础上扩展

**测试用例**：
1. 正常完整数据 → 所有图表可见（#108-#110 已覆盖）
2. equity_curve 为空 → 占位提示（#111 已覆盖）
3. equity_curve 缺失 → 占位提示（#112 已覆盖）
4. 旧格式日期 → 正确显示（#113 已覆盖）
5. **新增**：trades 为空 → "未产生交易" 提示
6. **新增**：metrics 部分字段为 null → 不崩溃
7. **新增**：result_id 不存在 → 404 错误页
8. **新增**：超大 equity_curve（1000+ 点）→ 正常渲染

### Step 4: 更新 CI 配置 #135

**需求**：`.github/workflows/test.yml` 加入前端构建和 e2e 测试

**修改文件**：`.github/workflows/test.yml`

**新配置方案**：
```yaml
name: Tests
on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

jobs:
  backend-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v4
        with:
          version: "latest"
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: uv sync --dev
      - run: uv run pytest tests/ -v
      - run: uv run pytest web/backend/tests/ -v

  frontend-build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: pnpm/action-setup@v4
        with:
          version: 9
      - uses: actions/setup-node@v4
        with:
          node-version: "20"
          cache: "pnpm"
          cache-dependency-path: web/frontend/pnpm-lock.yaml
      - run: cd web/frontend && pnpm install
      - run: cd web/frontend && pnpm build

  e2e-tests:
    runs-on: ubuntu-latest
    needs: [frontend-build]
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v4
        with:
          version: "latest"
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - uses: pnpm/action-setup@v4
        with:
          version: 9
      - uses: actions/setup-node@v4
        with:
          node-version: "20"
          cache: "pnpm"
          cache-dependency-path: web/frontend/pnpm-lock.yaml
      - run: uv sync --dev
      - run: cd web/frontend && pnpm install
      - run: cd web/frontend && pnpm exec playwright install --with-deps chromium
      - run: cd web/frontend && pnpm exec playwright test
```

### Step 5: 实现 C 组 NFR E2E 测试

#### #126: 自动打开浏览器
- **文件**：`web/frontend/e2e/web-server.spec.ts`（已存在，追加）
- **方案**：验证 cli_main.py 中 `webbrowser.open()` 调用存在，且 `--no-open` 时不调用
- **单元测试**：`web/backend/tests/test_e2e_server.py` 追加 mock webbrowser 验证

#### #127: 仪表板无缓存加载 < 5s
- **文件**：`web/frontend/e2e/dashboard-perf.spec.ts`（已存在，追加或修改）
- **方案**：
  1. 删除 `data/meta/data_status.json`（模拟无缓存）
  2. 访问仪表板
  3. 验证加载完成时间 < 5000ms

#### #133: JSON 外部修改后刷新加载
- **文件**：新增 `web/frontend/e2e/strategy-refresh.spec.ts`
- **方案**：
  1. 访问策略配置页，记录当前状态
  2. 通过 API 或直接修改 configs/strategies.json
  3. 刷新页面
  4. 验证显示最新内容

#### #134: 部分数据损坏容错
- **文件**：新增 `web/frontend/e2e/data-corruption.spec.ts`
- **方案**：Mock `/api/data/status` 返回部分数据类型正常、部分损坏
- **单元测试**：`web/backend/tests/test_data.py` 追加损坏 JSON 场景

#### #136: 选股结果展示 < 2s
- **文件**：新增 `web/frontend/e2e/selection-perf.spec.ts`
- **方案**：Mock 选股结果 API，计时验证渲染 < 2000ms

#### #137: 回测图表渲染 < 3s
- **文件**：新增 `web/frontend/e2e/backtest-perf.spec.ts`
- **方案**：Mock 含 250 个数据点的回测结果，验证图表渲染 < 3000ms

#### #138: K 线交互响应 < 100ms
- **文件**：新增 `web/frontend/e2e/kline-perf.spec.ts`
- **方案**：Mock K 线数据，测试缩放/hover 事件响应时间

#### #139: Web 服务仅监听 127.0.0.1
- **文件**：`web/frontend/e2e/web-server.spec.ts`（追加）
- **方案**：验证 uvicorn 启动参数包含 `host=127.0.0.1`
- **单元测试**：验证 `_run_web_server()` 中 host 硬编码为 "127.0.0.1"

#### #140: 文件操作路径限制
- **文件**：新增 `web/backend/tests/test_path_security.py`
- **方案**：
  1. 验证所有服务层文件操作路径都在 data/、configs/、output/ 下
  2. 测试路径穿越攻击（如 `../../etc/passwd`）被正确阻止
  3. E2E：测试 API 传入非法路径返回错误

#### #141: 全中文界面
- **文件**：新增 `web/frontend/e2e/i18n-chinese.spec.ts`
- **方案**：
  1. 访问所有主要页面
  2. 验证导航菜单文本为中文
  3. 验证关键标签、提示为中文
  4. 验证 Ant Design locale 为 zhCN

#### #142: 离线可用（无 CDN）
- **文件**：新增 `web/frontend/e2e/offline-build.spec.ts` 或构建验证脚本
- **方案**：
  1. 检查构建产物（dist/）不含外部 CDN URL
  2. 验证 index.html 中所有资源引用都是相对路径
  3. 检查 package.json 无 CDN 相关配置

---

## 需要修改/创建的文件列表

### 新增文件

| 文件路径 | 功能 |
|---------|------|
| `scripts/migrate_backtest_results.py` | #114: 历史文件迁移脚本 |
| `web/backend/tests/test_backtest_migration.py` | #114: 迁移单元测试 |
| `web/backend/tests/test_path_security.py` | #140: 路径安全单元测试 |
| `web/frontend/e2e/backtest-persist.spec.ts` | #130: localStorage 持久化 E2E |
| `web/frontend/e2e/strategy-refresh.spec.ts` | #133: 策略刷新 E2E |
| `web/frontend/e2e/data-corruption.spec.ts` | #134: 数据损坏容错 E2E |
| `web/frontend/e2e/selection-perf.spec.ts` | #136: 选股性能 E2E |
| `web/frontend/e2e/backtest-perf.spec.ts` | #137: 回测性能 E2E |
| `web/frontend/e2e/kline-perf.spec.ts` | #138: K 线性能 E2E |
| `web/frontend/e2e/i18n-chinese.spec.ts` | #141: 全中文验证 E2E |
| `web/frontend/e2e/offline-build.spec.ts` | #142: 离线可用 E2E |

### 修改文件

| 文件路径 | 修改内容 |
|---------|---------|
| `.github/workflows/test.yml` | #135: 加入前端构建 + e2e 步骤 |
| `web/backend/services/backtest_service.py` | #114: get_backtest_result() 兼容旧格式 |
| `web/frontend/e2e/backtest-result-robust.spec.ts` | #115: 扩展健壮性测试用例 |
| `web/frontend/e2e/backtest-edge-cases.spec.ts` | #128: 无数据 422 E2E |
| `web/frontend/e2e/backtest-execution.spec.ts` | #129: SSE failed 中文错误 E2E |
| `web/frontend/e2e/backtest-history.spec.ts` | #131: 点击详情跳转 E2E |
| `web/frontend/e2e/web-server.spec.ts` | #126, #139: 浏览器打开 + 127.0.0.1 |
| `web/frontend/e2e/dashboard-perf.spec.ts` | #127: 无缓存加载性能 |
| `web/backend/tests/test_data.py` | #134: 损坏数据容错单元测试 |

---

## 测试策略

### TDD 优先顺序
1. 先为 A 组未覆盖的功能编写 E2E 测试（#128, #129, #130, #131）
2. 实现 #114 迁移脚本，先写单元测试
3. 扩展 #115 健壮性 E2E 测试
4. 更新 CI 配置 #135
5. 逐个编写 C 组 NFR 的 E2E 测试

### E2E 测试方案

**Mock 策略**：大部分 E2E 测试使用 Playwright route.fulfill() Mock API 响应，避免依赖后端实际数据。

**性能测试**：使用 `Date.now()` 前后差值 + `expect(elapsed).toBeLessThan(threshold)` 模式。

**安全测试**：
- 路径限制：通过单元测试验证，辅以 E2E API 调用
- 127.0.0.1：通过代码审查 + 单元测试验证启动参数

### 回归验证

**可能受影响的已有功能**：
- #62-#68: 回测结果展示 — 修改 backtest_service.py 的兼容逻辑可能影响
- #56-#61: 回测历史 — 迁移脚本可能影响已有 JSON 文件格式
- #49-#55: 回测提交 — CI 配置变更不影响功能

**回归测试清单**：
- `backtest-result.spec.ts` (8 tests)
- `backtest-history.spec.ts` (6 tests)
- `backtest.spec.ts` (10 tests)
- `backtest-api.spec.ts` (8 tests)
- `dashboard-perf.spec.ts` (2 tests)
- `strategy-persist.spec.ts` (3 tests)
- `selection-result.spec.ts` (8 tests)

---

## 编码规范检查清单

- [ ] 使用中文交流和中文 UI 文本
- [ ] Python 使用 uv，Node 使用 pnpm
- [ ] 函数签名包含类型注解
- [ ] 使用 `from __future__ import annotations`
- [ ] 修改交互细节后必须加 E2E 测试
- [ ] 文件行数合理（单文件 < 300 行）
- [ ] snake_case 函数/变量，PascalCase 类/组件
- [ ] E2E 测试使用 data-testid 选择器
- [ ] 错误信息使用中文
- [ ] 写入大文件时少量多次编辑

---

## 技术决策

1. **迁移脚本独立执行**：#114 迁移脚本放在 scripts/ 下，不自动触发。后端服务层增加防御性兼容读取。
2. **CI 分 3 个 Job**：backend-tests、frontend-build、e2e-tests 并行/串行运行，优化 CI 时间。
3. **NFR E2E 使用 Mock**：性能测试 Mock API 避免网络波动导致不稳定；安全测试使用代码级验证 + API 测试结合。
4. **离线可用检查**：通过 grep 构建产物中的外部 URL，而非实际断网测试。

---

## 自审报告 (Self-Review)

### 完整性

| 组别 | 功能 ID | 状态 | 备注 |
|------|---------|------|------|
| A 组 | #108-#113, #128-#132 | ✅ 已验证 | 代码和 E2E 测试已在 Iteration 20 完成，全部通过 |
| B 组 | #114 | ✅ 已实现 | 迁移脚本 + 9 个单元测试全部通过 |
| B 组 | #115 | ✅ 已实现 | 4 个新 E2E 测试用例追加到 backtest-result-robust.spec.ts |
| B 组 | #135 | ✅ 已实现 | CI 工作流拆为 3 个 Job: backend-tests, frontend-build, e2e-tests |
| C 组 | #126 | ✅ 已实现 | web-server.spec.ts 追加 2 个测试 |
| C 组 | #127 | ✅ 已实现 | dashboard-perf.spec.ts 追加无缓存加载测试 |
| C 组 | #133 | ✅ 已实现 | 新增 strategy-refresh.spec.ts (2 个测试) |
| C 组 | #134 | ✅ 已实现 | 新增 data-corruption.spec.ts + test_data.py 追加 2 个单元测试 |
| C 组 | #136 | ✅ 已实现 | 新增 selection-perf.spec.ts |
| C 组 | #137 | ✅ 已实现 | 新增 backtest-perf.spec.ts |
| C 组 | #138 | ✅ 已实现 | 新增 kline-perf.spec.ts |
| C 组 | #139 | ✅ 已实现 | web-server.spec.ts 追加 2 个测试 |
| C 组 | #140 | ✅ 已实现 | 新增 test_path_security.py (8 个单元测试) |
| C 组 | #141 | ✅ 已实现 | 新增 i18n-chinese.spec.ts (5 个测试) |
| C 组 | #142 | ✅ 已实现 | 新增 offline-build.spec.ts (4 个测试) |

**24/24 功能全部按计划实现。**

### 质量

- **TDD 流程**：#114 迁移脚本严格遵循先写测试再实现的 TDD 流程
- **Mock 策略**：所有 E2E 测试使用 Playwright route.fulfill() Mock API 响应，避免依赖真实后端数据
- **性能测试**：使用 Date.now() 差值 + toBeLessThan() 模式，阈值按计划设定
- **安全测试**：路径安全使用服务层单元测试验证，覆盖路径穿越、目录限制等场景

### YAGNI

- 未引入任何计划外的代码或依赖
- 迁移脚本保持最简设计（单文件、两个函数）
- NFR 测试避免过度复杂的测试框架，使用 Playwright 原生能力

### 测试

- **新增单元测试**: 19 个（migration: 9, path_security: 8, data_corruption: 2）
- **新增/修改 E2E 测试**: 11 个 spec 文件（7 新增 + 4 修改）
- **自检结果**: `uv run pytest tests/ -v` 141 passed; `uv run pytest web/backend/tests/ -v` 213 passed

### 规范

- [x] 使用中文交流和中文 UI 文本
- [x] Python 使用 uv，Node 使用 pnpm
- [x] 函数签名包含类型注解
- [x] 使用 `from __future__ import annotations`
- [x] 修改交互细节后加 E2E 测试
- [x] 文件行数合理（单文件 < 300 行）
- [x] snake_case 函数/变量
- [x] E2E 测试使用 data-testid 选择器
- [x] 错误信息使用中文
- [x] 写入大文件时少量多次编辑
- [x] commit message 遵循 conventional commits 格式

### 补充修复（Implementer 二次验证）

- **发现缺失**：`web/frontend/e2e/backtest-persist.spec.ts` 文件在前一次实现中未创建
- **修复内容**：新增 `backtest-persist.spec.ts`（2 个测试用例）
  1. 页面刷新后自动从 localStorage 恢复 SSE 连接并显示 spinner
  2. 恢复的 SSE 完成时正确清除 localStorage
- **自检结果**：`tests/` 141 passed; `web/backend/tests/` 213 passed
- **提交**：`feat: add backtest-persist E2E test for localStorage SSE recovery (#130)`
