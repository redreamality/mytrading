// ABOUTME: E2E 测试 - 回测页面核心功能，包括策略下拉框 (#44)、日期范围 (#45)、
// 参数默认值 (#46)、参数校验 (#47) 和数据同步禁用 (#55)。
import { test, expect, type Page } from '@playwright/test'

/** 辅助函数：通过键盘输入日期（避免 DatePicker 日历面板交互不稳定） */
async function fillDatePicker(page: Page, testId: string, dateStr: string) {
  const picker = page.locator(`[data-testid="${testId}"]`)
  await picker.locator('input').click()
  await picker.locator('input').fill(dateStr)
  await picker.locator('input').press('Enter')
}

test.describe('Feature #44: 回测页面策略单选下拉框', () => {
  test('策略下拉框包含所有启用的策略', async ({ page, request }) => {
    const apiResp = await request.get('/api/strategies')
    const strategies = await apiResp.json()
    const enabledStrategies = strategies.filter((s: any) => s.enabled)

    await page.goto('/backtest')
    const select = page.locator('[data-testid="strategy-select"]')
    await expect(select).toBeVisible()

    // 点击展开下拉框
    await select.click()

    // 验证每个启用策略都在选项中
    for (const s of enabledStrategies) {
      const option = page.locator(`.ant-select-item-option`).filter({ hasText: s.name })
      await expect(option.first()).toBeVisible()
    }
  })

  test('只能单选一个策略', async ({ page }) => {
    await page.goto('/backtest')
    const select = page.locator('[data-testid="strategy-select"]')

    // 选择第一个策略
    await select.click()
    const firstOption = page.locator('.ant-select-item-option').first()
    await firstOption.click()

    // 选择第二个策略
    await select.click()
    const secondOption = page.locator('.ant-select-item-option').nth(1)
    await secondOption.click()

    // 验证只有一个被选中（Select 组件只显示一个值）
    const selectedValues = page.locator('[data-testid="strategy-select"] .ant-select-selection-item')
    await expect(selectedValues).toHaveCount(1)
  })
})

test.describe('Feature #45: 回测日期范围选择器', () => {
  test('开始日期和结束日期选择器可见', async ({ page }) => {
    await page.goto('/backtest')
    await expect(page.locator('[data-testid="start-date"]')).toBeVisible()
    await expect(page.locator('[data-testid="end-date"]')).toBeVisible()
  })
})

test.describe('Feature #46: 回测参数表单默认值', () => {
  test('初始资金默认 100000', async ({ page }) => {
    await page.goto('/backtest')
    const input = page.locator('[data-testid="initial-capital-input"] input')
    await expect(input).toHaveValue('100000')
  })

  test('最大持仓数默认 5', async ({ page }) => {
    await page.goto('/backtest')
    const input = page.locator('[data-testid="max-positions-input"] input')
    await expect(input).toHaveValue('5')
  })

  test('仓位比例默认 0.2', async ({ page }) => {
    await page.goto('/backtest')
    const input = page.locator('[data-testid="position-size-input"] input')
    await expect(input).toHaveValue('0.2')
  })

  test('持仓天数默认 5', async ({ page }) => {
    await page.goto('/backtest')
    const input = page.locator('[data-testid="holding-days-input"] input')
    await expect(input).toHaveValue('5')
  })
})

test.describe('Feature #47: 回测参数校验', () => {
  test('初始资金为 0 时点击提交显示错误', async ({ page }) => {
    await page.goto('/backtest')

    // 清空并输入 0
    const input = page.locator('[data-testid="initial-capital-input"] input')
    await input.fill('0')

    // 选择策略和日期以使按钮可用
    await page.locator('[data-testid="strategy-select"]').click()
    await page.locator('.ant-select-item-option').first().click()
    await fillDatePicker(page, 'start-date', '2025-01-01')
    await fillDatePicker(page, 'end-date', '2025-01-28')

    // 点击提交
    await page.locator('[data-testid="run-backtest-btn"]').click()

    // 验证错误提示可见
    await expect(page.locator('[data-testid="form-error-initial-capital"]')).toBeVisible()
  })

  test('合法参数不显示错误', async ({ page }) => {
    await page.goto('/backtest')
    // 默认参数都是合法的，不应显示错误
    await expect(page.locator('[data-testid="form-error-initial-capital"]')).not.toBeVisible()
    await expect(page.locator('[data-testid="form-error-position-size"]')).not.toBeVisible()
    await expect(page.locator('[data-testid="form-error-holding-days"]')).not.toBeVisible()
  })
})

test.describe('Feature #55: 数据同步期间回测按钮禁用', () => {
  test('同步中按钮禁用并显示提示', async ({ page }) => {
    await page.route('/api/data/sync-status', route =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ is_syncing: true, message: '数据同步中' }),
      }),
    )
    await page.goto('/backtest')
    await expect(page.locator('[data-testid="run-backtest-btn"]')).toBeDisabled()
    await expect(page.locator('[data-testid="sync-disabled-tip"]')).toBeVisible()
  })

  test('未同步时按钮在选择策略和日期后可用', async ({ page }) => {
    await page.goto('/backtest')

    // 选择策略
    await page.locator('[data-testid="strategy-select"]').click()
    await page.locator('.ant-select-item-option').first().click()

    // 选择日期
    await fillDatePicker(page, 'start-date', '2025-01-01')
    await fillDatePicker(page, 'end-date', '2025-01-28')

    // 按钮应可点击
    await expect(page.locator('[data-testid="run-backtest-btn"]')).toBeEnabled()
  })
})
