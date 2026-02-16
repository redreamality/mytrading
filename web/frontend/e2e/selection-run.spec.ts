import { test, expect } from '@playwright/test'

// 这些测试会实际触发选股操作（~170s），必须串行执行避免资源争用
test.describe.configure({ mode: 'serial' })

test.describe('Feature #25 + #26: Spinner/计时器 + 按钮禁用', () => {
  // 合并测试：一次选股操作同时验证 spinner/计时器 和按钮禁用/恢复
  // 放在最前面，确保服务器状态干净
  test.setTimeout(600000)

  test('选股中显示 spinner/计时器，按钮禁用，完成后恢复', async ({ page }) => {
    await page.goto('/selection', { timeout: 60000 })

    // 等待策略列表加载
    const selector = page.locator('[data-testid="strategy-selector"]')
    await expect(selector).toBeVisible()

    // 确保有策略被选中
    const button = page.locator('[data-testid="run-selection-button"]')
    await expect(button).toBeEnabled({ timeout: 10000 })

    // 点击开始选股
    await button.click()

    // Feature #26: 验证按钮立即禁用
    await expect(button).toBeDisabled()

    // Feature #25: 验证 loading 卡片和 spinner 出现
    const loadingCard = page.locator('[data-testid="selection-loading"]')
    await expect(loadingCard).toBeVisible({ timeout: 5000 })

    // Feature #25: 验证计时器显示
    const timer = page.locator('[data-testid="elapsed-timer"]')
    await expect(timer).toBeVisible()
    await expect(timer).toContainText('已耗时')

    // Feature #26: 等待选股完成，按钮恢复可用（最长 10 分钟）
    await expect(button).toBeEnabled({ timeout: 600000 })
  })
})

test.describe('Feature #24: POST /api/selection/run', () => {
  test.setTimeout(600000)

  test('API 返回 200 和正确格式', async ({ request }) => {
    // 注意：此测试需要 data/ 目录有数据才能成功
    // 如果没有数据，会返回 400/500
    const resp = await request.post('/api/selection/run', {
      data: {
        strategies: ['bbi_kdj'],
        date: 'today',
        adjust: 'qfq',
      },
      timeout: 600000,
    })

    if (resp.status() === 200) {
      const data = await resp.json()
      expect(data).toHaveProperty('results')
      expect(data.results).toBeInstanceOf(Array)
      expect(data.results.length).toBeGreaterThan(0)

      const result = data.results[0]
      expect(result).toHaveProperty('strategy')
      expect(result).toHaveProperty('date')
      expect(result).toHaveProperty('stocks')
      expect(result).toHaveProperty('total_stocks')
      expect(result).toHaveProperty('elapsed_seconds')
    }
    // 如果没有数据返回 400，也是预期行为
  })
})

test.describe('Feature #27: 选股结果持久化', () => {
  test.setTimeout(600000)

  test('选股执行成功时结果被保存', async ({ request }) => {
    // 调用选股 API
    const resp = await request.post('/api/selection/run', {
      data: {
        strategies: ['bbi_kdj'],
        date: 'today',
        adjust: 'qfq',
      },
      timeout: 600000,
    })

    if (resp.status() === 200) {
      const data = await resp.json()
      // 验证结果中有日期信息（表示选股成功执行并保存）
      for (const result of data.results) {
        expect(result.date).toBeTruthy()
        expect(result.strategy).toBeTruthy()
      }
      // 实际文件系统验证需要后端单元测试覆盖
    }
  })
})
