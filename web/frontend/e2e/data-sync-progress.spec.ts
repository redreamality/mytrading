// ABOUTME: E2E 测试 - 数据同步进度显示、自动刷新、非阻塞 UI、错误显示和状态恢复。
// Features: #87(进度显示), #88(自动刷新), #90(非阻塞UI), #91(错误显示), #92(状态恢复)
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

test.describe('Feature #87: 同步进度显示', () => {
  test('同步中显示进度信息', async ({ page }) => {
    // Mock sync-status 返回同步中 + 阶段 + 耗时
    await page.route('/api/data/sync-status', route =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          is_syncing: true,
          message: '数据同步中',
          stage: '正在同步数据...',
          elapsed_seconds: 15.5,
          error: null,
          failed_reason: null,
        }),
      }),
    )
    await page.route('/api/data/status', route =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(MOCK_DATA_STATUS),
      }),
    )

    await page.goto('/data-management')

    // 验证进度容器可见
    await expect(page.locator('[data-testid="sync-progress"]')).toBeVisible()
    // 验证阶段文本
    await expect(page.locator('[data-testid="sync-stage"]')).toContainText('正在同步数据')
    // 验证耗时文本
    await expect(page.locator('[data-testid="sync-elapsed"]')).toBeVisible()
  })

  test('同步中按钮禁用', async ({ page }) => {
    await page.route('/api/data/sync-status', route =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          is_syncing: true,
          message: '同步中',
          stage: '正在同步...',
          elapsed_seconds: 5,
          error: null,
          failed_reason: null,
        }),
      }),
    )
    await page.route('/api/data/status', route =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(MOCK_DATA_STATUS),
      }),
    )

    await page.goto('/data-management')
    await expect(page.locator('[data-testid="start-sync-btn"]')).toBeDisabled()
  })
})

test.describe('Feature #88: 同步完成自动刷新', () => {
  test('同步完成后显示成功提示', async ({ page }) => {
    let callCount = 0
    // 第一次返回同步中，后续返回完成
    await page.route('/api/data/sync-status', route => {
      callCount++
      if (callCount <= 2) {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            is_syncing: true,
            message: '同步中',
            stage: '正在同步...',
            elapsed_seconds: callCount * 2,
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
    await page.route('/api/data/status', route =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(MOCK_DATA_STATUS),
      }),
    )
    await page.route('/api/data/sync', route =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ started: true, message: '同步已启动' }),
      }),
    )

    await page.goto('/data-management')
    await page.locator('[data-testid="start-sync-btn"]').click()
    // 等待轮询完成
    await expect(page.getByText('数据同步完成')).toBeVisible({ timeout: 15000 })
  })
})

test.describe('Feature #90: 非阻塞 UI', () => {
  test('同步中可以导航到其他页面', async ({ page }) => {
    await page.route('/api/data/sync-status', route =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          is_syncing: true,
          message: '同步中',
          stage: '正在同步...',
          elapsed_seconds: 5,
          error: null,
          failed_reason: null,
        }),
      }),
    )
    await page.route('/api/data/status', route =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(MOCK_DATA_STATUS),
      }),
    )

    await page.goto('/data-management')
    await expect(page.locator('[data-testid="sync-progress"]')).toBeVisible()

    // 导航到仪表板（非阻塞）
    await page.goto('/dashboard')
    await expect(page).toHaveURL(/\/dashboard/)
  })
})

test.describe('Feature #91: 同步失败错误显示', () => {
  test('同步失败后显示错误提示', async ({ page }) => {
    await page.route('/api/data/sync-status', route =>
      route.fulfill({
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
      }),
    )
    await page.route('/api/data/status', route =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(MOCK_DATA_STATUS),
      }),
    )

    await page.goto('/data-management')
    await expect(page.locator('[data-testid="sync-error-alert"]')).toBeVisible()
    await expect(page.locator('[data-testid="sync-error-alert"]')).toContainText('网络连接失败')
  })
})

test.describe('Feature #92: 状态恢复', () => {
  test('页面加载时恢复同步中的状态', async ({ page }) => {
    // Mock 返回同步进行中
    await page.route('/api/data/sync-status', route =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          is_syncing: true,
          message: '同步中',
          stage: '恢复中...',
          elapsed_seconds: 0,
          error: null,
          failed_reason: null,
        }),
      }),
    )
    await page.route('/api/data/status', route =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(MOCK_DATA_STATUS),
      }),
    )

    await page.goto('/data-management')

    // 验证按钮禁用（恢复了同步状态）
    await expect(page.locator('[data-testid="start-sync-btn"]')).toBeDisabled()
    // 验证进度显示
    await expect(page.locator('[data-testid="sync-progress"]')).toBeVisible()
  })
})
