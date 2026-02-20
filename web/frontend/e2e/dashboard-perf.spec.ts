// ABOUTME: E2E 测试 - 仪表板加载性能验证 (#17, #127)。
import { test, expect } from '@playwright/test'

/**
 * Feature #17: 仪表板首页加载 < 3 秒
 * Feature #127: 无缓存加载 < 5 秒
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

test.describe('Feature #127: 无缓存加载 < 5 秒', () => {
  test('仪表板首次加载（无缓存）时间 < 5 秒', async ({ browser }) => {
    // 使用全新上下文模拟无缓存场景
    const context = await browser.newContext()
    const page = await context.newPage()

    const start = Date.now()
    await page.goto('/dashboard')
    // 等待页面完全加载
    await page.waitForLoadState('networkidle')
    const elapsed = Date.now() - start

    expect(elapsed).toBeLessThan(5000)
    await context.close()
  })
})
