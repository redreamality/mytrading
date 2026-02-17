import { test, expect } from '@playwright/test'

test.describe('Feature #39: K 线 API', () => {
  test('GET /api/kline/000001 返回 200 和 kline_data 字段', async ({ request }) => {
    const response = await request.get('/api/kline/000001')
    expect(response.status()).toBe(200)
    const data = await response.json()
    expect(data).toHaveProperty('code', '000001')
    expect(data).toHaveProperty('kline_data')
    expect(Array.isArray(data.kline_data)).toBe(true)
    expect(data.kline_data.length).toBeGreaterThan(0)
  })

  test('K 线数据包含必要字段', async ({ request }) => {
    const response = await request.get('/api/kline/000001?days=5')
    const data = await response.json()
    expect(data.kline_data.length).toBe(5)
    const bar = data.kline_data[0]
    expect(bar).toHaveProperty('date')
    expect(bar).toHaveProperty('open')
    expect(bar).toHaveProperty('high')
    expect(bar).toHaveProperty('low')
    expect(bar).toHaveProperty('close')
    expect(bar).toHaveProperty('volume')
  })

  test('不存在的代码返回 404', async ({ request }) => {
    const response = await request.get('/api/kline/999999')
    expect(response.status()).toBe(404)
    const data = await response.json()
    expect(data.code).toBe('NOT_FOUND')
  })

  test('strategy=bbi_kdj 返回 BBI, K, D, J, DIF 指标', async ({ request }) => {
    const response = await request.get('/api/kline/000001?strategy=bbi_kdj')
    expect(response.status()).toBe(200)
    const data = await response.json()
    expect(data).toHaveProperty('indicators')
    const names = data.indicators.map((ind: any) => ind.name)
    expect(names).toContain('BBI')
    expect(names).toContain('K')
    expect(names).toContain('D')
    expect(names).toContain('J')
    expect(names).toContain('DIF')
  })

  test('indicators 长度与 kline_data 长度一致', async ({ request }) => {
    const response = await request.get('/api/kline/000001?strategy=bbi_kdj&days=30')
    const data = await response.json()
    const klineLen = data.kline_data.length
    for (const ind of data.indicators) {
      expect(ind.values.length).toBe(klineLen)
    }
  })

  test('signal_date 字段为 null 或日期格式', async ({ request }) => {
    const response = await request.get('/api/kline/000001?strategy=bbi_kdj')
    const data = await response.json()
    expect(data).toHaveProperty('signal_date')
    if (data.signal_date !== null) {
      expect(data.signal_date).toMatch(/^\d{4}-\d{2}-\d{2}$/)
    }
  })

  test('无 strategy 参数时 indicators 为空', async ({ request }) => {
    const response = await request.get('/api/kline/000001')
    const data = await response.json()
    expect(data.indicators).toEqual([])
  })

  test('strategy=big_bullish 返回知行线指标', async ({ request }) => {
    const response = await request.get('/api/kline/000001?strategy=big_bullish')
    expect(response.status()).toBe(200)
    const data = await response.json()
    const names = data.indicators.map((ind: any) => ind.name)
    expect(names).toContain('ZXDQ')
    expect(names).toContain('ZXDKX')
  })
})
