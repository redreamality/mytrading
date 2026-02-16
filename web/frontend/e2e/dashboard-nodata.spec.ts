import { test, expect } from '@playwright/test'

/**
 * Feature #6: data 目录不存在时界面正常加载
 * Feature #15: 无数据时仪表板占位提示
 *
 * 使用 Playwright route mock 模拟无数据场景，确保确定性测试。
 */

const NO_DATA_RESPONSE = {
  data_status: {
    kline: { synced: false, count: 0, latest_date: null },
    weekly: { synced: false, count: 0, latest_date: null },
    index: { synced: false, count: 0, latest_date: null },
    financial: { synced: false, count: 0, latest_date: null },
    sector: { synced: false, count: 0, latest_date: null },
    mktcap: { synced: false, count: 0, latest_date: null },
  },
  latest_trading_date: null,
  strategies: [],
  enabled_count: 0,
  total_count: 0,
  latest_selection: null,
  latest_backtest: null,
  data_outdated: false,
  data_outdated_days: 0,
}

test.describe('Feature #6 + #15: 无数据 / data 目录不存在场景', () => {
  test.beforeEach(async ({ page }) => {
    // Mock dashboard overview API 返回无数据状态
    await page.route('**/api/dashboard/overview', (route) => {
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(NO_DATA_RESPONSE),
      })
    })
  })

  test('页面正常加载不报错', async ({ page }) => {
    const response = await page.goto('/dashboard')
    expect(response?.status()).toBe(200)
    await page.waitForSelector('[data-testid="dashboard-loaded"]')
  })

  test('仪表板显示"数据目录未初始化"提示', async ({ page }) => {
    await page.goto('/dashboard')
    await page.waitForSelector('[data-testid="dashboard-loaded"]')

    const guide = page.locator('[data-testid="empty-data-guide"]')
    await expect(guide).toBeVisible()
    await expect(guide).toContainText('数据目录未初始化')
  })

  test('提供同步数据入口按钮', async ({ page }) => {
    await page.goto('/dashboard')
    await page.waitForSelector('[data-testid="dashboard-loaded"]')

    const syncButton = page.locator('[data-testid="empty-data-guide"] button')
    await expect(syncButton).toBeVisible()
    await expect(syncButton).toContainText('同步数据')
  })

  test('无数据时不显示数据状态卡片', async ({ page }) => {
    await page.goto('/dashboard')
    await page.waitForSelector('[data-testid="dashboard-loaded"]')

    const cards = page.locator('[data-testid="data-status-card"]')
    await expect(cards).toHaveCount(0)
  })

  test('无数据时选股摘要不显示', async ({ page }) => {
    await page.goto('/dashboard')
    await page.waitForSelector('[data-testid="dashboard-loaded"]')

    const selectionCard = page.locator('[data-testid="latest-selection-card"]')
    await expect(selectionCard).toHaveCount(0)
  })
})
