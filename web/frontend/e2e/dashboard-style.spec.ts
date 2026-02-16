import { test, expect } from '@playwright/test'

test.describe('Feature #19: 数据过期警告条样式', () => {
  test('警告条使用橙色系背景', async ({ page }) => {
    await page.goto('/dashboard')
    await page.waitForSelector('[data-testid="dashboard-loaded"]')

    const apiResp = await page.request.get('/api/dashboard/overview')
    const data = await apiResp.json()

    if (data.data_outdated) {
      const alert = page.locator('[data-testid="data-outdated-alert"]')
      await expect(alert).toBeVisible()
      // 验证橙色系背景色 (#fff7e6 = rgb(255, 247, 230))
      const bgColor = await alert.evaluate(el =>
        getComputedStyle(el).backgroundColor
      )
      expect(bgColor).toBe('rgb(255, 247, 230)')
      // 验证文字清晰可读
      await expect(alert).toContainText('未更新')
    }
  })

  test('立即同步按钮可点击且样式突出', async ({ page }) => {
    await page.goto('/dashboard')
    await page.waitForSelector('[data-testid="dashboard-loaded"]')

    const apiResp = await page.request.get('/api/dashboard/overview')
    const data = await apiResp.json()

    if (data.data_outdated) {
      const syncButton = page.locator('[data-testid="data-outdated-alert"] button')
      await expect(syncButton).toBeVisible()
      await expect(syncButton).toBeEnabled()
      await expect(syncButton).toContainText('立即同步')
    }
  })
})
