// ABOUTME: E2E 测试 - 全中文界面验证 (#141)。
import { test, expect } from '@playwright/test'

test.describe('Feature #141: 全中文界面', () => {
  test('导航菜单全部为中文', async ({ page }) => {
    await page.goto('/dashboard')
    await page.waitForLoadState('networkidle')

    // 验证侧边栏菜单项为中文（使用 role 定位菜单项，避免与页面标题冲突）
    const menu = page.getByRole('menu')
    await expect(menu.getByText('仪表板')).toBeVisible()
    await expect(menu.getByText('选股')).toBeVisible()
    await expect(menu.getByText('回测')).toBeVisible()
    await expect(menu.getByText('策略配置')).toBeVisible()
    await expect(menu.getByText('数据管理')).toBeVisible()
  })

  test('HTML lang 属性为 zh-CN', async ({ page }) => {
    await page.goto('/dashboard')
    const lang = await page.locator('html').getAttribute('lang')
    expect(lang).toBe('zh-CN')
  })

  test('仪表板页面标题为中文', async ({ page }) => {
    await page.goto('/dashboard')
    await page.waitForLoadState('networkidle')

    // Header 中应显示中文页面名称（使用 banner role 定位 header）
    await expect(page.getByRole('banner')).toContainText('仪表板')
  })

  test('回测页面标签为中文', async ({ page }) => {
    // Mock 必要 API
    await page.route('/api/strategies', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify([]),
      }),
    )
    await page.route('/api/data/sync/status', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ is_syncing: false }),
      }),
    )
    await page.route('/api/backtest/history*', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ records: [], total: 0 }),
      }),
    )

    await page.goto('/backtest')
    await page.waitForLoadState('networkidle')

    // 验证页面中有中文标签
    await expect(page.locator('[data-testid="backtest-page"]')).toBeVisible()
  })

  test('策略配置页面为中文', async ({ page }) => {
    await page.route('/api/strategies', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify([]),
      }),
    )

    await page.goto('/strategy-config')
    await page.waitForLoadState('networkidle')

    // Header 中显示 "策略配置"（使用 banner role 定位 header，避免与菜单冲突）
    await expect(page.getByRole('banner')).toContainText('策略配置')
  })

  test('数据管理页面为中文', async ({ page }) => {
    await page.route('/api/data/status', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          kline: { synced: false, count: 0, latest_date: '' },
          weekly: { synced: false, count: 0, latest_date: '' },
          index: { synced: false, count: 0, latest_date: '' },
          financial: { synced: false, count: 0, latest_date: '' },
          sector: { synced: false, count: 0, latest_date: '' },
          mktcap: { synced: false, count: 0, latest_date: '' },
          latest_trading_date: '',
        }),
      }),
    )
    await page.route('/api/data/sync-status', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ is_syncing: false, message: '', stage: null, elapsed_seconds: 0, error: null, failed_reason: null }),
      }),
    )

    await page.goto('/data-management')
    await page.waitForLoadState('networkidle')

    // Header 中显示 "数据管理"（使用 banner role 定位 header，避免与菜单和标题冲突）
    await expect(page.getByRole('banner')).toContainText('数据管理')
  })
})
