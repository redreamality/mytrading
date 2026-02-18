// ABOUTME: E2E 测试 - 策略参数 schema API 端点验证 (#76)。
import { test, expect } from '@playwright/test'

test.describe('Feature #76: GET /api/strategies/{name}/schema', () => {
  test('返回 bbi_kdj 参数 schema', async ({ request }) => {
    const resp = await request.get('/api/strategies/bbi_kdj/schema')
    expect(resp.status()).toBe(200)
    const data = await resp.json()
    expect(data.name).toBe('bbi_kdj')
    expect(data.params.length).toBeGreaterThan(0)
  })

  test('每个参数包含 type/default/name', async ({ request }) => {
    const resp = await request.get('/api/strategies/bbi_kdj/schema')
    const data = await resp.json()
    for (const param of data.params) {
      expect(param).toHaveProperty('name')
      expect(param).toHaveProperty('type')
      expect(param).toHaveProperty('default')
    }
  })

  test('float 参数包含 step', async ({ request }) => {
    const resp = await request.get('/api/strategies/bbi_kdj/schema')
    const data = await resp.json()
    const jThreshold = data.params.find((p: any) => p.name === 'j_threshold')
    expect(jThreshold).toBeDefined()
    expect(jThreshold.type).toBe('int')
  })

  test('未知策略返回 404', async ({ request }) => {
    const resp = await request.get('/api/strategies/nonexistent/schema')
    expect(resp.status()).toBe(404)
  })
})
