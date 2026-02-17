import { test, expect } from '@playwright/test'

test.describe('Feature #34: 选股结果按策略分组展示', () => {
  test('结果区域显示 selection-results 容器', async ({ page }) => {
    // Mock API 返回有结果的选股数据
    await page.route('**/api/selection/run', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          results: [
            {
              strategy: 'bbi_kdj',
              date: '2026-02-01',
              stocks: [
                { code: '000001', name: '', close: 15.5, change_pct: 2.35 },
                { code: '600519', name: '', close: 1800.0, change_pct: -1.2 },
              ],
              total_stocks: 5000,
              elapsed_seconds: 10.5,
            },
            {
              strategy: 'peak_kdj',
              date: '2026-02-01',
              stocks: [
                { code: '000002', name: '', close: 8.88, change_pct: 0.5 },
              ],
              total_stocks: 5000,
              elapsed_seconds: 5.2,
            },
          ],
          date_adjusted: false,
          original_date: null,
          adjusted_date: null,
        }),
      })
    })

    await page.goto('/selection')
    // 等待策略加载
    const selector = page.locator('[data-testid="strategy-selector"]')
    await expect(selector).toBeVisible()

    // 点击选股按钮
    const button = page.locator('[data-testid="run-selection-button"]')
    await button.click()

    // 等待结果出现
    const results = page.locator('[data-testid="selection-results"]')
    await expect(results).toBeVisible({ timeout: 15000 })
  })

  test('每个策略结果卡片显示策略名称', async ({ page }) => {
    await page.route('**/api/selection/run', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          results: [
            {
              strategy: 'bbi_kdj',
              date: '2026-02-01',
              stocks: [{ code: '000001', name: '', close: 15.5, change_pct: 2.35 }],
              total_stocks: 5000,
              elapsed_seconds: 10.5,
            },
          ],
          date_adjusted: false,
          original_date: null,
          adjusted_date: null,
        }),
      })
    })

    await page.goto('/selection')
    const selector = page.locator('[data-testid="strategy-selector"]')
    await expect(selector).toBeVisible()

    const button = page.locator('[data-testid="run-selection-button"]')
    await button.click()

    // 验证策略名称显示
    const strategyName = page.locator('[data-testid="result-strategy-name-bbi_kdj"]')
    await expect(strategyName).toBeVisible({ timeout: 15000 })
    await expect(strategyName).toContainText('bbi_kdj')
  })

  test('显示选出股票数量 Badge', async ({ page }) => {
    await page.route('**/api/selection/run', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          results: [
            {
              strategy: 'bbi_kdj',
              date: '2026-02-01',
              stocks: [
                { code: '000001', name: '', close: 15.5, change_pct: 2.35 },
                { code: '600519', name: '', close: 1800.0, change_pct: -1.2 },
              ],
              total_stocks: 5000,
              elapsed_seconds: 10.5,
            },
          ],
          date_adjusted: false,
          original_date: null,
          adjusted_date: null,
        }),
      })
    })

    await page.goto('/selection')
    const selector = page.locator('[data-testid="strategy-selector"]')
    await expect(selector).toBeVisible()

    const button = page.locator('[data-testid="run-selection-button"]')
    await button.click()

    // 验证股票数量 Badge
    const badge = page.locator('[data-testid="result-stock-count-bbi_kdj"]')
    await expect(badge).toBeVisible({ timeout: 15000 })
  })

  test('多策略时有多个分组', async ({ page }) => {
    await page.route('**/api/selection/run', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          results: [
            {
              strategy: 'bbi_kdj',
              date: '2026-02-01',
              stocks: [{ code: '000001', name: '', close: 15.5, change_pct: 2.35 }],
              total_stocks: 5000,
              elapsed_seconds: 10.5,
            },
            {
              strategy: 'peak_kdj',
              date: '2026-02-01',
              stocks: [{ code: '000002', name: '', close: 8.88, change_pct: 0.5 }],
              total_stocks: 5000,
              elapsed_seconds: 5.2,
            },
          ],
          date_adjusted: false,
          original_date: null,
          adjusted_date: null,
        }),
      })
    })

    await page.goto('/selection')
    const selector = page.locator('[data-testid="strategy-selector"]')
    await expect(selector).toBeVisible()

    const button = page.locator('[data-testid="run-selection-button"]')
    await button.click()

    // 验证两个策略分组
    await expect(page.locator('[data-testid="result-card-bbi_kdj"]')).toBeVisible({ timeout: 15000 })
    await expect(page.locator('[data-testid="result-card-peak_kdj"]')).toBeVisible()
  })
})

test.describe('Feature #35: 股票信息展示', () => {
  test('股票行包含 6 位代码', async ({ page }) => {
    await page.route('**/api/selection/run', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          results: [
            {
              strategy: 'bbi_kdj',
              date: '2026-02-01',
              stocks: [{ code: '000001', name: '', close: 15.5, change_pct: 2.35 }],
              total_stocks: 5000,
              elapsed_seconds: 10.5,
            },
          ],
          date_adjusted: false,
          original_date: null,
          adjusted_date: null,
        }),
      })
    })

    await page.goto('/selection')
    const selector = page.locator('[data-testid="strategy-selector"]')
    await expect(selector).toBeVisible()

    const button = page.locator('[data-testid="run-selection-button"]')
    await button.click()

    // 验证股票代码
    const codeEl = page.locator('[data-testid="stock-code"]').first()
    await expect(codeEl).toBeVisible({ timeout: 15000 })
    const codeText = await codeEl.textContent()
    expect(codeText).toMatch(/^\d{6}$/)
  })

  test('显示收盘价数字', async ({ page }) => {
    await page.route('**/api/selection/run', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          results: [
            {
              strategy: 'bbi_kdj',
              date: '2026-02-01',
              stocks: [{ code: '000001', name: '', close: 15.5, change_pct: 2.35 }],
              total_stocks: 5000,
              elapsed_seconds: 10.5,
            },
          ],
          date_adjusted: false,
          original_date: null,
          adjusted_date: null,
        }),
      })
    })

    await page.goto('/selection')
    const selector = page.locator('[data-testid="strategy-selector"]')
    await expect(selector).toBeVisible()

    const button = page.locator('[data-testid="run-selection-button"]')
    await button.click()

    // 验证收盘价
    const closeEl = page.locator('[data-testid="stock-close"]').first()
    await expect(closeEl).toBeVisible({ timeout: 15000 })
    const closeText = await closeEl.textContent()
    expect(closeText).toMatch(/\d+\.\d{2}/)
  })

  test('显示涨跌幅百分比', async ({ page }) => {
    await page.route('**/api/selection/run', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          results: [
            {
              strategy: 'bbi_kdj',
              date: '2026-02-01',
              stocks: [{ code: '000001', name: '', close: 15.5, change_pct: 2.35 }],
              total_stocks: 5000,
              elapsed_seconds: 10.5,
            },
          ],
          date_adjusted: false,
          original_date: null,
          adjusted_date: null,
        }),
      })
    })

    await page.goto('/selection')
    const selector = page.locator('[data-testid="strategy-selector"]')
    await expect(selector).toBeVisible()

    const button = page.locator('[data-testid="run-selection-button"]')
    await button.click()

    // 验证涨跌幅
    const changeEl = page.locator('[data-testid="stock-change"]').first()
    await expect(changeEl).toBeVisible({ timeout: 15000 })
    const changeText = await changeEl.textContent()
    expect(changeText).toMatch(/[+-]?\d+\.\d{2}%/)
  })
})

test.describe('Feature #40: 无选股信号提示', () => {
  test('所有策略选出 0 只股票时显示无信号提示', async ({ page }) => {
    await page.route('**/api/selection/run', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          results: [
            {
              strategy: 'bbi_kdj',
              date: '2026-02-01',
              stocks: [],
              total_stocks: 5000,
              elapsed_seconds: 10.5,
            },
            {
              strategy: 'peak_kdj',
              date: '2026-02-01',
              stocks: [],
              total_stocks: 5000,
              elapsed_seconds: 5.2,
            },
          ],
          date_adjusted: false,
          original_date: null,
          adjusted_date: null,
        }),
      })
    })

    await page.goto('/selection')
    const selector = page.locator('[data-testid="strategy-selector"]')
    await expect(selector).toBeVisible({ timeout: 15000 })

    // 等待按钮可用（排除 loading/syncing 状态）
    const button = page.locator('[data-testid="run-selection-button"]')
    await expect(button).toBeEnabled({ timeout: 15000 })
    await button.click()

    // 验证无信号提示
    const noSignal = page.locator('[data-testid="no-signal-message"]')
    await expect(noSignal).toBeVisible({ timeout: 30000 })
    await expect(noSignal).toContainText('今日无选股信号')
  })
})
