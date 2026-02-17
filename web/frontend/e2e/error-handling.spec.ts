import { test, expect } from '@playwright/test'

test.describe('Feature #105/#106: 统一错误响应格式和 HTTP 状态码映射', () => {
  test('GET /api/kline/999999 返回 404 + 统一格式', async ({ request }) => {
    const response = await request.get('/api/kline/999999')
    expect(response.status()).toBe(404)
    const data = await response.json()
    expect(data).toHaveProperty('code', 'NOT_FOUND')
    expect(data).toHaveProperty('message')
    expect(data).toHaveProperty('detail')
  })

  test('不存在的选股记录返回 404 + 统一格式', async ({ request }) => {
    const response = await request.get('/api/selection/99999999/nonexistent')
    expect(response.status()).toBe(404)
    const data = await response.json()
    expect(data).toHaveProperty('code', 'NOT_FOUND')
    expect(data).toHaveProperty('message')
    expect(data).toHaveProperty('detail')
  })

  test('POST /api/selection/run 缺少必要字段返回 422', async ({ request }) => {
    const response = await request.post('/api/selection/run', {
      data: {},
      headers: { 'Content-Type': 'application/json' },
    })
    expect(response.status()).toBe(422)
  })

  test('POST /api/selection/run 空策略列表返回 422', async ({ request }) => {
    const response = await request.post('/api/selection/run', {
      data: { strategies: [], date: 'today', adjust: 'qfq' },
      headers: { 'Content-Type': 'application/json' },
    })
    expect(response.status()).toBe(422)
  })

  test('GET /api/kline/000001?days=0 参数校验失败返回 422', async ({ request }) => {
    const response = await request.get('/api/kline/000001?days=0')
    expect(response.status()).toBe(422)
  })

  test('正常接口不受错误处理器影响', async ({ request }) => {
    const response = await request.get('/api/health')
    expect(response.status()).toBe(200)
    const data = await response.json()
    expect(data).toEqual({ status: 'ok' })
  })
})
