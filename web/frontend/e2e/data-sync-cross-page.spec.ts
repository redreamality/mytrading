// ABOUTME: E2E 测试 - 数据同步期间跨页面禁用选股和回测执行按钮。
// Feature #89: 同步期间选股页面和回测页面的执行按钮禁用并提示。
import { test, expect } from '@playwright/test'

test.describe('Feature #89: 跨页面同步禁用', () => {
  test('同步期间选股页面执行按钮禁用', async ({ page }) => {
    // Mock sync-status 返回同步中
    await page.route('/api/data/sync-status', route =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          is_syncing: true,
          message: '数据同步中，请等待同步完成后再执行选股',
          stage: '正在同步...',
          elapsed_seconds: 5,
          error: null,
          failed_reason: null,
        }),
      }),
    )

    await page.goto('/selection')
    // 验证同步提示可见
    await expect(page.locator('[data-testid="sync-in-progress-alert"]')).toBeVisible()
    // 验证执行按钮禁用
    await expect(page.locator('[data-testid="run-selection-button"]')).toBeDisabled()
  })

  test('同步期间回测页面执行按钮禁用', async ({ page }) => {
    // Mock sync-status 返回同步中
    await page.route('/api/data/sync-status', route =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          is_syncing: true,
          message: '数据同步中',
          stage: '正在同步...',
          elapsed_seconds: 5,
          error: null,
          failed_reason: null,
        }),
      }),
    )

    await page.goto('/backtest')
    // 验证同步提示可见
    await expect(page.locator('[data-testid="sync-disabled-tip"]')).toBeVisible()
    // 验证提交按钮禁用
    await expect(page.locator('[data-testid="run-backtest-btn"]')).toBeDisabled()
  })
})
