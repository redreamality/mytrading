import { test, expect } from '@playwright/test'

/**
 * Feature #25: spinner + 计时器
 * Feature #26: 执行期间按钮禁用
 *
 * 使用 mock 避免真实选股操作，通过延迟响应模拟加载状态。
 */

const DASHBOARD_RESPONSE = {
  data_status: {
    kline: { synced: true, count: 100, latest_date: '2024-12-01' },
    weekly: { synced: true, count: 50, latest_date: '2024-12-01' },
    index: { synced: true, count: 30, latest_date: '2024-12-01' },
    financial: { synced: true, count: 80, latest_date: '2024-12-01' },
    sector: { synced: true, count: 40, latest_date: '2024-12-01' },
    mktcap: { synced: true, count: 60, latest_date: '2024-12-01' },
  },
  latest_trading_date: '2024-12-01',
  strategies: [
    { name: 'test_strategy', description: '测试策略', enabled: true },
  ],
  enabled_count: 1,
  total_count: 1,
  latest_selection: null,
  latest_backtest: null,
  data_outdated: false,
  data_outdated_days: 0,
}

const SELECTION_RESULT = {
  results: [
    {
      strategy: 'test_strategy',
      date: '2024-12-01',
      stocks: [{ code: '000001', name: '测试股票', close: 10.0, change_pct: 1.5 }],
      total_stocks: 5000,
      elapsed_seconds: 3.2,
    },
  ],
  date_adjusted: false,
  original_date: null,
  adjusted_date: null,
}

const STRATEGIES_RESPONSE = [
  { name: 'test_strategy', description: '测试策略', enabled: true },
]

const SYNC_STATUS_RESPONSE = {
  is_syncing: false,
  message: '',
}

test.describe('Feature #25 + #26: Spinner/计时器 + 按钮禁用', () => {
  test('选股中显示 spinner 和计时器', async ({ page }) => {
    // Mock dashboard overview
    await page.route('**/api/dashboard/overview', (route) => {
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(DASHBOARD_RESPONSE),
      })
    })

    // Mock strategies
    await page.route('**/api/selection/strategies', (route) => {
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(STRATEGIES_RESPONSE),
      })
    })

    // Mock sync status
    await page.route('**/api/data/sync-status', (route) => {
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(SYNC_STATUS_RESPONSE),
      })
    })

    // Mock selection run 返回延迟 3s 响应
    await page.route('**/api/selection/run', async (route) => {
      await new Promise((resolve) => setTimeout(resolve, 3000))
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(SELECTION_RESULT),
      })
    })

    await page.goto('/selection')
    await page.waitForSelector('[data-testid="selection-page"]')

    // 等待策略加载完成并验证策略已被选中
    await page.waitForSelector('[data-testid="run-selection-button"]:not([disabled])')

    // 点击开始选股
    await page.click('[data-testid="run-selection-button"]')

    // 验证 spinner 和计时器可见
    const loadingCard = page.locator('[data-testid="selection-loading"]')
    await expect(loadingCard).toBeVisible()

    const timer = page.locator('[data-testid="elapsed-timer"]')
    await expect(timer).toBeVisible()
    await expect(timer).toContainText('已耗时')
  })

  test('选股中按钮禁用，完成后恢复', async ({ page }) => {
    // Mock dashboard overview
    await page.route('**/api/dashboard/overview', (route) => {
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(DASHBOARD_RESPONSE),
      })
    })

    // Mock strategies
    await page.route('**/api/selection/strategies', (route) => {
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(STRATEGIES_RESPONSE),
      })
    })

    // Mock sync status
    await page.route('**/api/data/sync-status', (route) => {
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(SYNC_STATUS_RESPONSE),
      })
    })

    // Mock selection run 返回延迟 2s 响应
    await page.route('**/api/selection/run', async (route) => {
      await new Promise((resolve) => setTimeout(resolve, 2000))
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(SELECTION_RESULT),
      })
    })

    await page.goto('/selection')
    await page.waitForSelector('[data-testid="selection-page"]')

    // 等待按钮启用
    const runButton = page.locator('[data-testid="run-selection-button"]')
    await expect(runButton).toBeEnabled({ timeout: 10000 })

    // 点击开始选股
    await runButton.click()

    // 验证按钮在执行中被禁用
    await expect(runButton).toBeDisabled()

    // 等待执行完成，验证按钮恢复
    await expect(runButton).toBeEnabled({ timeout: 10000 })
  })

  test('按钮禁用期间不可重复提交', async ({ page }) => {
    let apiCallCount = 0

    // Mock dashboard overview
    await page.route('**/api/dashboard/overview', (route) => {
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(DASHBOARD_RESPONSE),
      })
    })

    // Mock strategies
    await page.route('**/api/selection/strategies', (route) => {
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(STRATEGIES_RESPONSE),
      })
    })

    // Mock sync status
    await page.route('**/api/data/sync-status', (route) => {
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(SYNC_STATUS_RESPONSE),
      })
    })

    // Mock selection run 计数 API 调用次数
    await page.route('**/api/selection/run', async (route) => {
      apiCallCount++
      await new Promise((resolve) => setTimeout(resolve, 2000))
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(SELECTION_RESULT),
      })
    })

    await page.goto('/selection')
    await page.waitForSelector('[data-testid="selection-page"]')

    // 等待按钮启用
    const runButton = page.locator('[data-testid="run-selection-button"]')
    await expect(runButton).toBeEnabled({ timeout: 10000 })

    // 点击开始选股
    await runButton.click()

    // 尝试多次点击（按钮应被禁用，点击不应生效）
    await runButton.click({ force: true }).catch(() => {})
    await runButton.click({ force: true }).catch(() => {})

    // 等待执行完成
    await expect(runButton).toBeEnabled({ timeout: 10000 })

    // 验证只发送了 1 次 API 调用
    expect(apiCallCount).toBe(1)
  })
})
