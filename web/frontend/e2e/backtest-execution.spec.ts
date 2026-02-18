// ABOUTME: E2E 测试 - 回测执行期间 spinner、计时器和按钮禁用状态 (#51)。
import { test, expect } from '@playwright/test'

test.describe('Feature #51: 回测执行 spinner + 计时器', () => {
  test('提交后显示 spinner', async ({ page }) => {
    await page.goto('/backtest')

    // Mock 回测 API 返回 pending 但不返回 SSE completed（模拟慢速）
    await page.route('/api/backtest/run', route =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ task_id: 'mock-slow-task', status: 'pending' }),
      }),
    )

    // Mock SSE 端点，保持 running 状态
    await page.route('/api/backtest/status/mock-slow-task', route =>
      route.fulfill({
        status: 200,
        contentType: 'text/event-stream',
        body: 'event: status\ndata: {"status":"running","elapsed_seconds":1.0,"progress":"回测运行中...","result":null,"error":null,"result_id":null}\n\n',
      }),
    )

    // 选择策略和日期
    await page.locator('[data-testid="strategy-select"]').click()
    await page.locator('.ant-select-item-option').first().click()
    await page.locator('[data-testid="start-date"]').click()
    await page.locator('.ant-picker-cell-inner').filter({ hasText: '1' }).first().click()
    await page.locator('[data-testid="end-date"]').click()
    await page.locator('.ant-picker-cell-inner').filter({ hasText: '28' }).first().click()

    // 点击提交
    await page.locator('[data-testid="run-backtest-btn"]').click()

    // 验证 spinner 可见
    await expect(page.locator('[data-testid="backtest-spinner"]')).toBeVisible({ timeout: 5000 })
  })

  test('计时器秒数递增', async ({ page }) => {
    await page.goto('/backtest')

    await page.route('/api/backtest/run', route =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ task_id: 'mock-timer-task', status: 'pending' }),
      }),
    )

    await page.route('/api/backtest/status/mock-timer-task', route =>
      route.fulfill({
        status: 200,
        contentType: 'text/event-stream',
        body: 'event: status\ndata: {"status":"running","elapsed_seconds":0,"progress":"回测运行中...","result":null,"error":null,"result_id":null}\n\n',
      }),
    )

    // 选择策略和日期
    await page.locator('[data-testid="strategy-select"]').click()
    await page.locator('.ant-select-item-option').first().click()
    await page.locator('[data-testid="start-date"]').click()
    await page.locator('.ant-picker-cell-inner').filter({ hasText: '1' }).first().click()
    await page.locator('[data-testid="end-date"]').click()
    await page.locator('.ant-picker-cell-inner').filter({ hasText: '28' }).first().click()

    // 点击提交
    await page.locator('[data-testid="run-backtest-btn"]').click()

    // 验证计时器从 00:00 开始
    const timer = page.locator('[data-testid="backtest-timer"]')
    await expect(timer).toBeVisible({ timeout: 5000 })
    await expect(timer).toContainText('00:0')

    // 等待 2 秒，验证计时器递增
    await page.waitForTimeout(2500)
    const text = await timer.textContent()
    // 计时器应不再是 00:00
    expect(text).not.toBe('00:00')
  })

  test('执行期间按钮禁用', async ({ page }) => {
    await page.goto('/backtest')

    await page.route('/api/backtest/run', route =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ task_id: 'mock-disabled-task', status: 'pending' }),
      }),
    )

    await page.route('/api/backtest/status/mock-disabled-task', route =>
      route.fulfill({
        status: 200,
        contentType: 'text/event-stream',
        body: 'event: status\ndata: {"status":"running","elapsed_seconds":0,"progress":"回测运行中...","result":null,"error":null,"result_id":null}\n\n',
      }),
    )

    // 选择策略和日期
    await page.locator('[data-testid="strategy-select"]').click()
    await page.locator('.ant-select-item-option').first().click()
    await page.locator('[data-testid="start-date"]').click()
    await page.locator('.ant-picker-cell-inner').filter({ hasText: '1' }).first().click()
    await page.locator('[data-testid="end-date"]').click()
    await page.locator('.ant-picker-cell-inner').filter({ hasText: '28' }).first().click()

    // 提交
    await page.locator('[data-testid="run-backtest-btn"]').click()

    // 按钮应被禁用
    await expect(page.locator('[data-testid="run-backtest-btn"]')).toBeDisabled()
  })
})
