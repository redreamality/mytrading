import { test, expect } from '@playwright/test'

test.describe('Feature #82: GET /api/data/status', () => {
  test('返回各数据类型同步状态', async ({ request }) => {
    const resp = await request.get('/api/data/status')
    expect(resp.status()).toBe(200)
    const data = await resp.json()
    for (const key of ['kline', 'weekly', 'index', 'financial', 'sector', 'mktcap']) {
      expect(data).toHaveProperty(key)
      expect(data[key]).toHaveProperty('synced')
      expect(data[key]).toHaveProperty('count')
      expect(data[key]).toHaveProperty('latest_date')
    }
    expect(data).toHaveProperty('latest_trading_date')
  })

  test('每种数据类型的 count 为非负整数', async ({ request }) => {
    const resp = await request.get('/api/data/status')
    const data = await resp.json()
    for (const key of ['kline', 'weekly', 'index', 'financial', 'sector', 'mktcap']) {
      expect(data[key].count).toBeGreaterThanOrEqual(0)
      expect(Number.isInteger(data[key].count)).toBe(true)
    }
  })
})
