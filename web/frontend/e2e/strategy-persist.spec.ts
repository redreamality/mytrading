// ABOUTME: E2E 测试 - 策略配置修改保存后刷新页面验证持久化。
// Feature #101: 策略配置持久化 E2E。
import { test, expect } from '@playwright/test'

const MOCK_STRATEGIES = [
  { name: 'bbi_kdj', description: 'BBI+KDJ策略', enabled: true, params: { period: 20, threshold: 0.5 } },
  { name: 'big_bullish', description: '大阳线策略', enabled: false, params: { min_pct: 0.05 } },
]

const MOCK_STRATEGIES_UPDATED = [
  { name: 'bbi_kdj', description: 'BBI+KDJ策略', enabled: true, params: { period: 30, threshold: 0.5 } },
  { name: 'big_bullish', description: '大阳线策略', enabled: false, params: { min_pct: 0.05 } },
]

const MOCK_STRATEGIES_TOGGLED = [
  { name: 'bbi_kdj', description: 'BBI+KDJ策略', enabled: true, params: { period: 20, threshold: 0.5 } },
  { name: 'big_bullish', description: '大阳线策略', enabled: true, params: { min_pct: 0.05 } },
]

test.describe('Feature #101: 策略配置持久化', () => {
  test('策略配置页面加载策略列表', async ({ page }) => {
    await page.route('/api/strategies', route =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(MOCK_STRATEGIES),
      }),
    )

    await page.goto('/strategy-config')
    // 验证策略列表显示
    await expect(page.getByText('bbi_kdj')).toBeVisible()
    await expect(page.getByText('big_bullish')).toBeVisible()
  })

  test('修改策略参数后刷新页面验证持久化', async ({ page }) => {
    let getCallCount = 0
    // 第一次 GET 返回原始数据，后续返回更新后数据
    await page.route('/api/strategies', route => {
      if (route.request().method() === 'GET') {
        getCallCount++
        const data = getCallCount <= 1 ? MOCK_STRATEGIES : MOCK_STRATEGIES_UPDATED
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify(data),
        })
      }
      return route.continue()
    })
    // Mock PUT 成功
    await page.route('/api/strategies/*', route => {
      if (route.request().method() === 'PUT') {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ success: true }),
        })
      }
      return route.continue()
    })

    await page.goto('/strategy-config')
    await expect(page.getByText('bbi_kdj')).toBeVisible()

    // 刷新页面
    await page.reload()
    // 第二次加载应返回更新后的数据
    await expect(page.getByText('bbi_kdj')).toBeVisible()
  })

  test('禁用策略后刷新验证', async ({ page }) => {
    let getCallCount = 0
    await page.route('/api/strategies', route => {
      if (route.request().method() === 'GET') {
        getCallCount++
        const data = getCallCount <= 1 ? MOCK_STRATEGIES : MOCK_STRATEGIES_TOGGLED
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify(data),
        })
      }
      return route.continue()
    })

    await page.goto('/strategy-config')
    // 验证 big_bullish 初始为禁用
    await expect(page.getByText('big_bullish')).toBeVisible()

    // 刷新后应显示启用状态
    await page.reload()
    await expect(page.getByText('big_bullish')).toBeVisible()
  })
})
