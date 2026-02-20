// ABOUTME: E2E 测试 - 选股结果展示性能 < 2 秒 (#136)。
import { test, expect } from '@playwright/test'

/** 生成 Mock 选股结果数据（50 只股票）。 */
function generateMockSelectionResult() {
  const stocks = []
  for (let i = 1; i <= 50; i++) {
    stocks.push({
      code: String(i).padStart(6, '0'),
      name: `测试股票${i}`,
      score: Math.round(Math.random() * 100),
      sector: '测试板块',
      signals: ['信号A', '信号B'],
    })
  }
  return {
    date: '2024-07-01',
    strategy: 'bbi_kdj',
    stocks,
    total: stocks.length,
  }
}

test.describe('Feature #136: 选股结果展示 < 2 秒', () => {
  test('选股结果页面渲染时间 < 2 秒', async ({ page }) => {
    const mockResult = generateMockSelectionResult()

    // Mock 选股结果 API
    await page.route('/api/selection/latest*', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(mockResult),
      }),
    )
    await page.route('/api/selection/history*', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ records: [], total: 0 }),
      }),
    )
    await page.route('/api/data/sync/status', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ is_syncing: false }),
      }),
    )
    await page.route('/api/data/sync-status', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ is_syncing: false, message: '' }),
      }),
    )
    await page.route('/api/strategies', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify([
          { name: 'bbi_kdj', description: 'BBI+KDJ', enabled: true, params: {} },
        ]),
      }),
    )

    const start = Date.now()
    await page.goto('/selection')
    await page.waitForLoadState('networkidle')
    const elapsed = Date.now() - start

    expect(elapsed).toBeLessThan(2000)
  })
})
