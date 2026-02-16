import { test, expect } from '@playwright/test'

/**
 * Feature #14: 数据过期警告（超过 2 个交易日）
 *
 * 使用 Playwright route mock 模拟数据过期场景，确保确定性测试。
 */

const OUTDATED_DATA_RESPONSE = {
  data_status: {
    kline: { synced: true, count: 100, latest_date: '2024-01-01' },
    weekly: { synced: true, count: 50, latest_date: '2024-01-01' },
    index: { synced: true, count: 30, latest_date: '2024-01-01' },
    financial: { synced: true, count: 80, latest_date: '2024-01-01' },
    sector: { synced: true, count: 40, latest_date: '2024-01-01' },
    mktcap: { synced: true, count: 60, latest_date: '2024-01-01' },
  },
  latest_trading_date: '2024-01-01',
  strategies: [
    { name: 'test_strategy', description: '测试策略', enabled: true },
  ],
  enabled_count: 1,
  total_count: 1,
  latest_selection: null,
  latest_backtest: null,
  data_outdated: true,
  data_outdated_days: 47,
}

test.describe('Feature #14: 数据过期警告', () => {
  test.beforeEach(async ({ page }) => {
    // Mock dashboard overview API 返回数据过期状态
    await page.route('**/api/dashboard/overview', (route) => {
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(OUTDATED_DATA_RESPONSE),
      })
    })
  })

  test('数据超过 2 个交易日未更新时显示橙色警告', async ({ page }) => {
    await page.goto('/dashboard')
    await page.waitForSelector('[data-testid="dashboard-loaded"]')

    const alert = page.locator('[data-testid="data-outdated-alert"]')
    await expect(alert).toBeVisible()
    await expect(alert).toContainText('47')
    await expect(alert).toContainText('未更新')
  })

  test('警告条包含立即同步快捷按钮', async ({ page }) => {
    await page.goto('/dashboard')
    await page.waitForSelector('[data-testid="dashboard-loaded"]')

    const syncButton = page.locator('[data-testid="data-outdated-alert"] button')
    await expect(syncButton).toBeVisible()
    await expect(syncButton).toContainText('立即同步')
  })
})
