// ABOUTME: E2E 测试 - 策略配置修改保存后刷新页面验证持久化。
// Feature #101: 策略配置持久化 E2E。
import { test, expect } from '@playwright/test'

const MOCK_STRATEGIES = [
  { name: 'bbi_kdj', description: 'BBI+KDJ策略', enabled: true, params: { period: 20, threshold: 0.5 } },
  { name: 'big_bullish', description: '大阳线策略', enabled: false, params: { min_pct: 0.05 } },
]

const MOCK_STRATEGIES_UPDATED = [
  { name: 'bbi_kdj', description: 'BBI+KDJ策略', enabled: true, params: { period: 30, threshold: 0.5 } },
  { name: 'big_bullish', description: '大阳线策略', enabled: false, params: { min_pct: 0.05 } },
]

const MOCK_STRATEGIES_TOGGLED = [
  { name: 'bbi_kdj', description: 'BBI+KDJ策略', enabled: true, params: { period: 20, threshold: 0.5 } },
  { name: 'big_bullish', description: '大阳线策略', enabled: true, params: { min_pct: 0.05 } },
]

/** bbi_kdj 策略的参数 schema mock，用于参数编辑器渲染 InputNumber 控件 */
const MOCK_SCHEMA_BBI_KDJ = {
  name: 'bbi_kdj',
  params: [
    { name: 'period', type: 'int', default: 20, min: 1, max: 100, step: 1, description: 'BBI周期' },
    { name: 'threshold', type: 'float', default: 0.5, min: 0, max: 1, step: 0.01, description: '阈值' },
  ],
}

/** 设置通用 mock（sync-status） */
async function setupCommonMocks(page: any) {
  await page.route('/api/data/sync-status', (route: any) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        is_syncing: false, message: '', stage: null,
        elapsed_seconds: 0, error: null, failed_reason: null,
      }),
    }),
  )
}

test.describe('Feature #101: 策略配置持久化', () => {
  test('策略配置页面加载策略列表', async ({ page }) => {
    await setupCommonMocks(page)
    await page.route('/api/strategies', route =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(MOCK_STRATEGIES),
      }),
    )

    await page.goto('/strategy-config')
    // 验证策略列表显示
    await expect(page.getByText('bbi_kdj')).toBeVisible()
    await expect(page.getByText('big_bullish')).toBeVisible()
  })

  test('修改策略参数后刷新页面验证持久化', async ({ page }) => {
    await setupCommonMocks(page)

    let getCallCount = 0
    // 第一次和第二次 GET（保存后自动刷新）返回原始数据，第三次（reload后）返回更新后数据
    await page.route('/api/strategies', route => {
      if (route.request().method() === 'GET') {
        getCallCount++
        const data = getCallCount <= 2 ? MOCK_STRATEGIES : MOCK_STRATEGIES_UPDATED
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify(data),
        })
      }
      return route.continue()
    })

    // Mock schema API
    await page.route('/api/strategies/bbi_kdj/schema', route =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(MOCK_SCHEMA_BBI_KDJ),
      }),
    )

    // Mock PUT 成功（返回更新后的策略数据）
    await page.route('/api/strategies/bbi_kdj', route => {
      if (route.request().method() === 'PUT') {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify(MOCK_STRATEGIES_UPDATED[0]),
        })
      }
      return route.continue()
    })

    await page.goto('/strategy-config')
    await expect(page.getByText('bbi_kdj')).toBeVisible()

    // 验证初始参数显示 period = 20
    await expect(page.locator('[data-testid="strategy-params-bbi_kdj"]')).toContainText('period = 20')

    // 点击编辑按钮展开参数编辑器
    await page.locator('[data-testid="edit-params-btn-bbi_kdj"]').click()
    await expect(page.locator('[data-testid="param-editor-bbi_kdj"]')).toBeVisible({ timeout: 5000 })

    // 修改 period 参数值为 30（antd InputNumber 内部 input 使用 role=spinbutton）
    const periodInput = page.locator('[data-testid="param-field-period"] input[role="spinbutton"]')
    await periodInput.click()
    await periodInput.fill('30')
    await periodInput.blur()

    // 点击保存按钮，等待 PUT 请求发送
    const putRequest = page.waitForRequest(req =>
      req.url().includes('/api/strategies/bbi_kdj') && req.method() === 'PUT',
    )
    await page.locator('[data-testid="save-params-bbi_kdj"]').click()
    await putRequest

    // 刷新页面 — 此时 GET 返回更新后的数据
    await page.reload()
    await expect(page.getByText('bbi_kdj')).toBeVisible()

    // 验证参数已更新为 period = 30
    await expect(page.locator('[data-testid="strategy-params-bbi_kdj"]')).toContainText('period = 30')
  })

  test('启用策略后刷新验证状态持久化', async ({ page }) => {
    await setupCommonMocks(page)

    let getCallCount = 0
    await page.route('/api/strategies', route => {
      if (route.request().method() === 'GET') {
        getCallCount++
        // 第一次和第二次（Switch 后自动刷新）返回原始数据，第三次（reload后）返回 toggled 数据
        const data = getCallCount <= 2 ? MOCK_STRATEGIES : MOCK_STRATEGIES_TOGGLED
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify(data),
        })
      }
      return route.continue()
    })

    // Mock PUT 成功（启用 big_bullish）
    await page.route('/api/strategies/big_bullish', route => {
      if (route.request().method() === 'PUT') {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify(MOCK_STRATEGIES_TOGGLED[1]),
        })
      }
      return route.continue()
    })

    await page.goto('/strategy-config')

    // 验证 big_bullish 初始为 "已禁用"
    await expect(page.locator('[data-testid="strategy-enabled-tag-big_bullish"]')).toContainText('已禁用')

    // 点击 big_bullish 的启用 Switch，等待 PUT 请求
    const putRequest = page.waitForRequest(req =>
      req.url().includes('/api/strategies/big_bullish') && req.method() === 'PUT',
    )
    await page.locator('[data-testid="strategy-switch-big_bullish"]').click()
    await putRequest

    // 刷新页面 — 此时 GET 返回 toggled 数据
    await page.reload()
    await expect(page.getByText('big_bullish')).toBeVisible()

    // 验证 big_bullish 刷新后为 "已启用"
    await expect(page.locator('[data-testid="strategy-enabled-tag-big_bullish"]')).toContainText('已启用')
  })
})
