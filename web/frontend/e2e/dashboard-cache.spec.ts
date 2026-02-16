import { test, expect } from '@playwright/test'

/**
 * Feature #16: data_status.json 缓存回退
 *
 * 通过 API 级别验证——不管缓存是否存在，API 都应返回有效的数据状态。
 */

test.describe('Feature #16: 缓存回退到实时扫描', () => {
  test('API 无论缓存是否存在都正常返回数据状态', async ({ request }) => {
    const response = await request.get('/api/dashboard/overview')
    expect(response.status()).toBe(200)

    const data = await response.json()
    expect(data).toHaveProperty('data_status')

    // 验证每种数据类型都有状态
    const expectedTypes = ['kline', 'weekly', 'index', 'financial', 'sector', 'mktcap']
    for (const key of expectedTypes) {
      expect(data.data_status).toHaveProperty(key)
      expect(data.data_status[key]).toHaveProperty('synced')
      expect(data.data_status[key]).toHaveProperty('count')
    }
  })

  test('data_status 中有 latest_date 字段', async ({ request }) => {
    const response = await request.get('/api/dashboard/overview')
    expect(response.status()).toBe(200)

    const data = await response.json()
    const expectedTypes = ['kline', 'weekly', 'index', 'financial', 'sector', 'mktcap']
    for (const key of expectedTypes) {
      expect(data.data_status[key]).toHaveProperty('latest_date')
    }
  })
})
