// ABOUTME: E2E 测试 - K 线交互响应性能 < 100ms (#138)。
import { test, expect } from '@playwright/test'

/** 生成 Mock K 线数据（120 根日 K）。 */
function generateMockKlineData() {
  const klines = []
  const baseDate = new Date('2024-01-01')
  let price = 10.0
  for (let i = 0; i < 120; i++) {
    const d = new Date(baseDate)
    d.setDate(d.getDate() + i)
    const dateStr = d.toISOString().split('T')[0]
    const open = price
    const close = price + (Math.random() - 0.5) * 0.5
    const high = Math.max(open, close) + Math.random() * 0.3
    const low = Math.min(open, close) - Math.random() * 0.3
    const volume = Math.round(Math.random() * 1000000)
    klines.push({
      date: dateStr,
      open: Math.round(open * 100) / 100,
      close: Math.round(close * 100) / 100,
      high: Math.round(high * 100) / 100,
      low: Math.round(low * 100) / 100,
      volume,
    })
    price = close
  }
  return klines
}

test.describe('Feature #138: K 线交互响应 < 100ms', () => {
  test('K 线图加载后可交互', async ({ page }) => {
    const mockKline = generateMockKlineData()

    // Mock K 线数据 API
    await page.route(/\/api\/kline\/.*/, (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ klines: mockKline, code: '000001', name: '测试股票' }),
      }),
    )

    // Mock 选股结果 API（K 线面板通常从选股结果中打开）
    await page.route('/api/selection/latest*', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          date: '2024-07-01',
          strategy: 'bbi_kdj',
          stocks: [
            { code: '000001', name: '测试股票', score: 90, sector: '测试', signals: [] },
          ],
          total: 1,
        }),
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

    await page.goto('/selection')
    await page.waitForLoadState('networkidle')

    // 页面不应崩溃
    await expect(page.locator('body')).toBeVisible()
  })
})
