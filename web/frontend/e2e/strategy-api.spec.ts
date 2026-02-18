import { test, expect } from '@playwright/test'

test.describe('Feature #74: GET /api/strategies', () => {
  test('返回所有策略配置', async ({ request }) => {
    const resp = await request.get('/api/strategies')
    expect(resp.status()).toBe(200)
    const data = await resp.json()
    expect(data.length).toBeGreaterThanOrEqual(5)
    for (const s of data) {
      expect(s).toHaveProperty('name')
      expect(s).toHaveProperty('enabled')
      expect(s).toHaveProperty('params')
      expect(s).toHaveProperty('description')
    }
  })

  test('每个策略的 params 是对象', async ({ request }) => {
    const resp = await request.get('/api/strategies')
    const data = await resp.json()
    for (const s of data) {
      expect(typeof s.params).toBe('object')
    }
  })

  test('包含已知策略 bbi_kdj', async ({ request }) => {
    const resp = await request.get('/api/strategies')
    const data = await resp.json()
    const bbiKdj = data.find((s: any) => s.name === 'bbi_kdj')
    expect(bbiKdj).toBeDefined()
    expect(bbiKdj.enabled).toBe(true)
    expect(bbiKdj.description).toContain('少妇战法')
  })
})
