import { test, expect } from '@playwright/test'

test.describe('Feature #32: GET /api/selection/history', () => {
  test('返回 200 状态码', async ({ request }) => {
    const resp = await request.get('/api/selection/history')
    expect(resp.status()).toBe(200)
  })

  test('返回数组格式', async ({ request }) => {
    const resp = await request.get('/api/selection/history')
    const data = await resp.json()
    expect(data).toBeInstanceOf(Array)
  })

  test('每条记录包含必要字段', async ({ request }) => {
    const resp = await request.get('/api/selection/history')
    const data = await resp.json()
    if (data.length > 0) {
      const item = data[0]
      expect(item).toHaveProperty('id')
      expect(item).toHaveProperty('strategy')
      expect(item).toHaveProperty('date')
      expect(item).toHaveProperty('stock_count')
    }
  })

  test('历史记录按日期降序排列', async ({ request }) => {
    const resp = await request.get('/api/selection/history')
    const data = await resp.json()
    if (data.length >= 2) {
      const dates = data.map((item: any) => item.date)
      const sorted = [...dates].sort().reverse()
      expect(dates).toEqual(sorted)
    }
  })
})

test.describe('Feature #33: GET /api/selection/{id}', () => {
  test('不存在的记录返回 404', async ({ request }) => {
    const resp = await request.get('/api/selection/99999999/nonexistent')
    expect(resp.status()).toBe(404)
  })

  test('已有记录返回 200 和完整字段', async ({ request }) => {
    // 先获取历史列表
    const historyResp = await request.get('/api/selection/history')
    const history = await historyResp.json()

    if (history.length > 0) {
      const itemId = history[0].id
      const resp = await request.get(`/api/selection/${itemId}`)
      expect(resp.status()).toBe(200)

      const data = await resp.json()
      expect(data).toHaveProperty('strategy')
      expect(data).toHaveProperty('date')
      expect(data).toHaveProperty('picks')
      expect(data).toHaveProperty('total_stocks')
      expect(data).toHaveProperty('elapsed_seconds')
    }
  })
})
