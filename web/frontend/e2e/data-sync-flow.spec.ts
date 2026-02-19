// ABOUTME: E2E 测试 - 完整数据同步流程（点击同步→查看进度→验证完成/失败状态）。
// Feature #102: 数据同步流程集成 E2E。
import { test, expect } from '@playwright/test'

const MOCK_DATA_STATUS = {
  kline: { synced: true, count: 100, latest_date: '2024-07-01' },
  weekly: { synced: true, count: 100, latest_date: '2024-07-01' },
  index: { synced: false, count: 0, latest_date: null },
  financial: { synced: false, count: 0, latest_date: null },
  sector: { synced: false, count: 0, latest_date: null },
  mktcap: { synced: false, count: 0, latest_date: null },
  latest_trading_date: '2024-07-01',
}

test.describe('Feature #102: 完整同步流程 E2E', () => {
  test('完整同步流程：点击→进度→完成', async ({ page }) => {
    let syncStatusCallCount = 0

    // Mock data status
    await page.route('/api/data/status', route =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(MOCK_DATA_STATUS),
      }),
    )

    // Mock sync trigger
    await page.route('/api/data/sync', route => {
      if (route.request().method() === 'POST') {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ started: true, message: '数据同步已启动' }),
        })
      }
      return route.continue()
    })

    // Mock sync-status: 前2次返回同步中，之后返回完成
    await page.route('/api/data/sync-status', route => {
      syncStatusCallCount++
      if (syncStatusCallCount <= 3) {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            is_syncing: syncStatusCallCount > 1,
            message: syncStatusCallCount > 1 ? '同步中' : '',
            stage: syncStatusCallCount > 1 ? '正在同步数据...' : null,
            elapsed_seconds: syncStatusCallCount * 2,
            error: null,
            failed_reason: null,
          }),
        })
      }
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          is_syncing: false,
          message: '',
          stage: null,
          elapsed_seconds: 0,
          error: null,
          failed_reason: null,
        }),
      })
    })

    await page.goto('/data-management')

    // 点击同步按钮
    await page.locator('[data-testid="start-sync-btn"]').click()
    await expect(page.getByText('数据同步已启动')).toBeVisible()

    // 验证进度显示
    await expect(page.locator('[data-testid="sync-progress"]')).toBeVisible({ timeout: 5000 })

    // 等待同步完成提示
    await expect(page.getByText('数据同步完成')).toBeVisible({ timeout: 15000 })
  })

  test('同步失败显示错误', async ({ page }) => {
    let syncStatusCallCount = 0

    await page.route('/api/data/status', route =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(MOCK_DATA_STATUS),
      }),
    )

    await page.route('/api/data/sync', route => {
      if (route.request().method() === 'POST') {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ started: true, message: '同步已启动' }),
        })
      }
      return route.continue()
    })

    // Mock sync-status: 先同步中，然后失败
    await page.route('/api/data/sync-status', route => {
      syncStatusCallCount++
      if (syncStatusCallCount <= 2) {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            is_syncing: syncStatusCallCount > 1,
            message: syncStatusCallCount > 1 ? '同步中' : '',
            stage: syncStatusCallCount > 1 ? '正在同步...' : null,
            elapsed_seconds: syncStatusCallCount * 2,
            error: null,
            failed_reason: null,
          }),
        })
      }
      // 返回失败状态
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          is_syncing: false,
          message: '',
          stage: null,
          elapsed_seconds: 0,
          error: 'Connection timeout',
          failed_reason: '网络连接失败，请检查网络设置',
        }),
      })
    })

    await page.goto('/data-management')
    await page.locator('[data-testid="start-sync-btn"]').click()

    // 等待错误提示（通过 data-testid 定位避免多元素冲突）
    await expect(page.locator('[data-testid="sync-error-alert"]')).toBeVisible({ timeout: 15000 })
    await expect(page.locator('[data-testid="sync-error-alert"]')).toContainText('网络连接失败')
  })
})
