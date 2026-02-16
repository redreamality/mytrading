import { test, expect } from '@playwright/test'

/**
 * Feature #17: 仪表板首页加载 < 3 秒
 */

test.describe('Feature #17: 仪表板加载性能', () => {
  test('仪表板首页加载时间 < 3 秒', async ({ page }) => {
    const start = Date.now()
    await page.goto('/dashboard')
    await page.waitForSelector('[data-testid="dashboard-loaded"]')
    const elapsed = Date.now() - start
    expect(elapsed).toBeLessThan(3000)
  })

  test('仪表板 API 响应时间 < 2 秒', async ({ request }) => {
    const start = Date.now()
    const response = await request.get('/api/dashboard/overview')
    const elapsed = Date.now() - start

    expect(response.status()).toBe(200)
    expect(elapsed).toBeLessThan(2000)
  })
})
