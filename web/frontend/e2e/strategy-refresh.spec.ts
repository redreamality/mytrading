// ABOUTME: E2E 测试 - 策略配置 JSON 外部修改后刷新加载 (#133)。
import { test, expect } from '@playwright/test'

/** Mock 策略列表响应。 */
const MOCK_STRATEGIES_V1 = [
  { name: 'bbi_kdj', description: 'BBI+KDJ 策略', enabled: true, params: {} },
]

const MOCK_STRATEGIES_V2 = [
  { name: 'bbi_kdj', description: 'BBI+KDJ 策略（已更新）', enabled: true, params: {} },
  { name: 'new_strategy', description: '新增策略', enabled: true, params: {} },
]

test.describe('Feature #133: JSON 外部修改后刷新加载', () => {
  test('修改策略配置后刷新页面显示最新内容', async ({ page }) => {
    // 第一次访问：Mock 返回旧策略列表
    let requestCount = 0
    await page.route('/api/strategies', (route) => {
      requestCount++
      const strategies = requestCount <= 1 ? MOCK_STRATEGIES_V1 : MOCK_STRATEGIES_V2
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(strategies),
      })
    })

    await page.goto('/strategy-config')
    await page.waitForLoadState('networkidle')

    // 验证第一次加载只有 1 个策略
    await expect(page.getByText('BBI+KDJ 策略')).toBeVisible()

    // 刷新页面（模拟 JSON 被外部修改后刷新）
    await page.reload()
    await page.waitForLoadState('networkidle')

    // 验证刷新后显示更新后的策略
    await expect(page.getByText('新增策略')).toBeVisible()
  })

  test('刷新页面重新请求 API', async ({ page }) => {
    let requestCount = 0
    await page.route('/api/strategies', (route) => {
      requestCount++
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(MOCK_STRATEGIES_V1),
      })
    })

    await page.goto('/strategy-config')
    await page.waitForLoadState('networkidle')
    const firstCount = requestCount

    await page.reload()
    await page.waitForLoadState('networkidle')

    // 刷新后至少多请求了一次
    expect(requestCount).toBeGreaterThan(firstCount)
  })
})
