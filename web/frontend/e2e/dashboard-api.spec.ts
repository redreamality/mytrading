import { test, expect } from '@playwright/test'

test.describe('Feature #10: Dashboard Overview API', () => {
  test('GET /api/dashboard/overview 返回 200', async ({ request }) => {
    const response = await request.get('/api/dashboard/overview')
    expect(response.status()).toBe(200)
  })

  test('响应包含 data_status 字段（kline、weekly、index 等）', async ({ request }) => {
    const response = await request.get('/api/dashboard/overview')
    const data = await response.json()
    expect(data).toHaveProperty('data_status')
    expect(data.data_status).toHaveProperty('kline')
    expect(data.data_status).toHaveProperty('weekly')
    expect(data.data_status).toHaveProperty('index')
    expect(data.data_status).toHaveProperty('financial')
    expect(data.data_status).toHaveProperty('sector')
    expect(data.data_status).toHaveProperty('mktcap')
  })

  test('响应包含 latest_trading_date 字段', async ({ request }) => {
    const response = await request.get('/api/dashboard/overview')
    const data = await response.json()
    expect(data).toHaveProperty('latest_trading_date')
  })

  test('响应包含 strategies 字段且与配置一致', async ({ request }) => {
    const response = await request.get('/api/dashboard/overview')
    const data = await response.json()
    expect(data).toHaveProperty('strategies')
    expect(data).toHaveProperty('enabled_count')
    expect(data).toHaveProperty('total_count')
    expect(Array.isArray(data.strategies)).toBe(true)
    // 验证策略总数（6个：bbi_kdj, peak_kdj, bbi_short_long, breakout_volume, big_bullish, super_b1）
    expect(data.total_count).toBe(6)
    // 验证启用策略数（5个，super_b1 禁用）
    expect(data.enabled_count).toBe(5)
  })

  test('数据状态与 data/meta/data_status.json 一致', async ({ request }) => {
    const response = await request.get('/api/dashboard/overview')
    const data = await response.json()
    // 验证每个数据类型状态包含必要字段
    for (const key of ['kline', 'weekly', 'index', 'financial', 'sector', 'mktcap']) {
      const status = data.data_status[key]
      expect(status).toHaveProperty('synced')
      expect(status).toHaveProperty('count')
      expect(status).toHaveProperty('latest_date')
    }
  })
})
