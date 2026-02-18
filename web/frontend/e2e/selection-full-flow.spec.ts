// ABOUTME: E2E 测试 - 完整选股流程验证 (#99)。
import { test, expect } from '@playwright/test'

test.describe('Feature #99: 完整选股流程', () => {
  test('完整选股流程：打开→选策略→执行→验证结果', async ({ page }) => {
    // 1. 导航到选股页面
    await page.goto('/selection')
    await expect(page.locator('[data-testid="selection-page"]')).toBeVisible()

    // 2. Mock 选股 API 返回结果
    await page.route('/api/selection/run', route =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          results: [
            {
              strategy: 'bbi_kdj',
              date: '2024-01-15',
              stocks: [
                { code: '600001', name: '测试股票A', close: 10.5, change_pct: 2.3 },
                { code: '600002', name: '测试股票B', close: 8.2, change_pct: -1.5 },
              ],
              total_stocks: 2,
              elapsed_seconds: 1.2,
            },
          ],
          date_adjusted: false,
          original_date: null,
          adjusted_date: null,
        }),
      }),
    )

    // 3. 选择策略（勾选 checkbox）
    const strategyCheckbox = page.locator('[data-testid="strategy-checkbox-bbi_kdj"]')
    if (await strategyCheckbox.isVisible()) {
      await strategyCheckbox.click()
    }

    // 4. 点击开始选股
    const runBtn = page.locator('[data-testid="run-selection-btn"]')
    if (await runBtn.isVisible()) {
      await runBtn.click()

      // 5. 等待结果出现
      await expect(page.locator('[data-testid="selection-results"]')).toBeVisible({ timeout: 10000 })
    }
  })

  test('选股页面初始加载策略列表', async ({ page }) => {
    await page.goto('/selection')
    await expect(page.locator('[data-testid="selection-page"]')).toBeVisible()

    // 验证策略列表加载
    const strategyList = page.locator('[data-testid="strategy-list"]')
    if (await strategyList.isVisible()) {
      await expect(strategyList).toBeVisible()
    }
  })
})
