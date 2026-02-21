// ABOUTME: E2E 测试 - 回测边缘情况 (#128, #129, #130, #131)。
import { test, expect } from '@playwright/test'

/** Mock 策略列表响应。 */
const MOCK_STRATEGIES = [
  { name: 'bbi_kdj', description: 'BBI+KDJ 策略', enabled: true, params: {} },
]

/** Mock 历史列表响应。 */
const MOCK_HISTORY = {
  records: [
    {
      result_id: 'bbi_kdj_2024-01-01_2024-06-30',
      strategy: 'bbi_kdj',
      start_date: '2024-01-01',
      end_date: '2024-06-30',
      total_return: 0.15,
      max_drawdown: 0.12,
      generated_at: '2024-07-01T12:00:00',
      is_corrupted: false,
    },
  ],
  total: 1,
}

test.describe('Feature #128: 无交易数据返回错误', () => {
  test('POST /api/backtest/run 返回 422 时前端显示错误', async ({ page }) => {
    // Mock 策略列表
    await page.route('/api/strategies', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(MOCK_STRATEGIES),
      }),
    )
    // Mock 同步状态
    await page.route('/api/data/sync/status', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ is_syncing: false }),
      }),
    )
    // Mock 历史列表
    await page.route('/api/backtest/history*', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ records: [], total: 0 }),
      }),
    )
    // Mock 提交回测返回 422
    await page.route('/api/backtest/run', (route) =>
      route.fulfill({
        status: 422,
        contentType: 'application/json',
        body: JSON.stringify({
          code: 'VALIDATION_ERROR',
          message: '所选日期范围内无可用交易数据',
          detail: '请先同步数据',
        }),
      }),
    )

    await page.goto('/backtest')
    await expect(page.locator('[data-testid="backtest-page"]')).toBeVisible()

    // 选择策略
    await page.locator('[data-testid="strategy-select"]').click()
    await page.getByText('bbi_kdj - BBI+KDJ 策略').click()

    // 选择日期
    const startDate = page.locator('[data-testid="start-date"] input')
    await startDate.click()
    await startDate.fill('2024-01-01')
    await page.keyboard.press('Enter')

    const endDate = page.locator('[data-testid="end-date"] input')
    await endDate.click()
    await endDate.fill('2024-06-30')
    await page.keyboard.press('Enter')

    // 点击提交
    await page.locator('[data-testid="run-backtest-btn"]').click()

    // 验证错误提示出现
    await expect(page.getByText('所选日期范围内无可用交易数据')).toBeVisible()
  })
})

test.describe('Feature #129: SSE failed 中文错误信息', () => {
  test('回测失败时显示中文错误描述', async ({ page }) => {
    // Mock 策略列表
    await page.route('/api/strategies', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(MOCK_STRATEGIES),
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

    // Mock 提交成功
    await page.route('/api/backtest/run', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ task_id: 'test-task-id', status: 'pending' }),
      }),
    )

    // Mock SSE 返回 failed 状态
    await page.route('/api/backtest/status/test-task-id', (route) =>
      route.fulfill({
        status: 200,
        headers: { 'content-type': 'text/event-stream' },
        body: 'event: status\ndata: {"status":"failed","elapsed_seconds":1.5,"progress":"回测失败","error":"无可用 K 线数据，请先同步数据","result_id":null}\n\n',
      }),
    )

    await page.goto('/backtest')
    await expect(page.locator('[data-testid="backtest-page"]')).toBeVisible()

    // 选择策略
    await page.locator('[data-testid="strategy-select"]').click()
    await page.getByText('bbi_kdj - BBI+KDJ 策略').click()

    // 选择日期
    const startDate = page.locator('[data-testid="start-date"] input')
    await startDate.click()
    await startDate.fill('2024-01-01')
    await page.keyboard.press('Enter')

    const endDate = page.locator('[data-testid="end-date"] input')
    await endDate.click()
    await endDate.fill('2024-06-30')
    await page.keyboard.press('Enter')

    // 点击提交
    await page.locator('[data-testid="run-backtest-btn"]').click()

    // 验证中文错误信息（页面可能同时在 Alert 和 Notification 中显示，用 first() 避免 strict mode）
    await expect(page.getByText('无可用 K 线数据，请先同步数据').first()).toBeVisible({ timeout: 5000 })
  })
})

test.describe('Feature #130: localStorage 持久化', () => {
  test('task_id 写入 localStorage', async ({ page }) => {
    // Mock 基础 API
    await page.route('/api/strategies', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(MOCK_STRATEGIES),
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
    // Mock 提交成功
    await page.route('/api/backtest/run', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ task_id: 'persist-task-id', status: 'pending' }),
      }),
    )
    // Mock SSE 持续运行
    await page.route('/api/backtest/status/persist-task-id', (route) =>
      route.fulfill({
        status: 200,
        headers: { 'content-type': 'text/event-stream' },
        body: 'event: status\ndata: {"status":"running","elapsed_seconds":1.0,"progress":"运行中...","error":null,"result_id":null}\n\n',
      }),
    )

    await page.goto('/backtest')
    await expect(page.locator('[data-testid="backtest-page"]')).toBeVisible()

    // 选择策略
    await page.locator('[data-testid="strategy-select"]').click()
    await page.getByText('bbi_kdj - BBI+KDJ 策略').click()

    // 选择日期
    const startDate = page.locator('[data-testid="start-date"] input')
    await startDate.click()
    await startDate.fill('2024-01-01')
    await page.keyboard.press('Enter')

    const endDate = page.locator('[data-testid="end-date"] input')
    await endDate.click()
    await endDate.fill('2024-06-30')
    await page.keyboard.press('Enter')

    // 点击提交
    await page.locator('[data-testid="run-backtest-btn"]').click()

    // 验证 localStorage 中保存了 task_id
    await page.waitForTimeout(500)
    const savedTaskId = await page.evaluate(() => localStorage.getItem('backtest_task_id'))
    expect(savedTaskId).toBe('persist-task-id')
  })

  test('回测完成后 localStorage 清除', async ({ page }) => {
    // Mock 基础 API
    await page.route('/api/strategies', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(MOCK_STRATEGIES),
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
    // Mock 提交成功
    await page.route('/api/backtest/run', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ task_id: 'clear-task-id', status: 'pending' }),
      }),
    )
    // Mock SSE 返回 completed
    await page.route('/api/backtest/status/clear-task-id', (route) =>
      route.fulfill({
        status: 200,
        headers: { 'content-type': 'text/event-stream' },
        body: 'event: status\ndata: {"status":"completed","elapsed_seconds":2.0,"progress":"回测完成","error":null,"result_id":"bbi_kdj_2024-01-01_2024-06-30"}\n\n',
      }),
    )

    await page.goto('/backtest')
    await expect(page.locator('[data-testid="backtest-page"]')).toBeVisible()

    // 选择策略
    await page.locator('[data-testid="strategy-select"]').click()
    await page.getByText('bbi_kdj - BBI+KDJ 策略').click()

    // 选择日期
    const startDate = page.locator('[data-testid="start-date"] input')
    await startDate.click()
    await startDate.fill('2024-01-01')
    await page.keyboard.press('Enter')

    const endDate = page.locator('[data-testid="end-date"] input')
    await endDate.click()
    await endDate.fill('2024-06-30')
    await page.keyboard.press('Enter')

    // 点击提交
    await page.locator('[data-testid="run-backtest-btn"]').click()

    // 等待 SSE 处理完成
    await page.waitForTimeout(1000)

    // 验证 localStorage 已清除
    const savedTaskId = await page.evaluate(() => localStorage.getItem('backtest_task_id'))
    expect(savedTaskId).toBeNull()
  })
})

test.describe('Feature #131: 历史列表详情跳转', () => {
  test('点击详情按钮跳转到结果页', async ({ page }) => {
    // Mock 历史列表
    await page.route('/api/backtest/history*', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(MOCK_HISTORY),
      }),
    )
    await page.route('/api/strategies', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(MOCK_STRATEGIES),
      }),
    )
    await page.route('/api/data/sync/status', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ is_syncing: false }),
      }),
    )

    await page.goto('/backtest')
    await expect(page.locator('[data-testid="backtest-page"]')).toBeVisible()

    // 等待历史列表加载
    await expect(page.locator('[data-testid="backtest-history-list"]')).toBeVisible()

    // 点击详情按钮
    const viewBtn = page.locator('[data-testid="view-result-bbi_kdj_2024-01-01_2024-06-30"]')
    await expect(viewBtn).toBeVisible()
    await viewBtn.click()

    // 验证 URL 跳转到结果页
    await page.waitForURL(/\/backtest\/result\/bbi_kdj_2024-01-01_2024-06-30/)
    expect(page.url()).toContain('/backtest/result/bbi_kdj_2024-01-01_2024-06-30')
  })
})
