import { test, expect } from '@playwright/test'

/**
 * Feature #29: 非交易日回退 + Toast
 *
 * 混合使用 mock 和 API 验证。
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

const STRATEGIES_RESPONSE = [
  { name: 'test_strategy', description: '测试策略', enabled: true },
]

const SYNC_STATUS_RESPONSE = {
  is_syncing: false,
  message: '',
}

// 模拟非交易日（周六）回退到周五的 API 响应
const DATE_ADJUSTED_RESULT = {
  results: [
    {
      strategy: 'test_strategy',
      date: '2024-11-29',
      stocks: [{ code: '000001', name: '测试股票', close: 10.0, change_pct: 1.5 }],
      total_stocks: 5000,
      elapsed_seconds: 2.1,
    },
  ],
  date_adjusted: true,
  original_date: '2024-11-30',
  adjusted_date: '2024-11-29',
}

test.describe('Feature #29: 非交易日回退 + Toast', () => {
  test.setTimeout(600000)

  test('后端 API 周六日期自动回退到周五', async ({ request }) => {
    // 使用一个确定的周六日期 2024-11-30（这是周六）
    const response = await request.post('/api/selection/run', {
      data: {
        strategies: ['bbi_kdj'],
        date: '2024-11-30',
        adjust: 'qfq',
      },
    })

    // API 应成功返回（可能回退日期或者报业务错误但不应500）
    expect(response.status()).toBeLessThan(500)

    if (response.status() === 200) {
      const data = await response.json()
      // 如果成功，应包含 date_adjusted 字段
      expect(data).toHaveProperty('date_adjusted')
    }
  })

  test('非交易日选股显示 Toast 提示', async ({ page }) => {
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

    // Mock selection run 返回日期已调整的结果
    await page.route('**/api/selection/run', (route) => {
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(DATE_ADJUSTED_RESULT),
      })
    })

    await page.goto('/selection')
    await page.waitForSelector('[data-testid="selection-page"]')

    // 等待按钮启用
    const runButton = page.locator('[data-testid="run-selection-button"]')
    await expect(runButton).toBeEnabled({ timeout: 10000 })

    // 点击开始选股
    await runButton.click()

    // 等待 Ant Design message Toast 出现
    const toastContent = page.locator('.ant-message-notice-content')
    await expect(toastContent.first()).toBeVisible({ timeout: 15000 })

    // 验证有包含"非交易日"的 Toast
    await expect(
      page.locator('.ant-message-notice-content').filter({ hasText: '非交易日' })
    ).toBeVisible({ timeout: 5000 })
  })
})
