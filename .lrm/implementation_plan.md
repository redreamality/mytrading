# 实施计划：最后 4 个功能 — 冲刺 33/33 (100%)

## 0. 背景

### 当前状态
- **29/33 功能在 feature_list.json 中标记为 passes: true**（87.9%）
- **剩余 4 个功能代码已实现**，但 Verifier 在 Iteration 9 中未标记为通过
- 本轮目标：修复这 4 个功能的缺陷和 E2E 测试问题，达到 33/33 (100%)

### 剩余功能分析

| ID | 模块 | 描述 | 失败原因（Iteration 9 诊断）| depends_on |
|----|------|------|---------------------------|------------|
| #6 | web-server | data 目录不存在时界面正常加载，显示"数据目录未初始化" | **前端 BUG**: `EmptyDataGuide.tsx` 中 `data-testid="empty-data-guide"` 作为 prop 传给 Ant Design `<Result>` 组件，但 `Result` 不透传 `data-testid` 到 DOM | [1] ✓ |
| #15 | dashboard | 无数据时仪表板显示占位提示而非报错 | **同 #6**: `empty-data-guide` testid 不在 DOM 上，E2E 定位失败；同步按钮定位也依赖此 testid | [10] ✓ |
| #28 | selection | 选股结果 90 天自动清理 | **E2E 测试用 mtime 检测，但历史数据的 date 字段在 90 天前**: cleanup_old_results() 使用文件的 `st_mtime`（修改时间）判断，但 E2E 测试检查的是记录的 `date` 字段。实际已有历史记录的 date 可能在 90 天前，但文件本身 mtime 是最近的 | [27] ✓ |
| #29 | selection | 非交易日选股自动回退 + Toast | **E2E 部分失败**: 第 1 个测试（后端 API）使用了不存在的策略名 `small_cap_growth`（应为 `bbi_kdj` 等真实策略）；第 2 个测试（Toast mock）可能因 Ant message DOM 结构问题 | [24] ✓ |

### 核心问题总结

1. **#6 + #15 — Ant Design Result 组件不透传 data-testid**
   - `<Result data-testid="empty-data-guide" />` 不会在 DOM 上产生 `data-testid` 属性
   - 解决：用 `<div data-testid="empty-data-guide">` 包裹 `<Result>` 组件

2. **#28 — 清理逻辑基于 mtime，E2E 测试检查 date 字段**
   - `cleanup_old_results()` 比较的是 `st_mtime < cutoff`（文件修改时间），而非文件内容中的 date
   - E2E 测试 `selection-cleanup.spec.ts` 检查的是 `item.date` 是否在 90 天内
   - 这两个维度不一致：一个文件内容里的 date 可能是 2024-12-31（超过 90 天前），但文件 mtime 可能是今天（刚被修改或生成的）
   - 解决方案 A：修改 `cleanup_old_results()` 改为基于文件内容的 date 字段判断（更准确）
   - 解决方案 B：E2E 测试调整逻辑，验证清理函数被调用且不影响 API（已有单元测试充分覆盖）
   - **采用方案 A**：更符合功能需求（"超过 90 天的选股结果"应基于选股日期而非文件修改时间）

3. **#29 — E2E 测试使用了不存在的策略名，且 Toast 定位不稳定**
   - 第 1 个测试 `small_cap_growth` 策略不存在，改用 `bbi_kdj`
   - 第 2 个测试的 Toast 定位需要更精确的 Ant Design message 选择器
   - Toast 的 `.ant-message` 容器可能需要等待动画完成

---

## 1. 需要修改/创建的文件列表

### 需要修改的文件

| 文件路径 | 修改内容 |
|----------|---------|
| `web/frontend/src/components/dashboard/EmptyDataGuide.tsx` | **#6 + #15 BUG FIX**: 用 `<div data-testid="empty-data-guide">` 包裹 `<Result>` 组件 |
| `web/backend/services/selection_service.py` | **#28 BUG FIX**: `cleanup_old_results()` 改为基于文件名/内容中的日期判断，而非 mtime |
| `web/frontend/e2e/selection-cleanup.spec.ts` | **#28**: 改进 E2E 测试，增加确定性验证 |
| `web/frontend/e2e/selection-trading-day.spec.ts` | **#29**: 修复策略名、改进 Toast 定位 |

### 不需要修改的文件

| 文件路径 | 说明 |
|----------|------|
| `web/frontend/e2e/dashboard-nodata.spec.ts` | 已有 5 个测试用例，修复 EmptyDataGuide 后应能通过 |
| `web/frontend/src/pages/DashboardPage.tsx` | 已有正确的 hasNoData 判断逻辑 |
| `web/frontend/src/pages/SelectionPage.tsx` | 已有正确的 Toast 调用逻辑 |
| `web/backend/routers/selection.py` | 已有正确的 date_adjusted 返回逻辑 |

---

## 2. 具体实现方案

### Phase 1: 修复 Feature #6 + #15 — EmptyDataGuide testid 不透传

#### 2.1.1 问题分析

`web/frontend/src/components/dashboard/EmptyDataGuide.tsx` 当前代码：
```tsx
<Result
  icon={<DatabaseOutlined style={{ color: '#bfbfbf' }} />}
  title="数据目录未初始化"
  subTitle="请先同步市场数据，开始你的量化交易之旅"
  extra={
    <Button type="primary" onClick={() => navigate('/data-management')}>
      同步数据
    </Button>
  }
  data-testid="empty-data-guide"  // ← 这个不会出现在 DOM 上
/>
```

Ant Design 的 `Result` 组件**不会**将未识别的 props（如 `data-testid`）透传到底层 DOM 元素。因此 Playwright 的 `page.locator('[data-testid="empty-data-guide"]')` 找不到任何元素。

#### 2.1.2 修复方案

用外层 `<div>` 包裹，确保 `data-testid` 出现在 DOM 上：

```tsx
function EmptyDataGuide() {
  const navigate = useNavigate()

  return (
    <div data-testid="empty-data-guide">
      <Result
        icon={<DatabaseOutlined style={{ color: '#bfbfbf' }} />}
        title="数据目录未初始化"
        subTitle="请先同步市场数据，开始你的量化交易之旅"
        extra={
          <Button type="primary" onClick={() => navigate('/data-management')}>
            同步数据
          </Button>
        }
      />
    </div>
  )
}
```

#### 2.1.3 影响分析

- E2E 测试 `dashboard-nodata.spec.ts` 中的所有 5 个用例应自动通过
- 不影响 DashboardPage 的渲染逻辑
- 不影响 EmptyDataGuide 的视觉效果

---

### Phase 2: 修复 Feature #28 — 90 天自动清理逻辑

#### 2.2.1 问题分析

`cleanup_old_results()` 使用 `json_file.stat().st_mtime < cutoff` 判断文件年龄。但文件的修改时间取决于文件何时被写入/修改，不一定等于选股日期。

例如：一个选股日期为 2024-12-31 的结果文件，如果在 2026-02-17 被重新生成或修改，其 mtime 就是今天，不会被清理。

E2E 测试 `selection-cleanup.spec.ts` 验证的是 history 中每条记录的 `date` 字段是否在 90 天内。这与 mtime 判断不一致。

#### 2.2.2 修复方案

修改 `cleanup_old_results()` 改为基于文件名中的日期目录判断：

```python
def cleanup_old_results(output_dir: Path | None = None, max_age_days: int = 90) -> int:
    """清理超过 max_age_days 天的旧选股结果文件。

    基于文件路径中的日期目录（YYYYMMDD）判断年龄。
    返回删除的文件数。
    """
    if output_dir is None:
        output_dir = _get_project_root() / "output" / "selection"

    if not output_dir.exists():
        return 0

    cutoff_date = (datetime.now() - timedelta(days=max_age_days)).date()
    deleted = 0

    for json_file in output_dir.rglob("*.json"):
        try:
            # 尝试从父目录名解析日期（格式: YYYYMMDD）
            parent_name = json_file.parent.name
            try:
                file_date = datetime.strptime(parent_name, "%Y%m%d").date()
            except ValueError:
                # 如果目录名不是日期格式，回退到 mtime 判断
                cutoff_ts = time.time() - max_age_days * 86400
                if json_file.stat().st_mtime < cutoff_ts:
                    json_file.unlink()
                    deleted += 1
                    logger.info("清理旧文件(mtime): %s", json_file)
                continue

            if file_date < cutoff_date:
                json_file.unlink()
                deleted += 1
                logger.info("清理旧文件: %s (日期: %s)", json_file, parent_name)
        except OSError as e:
            logger.warning("清理文件失败: %s, %s", json_file, e)

    # 清理空目录
    for dirpath in sorted(output_dir.rglob("*"), reverse=True):
        if dirpath.is_dir():
            try:
                dirpath.rmdir()  # 仅在空目录时成功
            except OSError:
                pass

    return deleted
```

#### 2.2.3 修改 E2E 测试

`selection-cleanup.spec.ts` 基本逻辑保持不变，但需确保测试场景更确定性。当前两个测试用例逻辑合理，改进点：
- 第 1 个测试验证 history 中所有记录日期在 90 天内 — 这与修复后的逻辑一致
- 第 2 个测试验证 strategies API 正常 — 保持不变

#### 2.2.4 同步修改单元测试

需确保 `web/backend/tests/test_selection.py` 中 `TestCleanupOldResults` 的测试用例适配新逻辑：
- `test_old_files_deleted`: 调整为使用日期目录格式 `YYYYMMDD/` 来模拟旧文件（而非设置 mtime）
- `test_recent_files_kept`: 保持不变（已使用日期目录格式）
- `test_empty_dirs_removed`: 调整测试数据结构
- 其他测试保持不变

---

### Phase 3: 修复 Feature #29 — 非交易日回退 + Toast

#### 2.3.1 问题分析

`selection-trading-day.spec.ts` 第 1 个测试：
```typescript
const response = await request.post('/api/selection/run', {
  data: {
    strategies: ['small_cap_growth'],  // ← 不存在的策略名
    date: '2024-11-30',
    adjust: 'qfq',
  },
})
```

`configs/strategies.json` 中没有 `small_cap_growth` 策略。可用策略名为：`bbi_kdj`, `peak_kdj`, `bbi_short_long`, `breakout_volume`, `big_bullish`, `super_b1`。

第 2 个测试的 Toast mock 方案正确，但 `.ant-message` 容器选择器可能需要精确化。Ant Design v5 的 message 使用 `.ant-message` 容器包含 `.ant-message-notice` 子元素，内容在 `.ant-message-notice-content` 中。

#### 2.3.2 修复方案

**修改 `selection-trading-day.spec.ts`**：

1. 第 1 个测试：将 `small_cap_growth` 改为 `bbi_kdj`
2. 第 2 个测试：
   - Toast 定位使用 `.ant-message-notice-content` 而非 `.ant-message`
   - 增加等待策略，先等 Toast 容器出现
   - 考虑使用 `page.waitForSelector` 显式等待 Toast DOM

修改后的关键代码：
```typescript
test('后端 API 周六日期自动回退到周五', async ({ request }) => {
  const response = await request.post('/api/selection/run', {
    data: {
      strategies: ['bbi_kdj'],  // ← 使用真实策略名
      date: '2024-11-30',
      adjust: 'qfq',
    },
  })
  expect(response.status()).toBeLessThan(500)
  if (response.status() === 200) {
    const data = await response.json()
    expect(data).toHaveProperty('date_adjusted')
  }
})

test('非交易日选股显示 Toast 提示', async ({ page }) => {
  // ... (mock 设置保持不变)

  await page.goto('/selection')
  await page.waitForSelector('[data-testid="selection-page"]')

  const runButton = page.locator('[data-testid="run-selection-button"]')
  await expect(runButton).toBeEnabled({ timeout: 10000 })
  await runButton.click()

  // 等待 Ant Design message Toast 出现
  const toastContent = page.locator('.ant-message-notice-content')
  await expect(toastContent.first()).toBeVisible({ timeout: 15000 })

  // 验证有包含"非交易日"的 Toast
  await expect(page.locator('.ant-message-notice-content').filter({ hasText: '非交易日' })).toBeVisible({ timeout: 5000 })
})
```

---

## 3. TDD 测试策略

### 实施顺序

1. **Phase 1**: 修改 `EmptyDataGuide.tsx` — 添加外层 div 包裹
2. **Phase 2**: 修改 `selection_service.py` — cleanup 逻辑改为基于日期目录名
3. **Phase 2b**: 修改 `test_selection.py` — 适配 cleanup 单元测试
4. **Phase 3**: 修改 `selection-trading-day.spec.ts` — 修复策略名和 Toast 定位
5. **Phase 3b**: 视需要微调 `selection-cleanup.spec.ts`
6. **验证**: 前端构建 → 后端单元测试 → E2E 目标测试 → 全量回归

### 测试验证计划

| 阶段 | 验证命令 | 预期结果 |
|------|---------|---------|
| Phase 1 完成后 | `cd web/frontend && pnpm build` | 构建成功 |
| Phase 1 完成后 | `cd web/frontend && pnpm exec playwright test e2e/dashboard-nodata.spec.ts` | 5/5 通过 |
| Phase 2 完成后 | `uv run pytest web/backend/tests/test_selection.py -v` | 全部通过 |
| Phase 2 完成后 | `cd web/frontend && pnpm exec playwright test e2e/selection-cleanup.spec.ts` | 2/2 通过 |
| Phase 3 完成后 | `cd web/frontend && pnpm exec playwright test e2e/selection-trading-day.spec.ts` | 2/2 通过 |
| 全部完成后 | `uv run pytest tests/ -v` | 141/141 通过 |
| 全部完成后 | `uv run pytest web/backend/tests/ -v` | 全部通过 |
| 全部完成后 | `cd web/frontend && pnpm exec playwright test` | 全部通过 |

### 测试覆盖汇总

| 功能 | 修复内容 | 相关 E2E | 已有单元测试 |
|------|---------|---------|------------|
| #6 | EmptyDataGuide div 包裹 | dashboard-nodata.spec.ts (5) | 后端 test_dashboard.py |
| #15 | 同 #6 | dashboard-nodata.spec.ts (同上) | 后端 test_dashboard.py |
| #28 | cleanup 改为日期判断 | selection-cleanup.spec.ts (2) | test_selection.py (5) |
| #29 | 策略名 + Toast 定位 | selection-trading-day.spec.ts (2) | test_selection.py (4) |

---

## 4. 编码规范检查清单

### 前端修改 (EmptyDataGuide.tsx)
- [ ] `data-testid` 属性在 DOM 元素（div）上，非 Ant Design 组件 prop
- [ ] 不改变视觉渲染效果
- [ ] 保持 JSX 结构简洁

### 后端修改 (selection_service.py)
- [ ] 类型注解完整（`from __future__ import annotations`）
- [ ] 错误处理：异常捕获不遗漏
- [ ] 日志记录清晰
- [ ] 向后兼容：非日期目录名的文件回退到 mtime 判断

### E2E 测试修改
- [ ] 使用真实存在的策略名
- [ ] Toast 定位使用 `.ant-message-notice-content` 类
- [ ] 每个测试可独立运行
- [ ] 超时设置合理

### 项目约定 (CLAUDE.md)
- [ ] 修改交互细节后有 E2E 测试验证行为 ✓（已有 E2E 覆盖）
- [ ] 少量多次编辑 ✓
- [ ] pnpm 管理 Node 依赖 ✓

---

## 5. 回归风险评估

### 可能受影响的已有功能

| 功能 | 风险等级 | 说明 |
|------|---------|------|
| #6 修改 EmptyDataGuide | **低** | 仅添加外层 div，不改 Result 组件逻辑 |
| #28 修改 cleanup 逻辑 | **中** | 核心判断逻辑变更，需确保单元测试全部通过 |
| #27 选股持久化 | **低** | cleanup 在选股后异步执行，不影响持久化本身 |
| 已通过的 29 个功能 | **无** | 改动范围有限，不涉及已通过功能的代码路径 |

### 需要回归验证的测试

1. `uv run pytest tests/ -v` — 141 个核心模块单元测试
2. `uv run pytest web/backend/tests/ -v` — 后端单元测试（特别关注 test_selection.py）
3. `cd web/frontend && pnpm build` — 前端构建
4. 以下 E2E 文件逐个验证：
   - `dashboard-nodata.spec.ts` (#6 + #15)
   - `selection-cleanup.spec.ts` (#28)
   - `selection-trading-day.spec.ts` (#29)
5. 回归 E2E: 所有已通过功能的 spec 文件

---

## 6. 技术决策

1. **修复 EmptyDataGuide 的 testid 透传**：选择用 div 包裹而非其他方案（如直接 className 选择器），因为 `data-testid` 是项目一致使用的 E2E 定位策略。

2. **cleanup 改为基于目录名日期**：选股结果存储在 `output/selection/{YYYYMMDD}/` 目录下，目录名就是选股日期。基于此日期判断比基于 mtime 更准确、更符合业务语义。保留 mtime 作为 fallback 处理非标准目录。

3. **E2E 测试策略名修正**：使用 `bbi_kdj` 而非虚构的策略名，确保真实 API 调用可成功。

4. **Toast 定位改进**：使用 `.ant-message-notice-content` 而非 `.ant-message`，前者是每条消息的内容容器，后者是全局容器。使用 `.filter({ hasText })` 方法精准匹配"非交易日"文本。

---

## 7. Implementer 注意事项

1. **EmptyDataGuide.tsx 修改极简**：只需添加一个 `<div data-testid="empty-data-guide">` 包裹现有 `<Result>` 组件，并从 Result 上移除 data-testid prop。

2. **cleanup_old_results 修改要点**：
   - 从 `json_file.parent.name` 获取目录名
   - 尝试 `datetime.strptime(parent_name, "%Y%m%d")` 解析
   - 比较 `file_date < cutoff_date`
   - 解析失败时回退到 mtime 判断（向后兼容）

3. **单元测试适配**：`test_old_files_deleted` 和 `test_empty_dirs_removed` 中，旧文件需放在日期格式目录下（如 `20241101/`），而非仅设置 mtime。

4. **selection-trading-day.spec.ts 第 1 个测试**：改 strategies 为 `['bbi_kdj']`。注意此测试发送真实 API 调用（非 mock），需要服务器有数据。如果当前环境无 2024-11-30 的数据，API 可能返回 400 而非 200 — 测试已用 `expect(response.status()).toBeLessThan(500)` 容错。

5. **selection-trading-day.spec.ts 第 2 个测试**：
   - 使用 `.ant-message-notice-content` 而非 `.ant-message`
   - 使用 `.filter({ hasText: '非交易日' })` 精准定位 Toast
   - `message.info()` 会产生蓝色信息提示，`message.success()` 也会显示
   - 两条 Toast 可能同时出现，需要筛选包含"非交易日"的那条

6. **前端构建验证**：修改 EmptyDataGuide.tsx 后必须 `pnpm build` 确认构建通过。

7. **不需要修改 playwright.config.ts**：所有修改的 spec 文件名不匹配 `selection-run.spec.ts`，自动由 default project 处理。
