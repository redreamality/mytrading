// ABOUTME: E2E 测试 - 回测高级参数折叠面板 (#48) 和策略参数临时覆盖 (#54)。
import { test, expect } from '@playwright/test'

test.describe('Feature #48: 高级参数折叠面板', () => {
  test('选择策略后可展开高级参数面板', async ({ page }) => {
    await page.goto('/backtest')

    // 选择 bbi_kdj 策略
    await page.locator('[data-testid="strategy-select"]').click()
    const option = page.locator('.ant-select-item-option').filter({ hasText: 'bbi_kdj' })
    await option.first().click()

    // 验证面板容器可见
    const panel = page.locator('[data-testid="advanced-params-panel"]')
    await expect(panel).toBeVisible()

    // 点击展开折叠面板
    await page.locator('[data-testid="advanced-params-header"]').click()

    // 等待 schema 加载后验证参数控件渲染
    await expect(page.locator('[data-testid="param-j_threshold"]')).toBeVisible({ timeout: 5000 })
  })

  test('默认值与当前策略配置一致', async ({ page }) => {
    await page.goto('/backtest')

    // 选择 bbi_kdj 策略
    await page.locator('[data-testid="strategy-select"]').click()
    await page.locator('.ant-select-item-option').filter({ hasText: 'bbi_kdj' }).first().click()

    // 展开高级参数面板
    await page.locator('[data-testid="advanced-params-header"]').click()
    await expect(page.locator('[data-testid="param-j_threshold"]')).toBeVisible({ timeout: 5000 })

    // 验证 j_threshold 默认值 = -5
    const input = page.locator('[data-testid="param-j_threshold"] input')
    await expect(input).toHaveValue('-5')
  })

  test('未选择策略时不显示面板', async ({ page }) => {
    await page.goto('/backtest')
    const panel = page.locator('[data-testid="advanced-params-panel"]')
    await expect(panel).not.toBeVisible()
  })
})

test.describe('Feature #54: 策略参数临时覆盖', () => {
  test('修改参数后提交请求包含 strategy_params', async ({ page }) => {
    await page.goto('/backtest')

    // 选择策略
    await page.locator('[data-testid="strategy-select"]').click()
    await page.locator('.ant-select-item-option').filter({ hasText: 'bbi_kdj' }).first().click()

    // 选择日期
    await page.locator('[data-testid="start-date"]').click()
    await page.locator('.ant-picker-cell-inner').filter({ hasText: '1' }).first().click()
    await page.locator('[data-testid="end-date"]').click()
    await page.locator('.ant-picker-cell-inner').filter({ hasText: '28' }).first().click()

    // 展开高级参数，修改 j_threshold = -10
    await page.locator('[data-testid="advanced-params-header"]').click()
    await expect(page.locator('[data-testid="param-j_threshold"]')).toBeVisible({ timeout: 5000 })
    const input = page.locator('[data-testid="param-j_threshold"] input')
    await input.fill('-10')

    // 拦截 POST /api/backtest/run
    let capturedRequest: any = null
    await page.route('/api/backtest/run', async route => {
      capturedRequest = JSON.parse(route.request().postData() || '{}')
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ task_id: 'mock-task-id', status: 'pending' }),
      })
    })

    // 点击提交
    await page.locator('[data-testid="run-backtest-btn"]').click()

    // 验证请求 body 包含 strategy_params
    expect(capturedRequest).toBeTruthy()
    expect(capturedRequest.strategy_params).toBeTruthy()
    expect(capturedRequest.strategy_params.j_threshold).toBe(-10)
  })

  test('未修改参数时 strategy_params 为 null', async ({ page }) => {
    await page.goto('/backtest')

    // 选择策略
    await page.locator('[data-testid="strategy-select"]').click()
    await page.locator('.ant-select-item-option').filter({ hasText: 'bbi_kdj' }).first().click()

    // 选择日期
    await page.locator('[data-testid="start-date"]').click()
    await page.locator('.ant-picker-cell-inner').filter({ hasText: '1' }).first().click()
    await page.locator('[data-testid="end-date"]').click()
    await page.locator('.ant-picker-cell-inner').filter({ hasText: '28' }).first().click()

    // 拦截请求
    let capturedRequest: any = null
    await page.route('/api/backtest/run', async route => {
      capturedRequest = JSON.parse(route.request().postData() || '{}')
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ task_id: 'mock-task-id', status: 'pending' }),
      })
    })

    // 直接提交（不修改高级参数）
    await page.locator('[data-testid="run-backtest-btn"]').click()

    expect(capturedRequest).toBeTruthy()
    expect(capturedRequest.strategy_params).toBeNull()
  })
})
