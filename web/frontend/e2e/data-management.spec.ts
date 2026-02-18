// ABOUTME: E2E 测试 - 数据管理页面展示和同步功能 (#83, #84, #85, #86)。
import { test, expect } from '@playwright/test'

test.describe('Feature #83: 数据管理页面展示', () => {
  test('页面展示 6 种数据类型卡片', async ({ page }) => {
    await page.goto('/data-management')
    await expect(page.locator('[data-testid="data-management-page"]')).toBeVisible()

    // 验证 6 种数据类型卡片
    const dataTypes = ['kline', 'weekly', 'index', 'financial', 'sector', 'mktcap']
    for (const type of dataTypes) {
      await expect(page.locator(`[data-testid="data-type-card-${type}"]`)).toBeVisible()
    }
  })

  test('卡片显示中文名称', async ({ page }) => {
    await page.goto('/data-management')
    await expect(page.locator('[data-testid="data-type-card-kline"]')).toContainText('日K线')
    await expect(page.locator('[data-testid="data-type-card-weekly"]')).toContainText('周K线')
    await expect(page.locator('[data-testid="data-type-card-index"]')).toContainText('指数数据')
  })

  test('卡片显示文件数量', async ({ page }) => {
    await page.goto('/data-management')
    const klineCard = page.locator('[data-testid="data-type-card-kline"]')
    await expect(klineCard).toContainText('文件数量')
  })
})

test.describe('Feature #84: 未初始化状态', () => {
  test('data/ 不存在时显示未初始化', async ({ page }) => {
    // Mock API 返回全部 count=0 synced=false
    await page.route('/api/data/status', route =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          kline: { synced: false, count: 0, latest_date: null },
          weekly: { synced: false, count: 0, latest_date: null },
          index: { synced: false, count: 0, latest_date: null },
          financial: { synced: false, count: 0, latest_date: null },
          sector: { synced: false, count: 0, latest_date: null },
          mktcap: { synced: false, count: 0, latest_date: null },
          latest_trading_date: null,
        }),
      }),
    )

    await page.goto('/data-management')
    // 验证显示「未初始化」标签
    await expect(page.locator('[data-testid="data-type-card-kline"]')).toContainText('未初始化')
  })
})

test.describe('Feature #86: 数据同步按钮', () => {
  test('同步按钮可见', async ({ page }) => {
    await page.goto('/data-management')
    const syncBtn = page.locator('[data-testid="start-sync-btn"]')
    await expect(syncBtn).toBeVisible()
    await expect(syncBtn).toContainText('开始同步')
  })

  test('点击同步按钮调用 POST /api/data/sync', async ({ page }) => {
    await page.goto('/data-management')

    let syncCalled = false
    await page.route('/api/data/sync', async route => {
      if (route.request().method() === 'POST') {
        syncCalled = true
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ started: true, message: '数据同步已启动' }),
        })
      }
    })

    await page.locator('[data-testid="start-sync-btn"]').click()
    expect(syncCalled).toBe(true)
  })

  test('同步中按钮禁用', async ({ page }) => {
    // Mock sync-status 返回同步中
    await page.route('/api/data/sync-status', route =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ is_syncing: true, message: '同步中' }),
      }),
    )

    await page.goto('/data-management')
    const syncBtn = page.locator('[data-testid="start-sync-btn"]')
    await expect(syncBtn).toBeDisabled()
  })
})
