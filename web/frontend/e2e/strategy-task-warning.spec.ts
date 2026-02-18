// ABOUTME: E2E 测试 - 有任务运行时显示提示 (#81)。
import { test, expect } from '@playwright/test'

const MOCK_STRATEGIES = [
  { name: 'bbi_kdj', description: '少妇战法', enabled: true, params: { j_threshold: 20 } },
]

test.describe('Feature #81: 任务运行提示', () => {
  test('同步中时显示提示', async ({ page }) => {
    // Mock strategies API
    await page.route('/api/strategies', route =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(MOCK_STRATEGIES),
      }),
    )

    // Mock sync-status 返回 is_syncing: true
    await page.route('/api/data/sync-status', route =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ is_syncing: true, message: '正在同步数据...' }),
      }),
    )

    await page.goto('/strategy-config')
    await expect(page.locator('[data-testid="strategy-config-page"]')).toBeVisible()

    // 验证提示文字可见
    await expect(page.locator('[data-testid="task-running-warning"]')).toBeVisible()
    await expect(page.locator('[data-testid="task-running-warning"]')).toContainText(
      '配置修改不影响正在执行的任务',
    )
  })

  test('无任务时不显示提示', async ({ page }) => {
    // Mock strategies API
    await page.route('/api/strategies', route =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(MOCK_STRATEGIES),
      }),
    )

    // Mock sync-status 返回 is_syncing: false
    await page.route('/api/data/sync-status', route =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ is_syncing: false, message: '' }),
      }),
    )

    await page.goto('/strategy-config')
    await expect(page.locator('[data-testid="strategy-config-page"]')).toBeVisible()

    // 验证提示文字不可见
    await expect(page.locator('[data-testid="task-running-warning"]')).not.toBeVisible()
  })
})
