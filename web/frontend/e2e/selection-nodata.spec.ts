import { test, expect } from '@playwright/test'

test.describe('Feature #30: 无数据时提示同步', () => {
  test('选股页面根据数据状态显示提示', async ({ page }) => {
    await page.goto('/selection')

    // 等待页面加载
    const selector = page.locator('[data-testid="strategy-selector"]')
    await expect(selector).toBeVisible({ timeout: 15000 })

    // 检查 dashboard API 返回的数据状态
    const apiResp = await page.request.get('/api/dashboard/overview')
    const overview = await apiResp.json()
    const anySynced = Object.values(overview.data_status).some(
      (s: any) => s.synced
    )

    if (!anySynced) {
      // 无数据时应显示提示
      const alert = page.locator('[data-testid="no-data-alert"]')
      await expect(alert).toBeVisible()
      await expect(alert).toContainText('同步数据')
      // 验证包含跳转链接
      const link = alert.locator('a')
      await expect(link).toBeVisible()
    } else {
      // 有数据时不应显示无数据提示
      const alert = page.locator('[data-testid="no-data-alert"]')
      await expect(alert).not.toBeVisible()
    }
  })
})

test.describe('Feature #31: 同步中禁用选股', () => {
  test('同步状态 API 返回正确格式', async ({ request }) => {
    const resp = await request.get('/api/data/sync-status')
    expect(resp.status()).toBe(200)
    const data = await resp.json()
    expect(data).toHaveProperty('is_syncing')
    expect(typeof data.is_syncing).toBe('boolean')
    expect(data).toHaveProperty('message')
  })

  test('选股页面检查同步状态', async ({ page }) => {
    await page.goto('/selection')
    const selector = page.locator('[data-testid="strategy-selector"]')
    await expect(selector).toBeVisible({ timeout: 15000 })

    // 检查同步状态
    const syncResp = await page.request.get('/api/data/sync-status')
    const syncStatus = await syncResp.json()

    if (syncStatus.is_syncing) {
      // 同步中应显示警告
      const alert = page.locator('[data-testid="sync-in-progress-alert"]')
      await expect(alert).toBeVisible()
      await expect(alert).toContainText('同步中')
      // 按钮应被禁用
      const button = page.locator('[data-testid="run-selection-button"]')
      await expect(button).toBeDisabled()
    } else {
      // 非同步中，同步警告不显示
      const alert = page.locator('[data-testid="sync-in-progress-alert"]')
      await expect(alert).not.toBeVisible()
    }
  })
})
