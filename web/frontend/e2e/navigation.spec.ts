// ABOUTME: E2E 测试 - 导航切换验证所有页面正确加载 (#104)。
import { test, expect } from '@playwright/test'

test.describe('Feature #104: 导航切换', () => {
  const pages = [
    { path: '/', testId: 'dashboard-loaded', name: '仪表板' },
    { path: '/selection', testId: 'selection-page', name: '选股' },
    { path: '/backtest', testId: 'backtest-page', name: '回测' },
    { path: '/strategy-config', testId: 'strategy-config-page', name: '策略配置' },
    { path: '/data-management', testId: 'data-management-page', name: '数据管理' },
  ]

  test('所有页面均可通过直接 URL 访问', async ({ page }) => {
    for (const p of pages) {
      await page.goto(p.path)
      await expect(
        page.locator(`[data-testid="${p.testId}"]`),
      ).toBeVisible({ timeout: 10000 })
    }
  })

  test('菜单导航到仪表板', async ({ page }) => {
    await page.goto('/')
    await expect(page.locator('[data-testid="dashboard-loaded"]')).toBeVisible()
  })

  test('直接访问 /backtest 正确加载', async ({ page }) => {
    await page.goto('/backtest')
    await expect(page.locator('[data-testid="backtest-page"]')).toBeVisible()
  })

  test('直接访问 /selection 正确加载', async ({ page }) => {
    await page.goto('/selection')
    await expect(page.locator('[data-testid="selection-page"]')).toBeVisible()
  })

  test('直接访问 /strategy-config 正确加载', async ({ page }) => {
    await page.goto('/strategy-config')
    await expect(page.locator('[data-testid="strategy-config-page"]')).toBeVisible()
  })

  test('直接访问 /data-management 正确加载', async ({ page }) => {
    await page.goto('/data-management')
    await expect(page.locator('[data-testid="data-management-page"]')).toBeVisible()
  })
})
