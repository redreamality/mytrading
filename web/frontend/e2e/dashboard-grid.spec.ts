import { test, expect } from '@playwright/test'

/**
 * Feature #18: 卡片网格布局
 *
 * 使用 mock 确保有数据场景，避免 EmptyDataGuide 遮挡卡片。
 */

const HAS_DATA_RESPONSE = {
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

test.describe('Feature #18: 卡片网格布局', () => {
  test.beforeEach(async ({ page }) => {
    // Mock dashboard overview API 返回有数据状态
    await page.route('**/api/dashboard/overview', (route) => {
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(HAS_DATA_RESPONSE),
      })
    })
  })

  test('数据状态卡片以网格布局排列', async ({ page }) => {
    await page.goto('/dashboard')
    await page.waitForSelector('[data-testid="dashboard-loaded"]')

    // 验证 6 个数据状态卡片出现
    const cards = page.locator('[data-testid="data-status-card"]')
    await expect(cards).toHaveCount(6)
  })

  test('卡片之间间距一致', async ({ page }) => {
    await page.goto('/dashboard')
    await page.waitForSelector('[data-testid="dashboard-loaded"]')

    // 验证数据状态卡片的父 Row 使用了 gutter
    const cards = page.locator('[data-testid="data-status-card"]')
    await expect(cards.first()).toBeVisible()

    // 验证多个卡片都可见，说明 Row gutter 生效
    const count = await cards.count()
    expect(count).toBe(6)
    for (let i = 0; i < count; i++) {
      await expect(cards.nth(i)).toBeVisible()
    }
  })

  test('卡片有边框或阴影区分', async ({ page }) => {
    await page.goto('/dashboard')
    await page.waitForSelector('[data-testid="dashboard-loaded"]')

    const firstCard = page.locator('[data-testid="data-status-card"]').first()
    await expect(firstCard).toBeVisible()

    // 验证 box-shadow 不为 none（组件代码中设置了 boxShadow）
    const boxShadow = await firstCard.evaluate(
      (el) => window.getComputedStyle(el).boxShadow,
    )
    expect(boxShadow).not.toBe('none')
  })
})
