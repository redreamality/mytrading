// ABOUTME: E2E 测试 - localStorage 持久化 task_id，刷新后恢复 SSE 连接 (#130)。
import { test, expect } from '@playwright/test'

/** Mock 策略列表响应。 */
const MOCK_STRATEGIES = [
  { name: 'bbi_kdj', description: 'BBI+KDJ 策略', enabled: true, params: {} },
]

test.describe('Feature #130: 刷新后恢复 SSE 连接', () => {
  test('页面刷新后自动恢复 SSE 连接并显示进度', async ({ page }) => {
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

    // Mock SSE 返回 running 状态
    await page.route('/api/backtest/status/persist-refresh-task', (route) =>
      route.fulfill({
        status: 200,
        headers: { 'content-type': 'text/event-stream' },
        body: 'event: status\ndata: {"status":"running","elapsed_seconds":5.0,"progress":"回测运行中...","error":null,"result_id":null}\n\n',
      }),
    )

    // 先手动设置 localStorage，模拟之前提交过回测
    await page.goto('/backtest')
    await page.evaluate(() => {
      localStorage.setItem('backtest_task_id', 'persist-refresh-task')
    })

    // 刷新页面
    await page.reload()
    await expect(page.locator('[data-testid="backtest-page"]')).toBeVisible()

    // 验证刷新后自动恢复：spinner 和计时器应该可见
    await expect(page.locator('[data-testid="backtest-spinner"]')).toBeVisible({ timeout: 5000 })
  })

  test('刷新后恢复的 SSE 完成时清除 localStorage', async ({ page }) => {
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

    // Mock SSE 返回 completed
    await page.route('/api/backtest/status/persist-complete-task', (route) =>
      route.fulfill({
        status: 200,
        headers: { 'content-type': 'text/event-stream' },
        body: 'event: status\ndata: {"status":"completed","elapsed_seconds":10.0,"progress":"回测完成","error":null,"result_id":"bbi_kdj_2024-01-01_2024-06-30"}\n\n',
      }),
    )

    // 设置 localStorage 模拟之前有进行中的任务
    await page.goto('/backtest')
    await page.evaluate(() => {
      localStorage.setItem('backtest_task_id', 'persist-complete-task')
    })

    // 刷新页面触发恢复
    await page.reload()
    await expect(page.locator('[data-testid="backtest-page"]')).toBeVisible()

    // 等待 SSE completed 处理
    await page.waitForTimeout(1500)

    // 验证 localStorage 已清除
    const savedTaskId = await page.evaluate(() => localStorage.getItem('backtest_task_id'))
    expect(savedTaskId).toBeNull()
  })
})
