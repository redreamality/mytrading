import { test, expect } from '@playwright/test'

/**
 * Feature #28: 90 天自动清理
 *
 * 后端逻辑已有充分单元测试（test_selection.py），E2E 只需 API 级验证。
 */

test.describe('Feature #28: 90 天自动清理', () => {
  // 真实 API 调用需要较长超时
  test.setTimeout(600000)

  test('历史记录中无超过 90 天的记录', async ({ request }) => {
    const response = await request.get('/api/selection/history')
    expect(response.status()).toBe(200)

    const data = await response.json()

    // 如果有历史记录，验证每条记录日期都在 90 天内
    if (Array.isArray(data) && data.length > 0) {
      const now = new Date()
      const ninetyDaysAgo = new Date(now.getTime() - 90 * 24 * 60 * 60 * 1000)

      for (const item of data) {
        if (item.date) {
          const recordDate = new Date(item.date)
          expect(recordDate.getTime()).toBeGreaterThanOrEqual(ninetyDaysAgo.getTime())
        }
      }
    }
    // 无历史记录也算通过（清理后可能为空）
  })

  test('选股 API 正常工作（清理不影响 API）', async ({ request }) => {
    // 验证选股相关 API endpoint 可访问
    const strategiesResp = await request.get('/api/selection/strategies')
    expect(strategiesResp.status()).toBe(200)

    const strategies = await strategiesResp.json()
    expect(Array.isArray(strategies)).toBe(true)
  })
})
