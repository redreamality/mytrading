import { test, expect } from '@playwright/test'

test.describe('Feature #1: Web 服务基础', () => {
  // 注意：Playwright baseURL 已配置为 http://127.0.0.1:18066
  // E2E 测试需要先启动 FastAPI 服务器

  test('Step 4: 访问根路径返回 200 和 HTML', async ({ page }) => {
    const response = await page.goto('/')
    expect(response?.status()).toBe(200)
    // 验证返回 HTML（前端 SPA 或 fallback 页面）
    const contentType = response?.headers()['content-type'] ?? ''
    expect(contentType).toContain('text/html')
  })

  test('Step 4: 健康检查端点返回 ok', async ({ request }) => {
    const response = await request.get('/api/health')
    expect(response.status()).toBe(200)
    const body = await response.json()
    expect(body.status).toBe('ok')
  })

  test('访问 /dashboard 返回 200（SPA 路由）', async ({ page }) => {
    const response = await page.goto('/dashboard')
    expect(response?.status()).toBe(200)
  })
})
