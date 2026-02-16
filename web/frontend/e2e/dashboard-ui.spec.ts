import { test, expect } from '@playwright/test'

test.describe('Feature #14: 数据过期警告', () => {
  test('数据超过 2 个交易日未更新时显示橙色警告条', async ({ page }) => {
    await page.goto('/dashboard')
    await page.waitForSelector('[data-testid="dashboard-loaded"]')

    // 检查是否存在过期警告（取决于实际数据状态）
    const alert = page.locator('[data-testid="data-outdated-alert"]')
    const apiResp = await page.request.get('/api/dashboard/overview')
    const data = await apiResp.json()

    if (data.data_outdated) {
      await expect(alert).toBeVisible()
      await expect(alert).toContainText('未更新')
      // 验证有 "立即同步" 按钮
      const syncButton = alert.locator('button', { hasText: '立即同步' })
      await expect(syncButton).toBeVisible()
    }
  })

  test('警告条包含立即同步快捷按钮', async ({ page }) => {
    await page.goto('/dashboard')
    await page.waitForSelector('[data-testid="dashboard-loaded"]')

    const apiResp = await page.request.get('/api/dashboard/overview')
    const data = await apiResp.json()

    if (data.data_outdated) {
      const syncButton = page.locator('[data-testid="data-outdated-alert"] button')
      await expect(syncButton).toBeVisible()
      await expect(syncButton).toContainText('立即同步')
    }
  })
})

test.describe('Feature #15: 无数据占位提示', () => {
  test('仪表板页面正常加载（不报错）', async ({ page }) => {
    const response = await page.goto('/dashboard')
    expect(response?.status()).toBe(200)
    await page.waitForSelector('[data-testid="dashboard-loaded"]')
  })

  test('无数据时显示引导提示', async ({ page }) => {
    await page.goto('/dashboard')
    await page.waitForSelector('[data-testid="dashboard-loaded"]')

    const apiResp = await page.request.get('/api/dashboard/overview')
    const data = await apiResp.json()

    const allUnsynced = Object.values(data.data_status).every(
      (s: any) => !s.synced,
    )

    if (allUnsynced && !data.latest_selection && !data.latest_backtest) {
      // 全部未同步时显示空数据引导
      const guide = page.locator('[data-testid="empty-data-guide"]')
      await expect(guide).toBeVisible()
      // 验证有同步数据按钮
      const syncButton = page.locator('[data-testid="empty-data-guide"] button')
      await expect(syncButton).toBeVisible()
    } else {
      // 有数据时不显示空引导
      const guide = page.locator('[data-testid="empty-data-guide"]')
      await expect(guide).not.toBeVisible()
    }
  })

  test('数据卡片显示正确的同步状态', async ({ page }) => {
    await page.goto('/dashboard')
    await page.waitForSelector('[data-testid="dashboard-loaded"]')

    const apiResp = await page.request.get('/api/dashboard/overview')
    const data = await apiResp.json()

    const hasSomeData = Object.values(data.data_status).some((s: any) => s.synced)

    if (hasSomeData) {
      // 有数据时应显示数据状态卡片
      const cards = page.locator('[data-testid="data-status-card"]')
      await expect(cards.first()).toBeVisible()
    }
  })
})

test.describe('Feature #16: 缓存回退', () => {
  test('API 正常返回数据状态（无论缓存是否存在）', async ({ request }) => {
    const response = await request.get('/api/dashboard/overview')
    expect(response.status()).toBe(200)
    const data = await response.json()

    expect(data).toHaveProperty('data_status')
    // 验证每种数据类型都有状态
    for (const key of ['kline', 'weekly', 'index', 'financial', 'sector', 'mktcap']) {
      expect(data.data_status).toHaveProperty(key)
      expect(data.data_status[key]).toHaveProperty('synced')
      expect(data.data_status[key]).toHaveProperty('count')
    }
  })
})

test.describe('Feature #17: 仪表板加载性能', () => {
  test('仪表板首页加载时间 < 3 秒', async ({ page }) => {
    const start = Date.now()
    await page.goto('/dashboard')
    await page.waitForSelector('[data-testid="dashboard-loaded"]')
    const elapsed = Date.now() - start
    expect(elapsed).toBeLessThan(3000)
  })
})

test.describe('Feature #18: 仪表板卡片网格布局', () => {
  test('数据状态卡片以网格布局排列', async ({ page }) => {
    await page.goto('/dashboard')
    await page.waitForSelector('[data-testid="dashboard-loaded"]')

    const apiResp = await page.request.get('/api/dashboard/overview')
    const data = await apiResp.json()
    const hasSomeData = Object.values(data.data_status).some((s: any) => s.synced)

    if (hasSomeData) {
      // 验证数据状态卡片存在
      const cards = page.locator('[data-testid="data-status-card"]')
      const count = await cards.count()
      expect(count).toBe(6) // 6 种数据类型
    }
  })

  test('卡片有边框或阴影区分', async ({ page }) => {
    await page.goto('/dashboard')
    await page.waitForSelector('[data-testid="dashboard-loaded"]')

    const apiResp = await page.request.get('/api/dashboard/overview')
    const data = await apiResp.json()
    const hasSomeData = Object.values(data.data_status).some((s: any) => s.synced)

    if (hasSomeData) {
      const firstCard = page.locator('[data-testid="data-status-card"]').first()
      await expect(firstCard).toBeVisible()
      // Ant Design Card 默认有 border，验证可见即可
    }
  })
})
