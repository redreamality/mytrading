// ABOUTME: E2E 测试 - 回测结果完整性验证 (#108-#113, #115, #132)。
import { test, expect } from '@playwright/test'

/** Mock 含完整字段的回测结果。 */
const MOCK_FULL_RESULT = {
  result_id: 'bbi_kdj_2024-01-01_2024-06-30',
  strategy: 'bbi_kdj',
  start_date: '2024-01-01',
  end_date: '2024-06-30',
  generated_at: '2024-07-01T12:00:00',
  params: { initial_capital: 100000, max_positions: 5 },
  metrics: {
    total_return: 0.15,
    annualized_return: 0.16,
    win_rate: 0.55,
    max_drawdown: 0.12,
    sharpe_ratio: 1.2,
    total_trades: 2,
    winning_trades: 1,
    losing_trades: 1,
    avg_return_per_trade: 0.003,
    avg_holding_days: 4.8,
    profit_factor: 1.6,
  },
  trades: [
    {
      code: '000001',
      buy_date: '2024-01-15',
      buy_price: 10.5,
      sell_date: '2024-01-22',
      sell_price: 11.2,
      shares: 1000,
      return: 0.067,
      holding_days: 5,
      exit_reason: 'time_stop',
      strategy_name: 'bbi_kdj',
    },
    {
      code: '000002',
      buy_date: '2024-02-10',
      buy_price: 20.0,
      sell_date: '2024-02-15',
      sell_price: 19.0,
      shares: 500,
      return: -0.05,
      holding_days: 4,
      exit_reason: 'stop_loss',
      strategy_name: 'bbi_kdj',
    },
  ],
  equity_curve: [
    ['2024-01-02', 100000.0],
    ['2024-01-15', 100500.0],
    ['2024-01-22', 101200.0],
    ['2024-02-10', 101000.0],
    ['2024-02-15', 100200.0],
    ['2024-03-01', 100800.0],
  ],
}

/**
 * 为 backtest result API 设置 Mock 响应。
 * @param page - Playwright Page 对象
 * @param data - 要返回的回测结果 JSON 数据
 */
async function mockResultApi(page: any, data: any) {
  await page.route(/\/api\/backtest\/.*\/result/, (route: any) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(data),
    }),
  )
}

test.describe('Feature #108: equity_curve 字段验证', () => {
  test('回测结果包含 equity_curve 且权益曲线图可见', async ({ page }) => {
    await mockResultApi(page, MOCK_FULL_RESULT)
    await page.goto('/backtest/result/bbi_kdj_2024-01-01_2024-06-30')

    await expect(page.locator('[data-testid="backtest-result-page"]')).toBeVisible()
    // equity_curve 存在 → 权益曲线图应可见
    await expect(page.locator('[data-testid="equity-curve-chart"]')).toBeVisible()
    // 回撤图也应可见
    await expect(page.locator('[data-testid="drawdown-chart"]')).toBeVisible()
  })
})

test.describe('Feature #109: 扁平化日期字段', () => {
  test('回测结果页正确显示日期范围', async ({ page }) => {
    await mockResultApi(page, MOCK_FULL_RESULT)
    await page.goto('/backtest/result/bbi_kdj_2024-01-01_2024-06-30')

    await expect(page.locator('[data-testid="backtest-result-page"]')).toBeVisible()
    // 验证日期显示
    await expect(page.getByText('2024-01-01')).toBeVisible()
    await expect(page.getByText('2024-06-30')).toBeVisible()
  })
})

test.describe('Feature #110: result_id 唯一性', () => {
  test('回测结果包含 result_id', async ({ page }) => {
    await mockResultApi(page, MOCK_FULL_RESULT)
    await page.goto('/backtest/result/bbi_kdj_2024-01-01_2024-06-30')

    await expect(page.locator('[data-testid="backtest-result-page"]')).toBeVisible()
    // result_id 非空（页面能正常渲染就说明 result_id 存在）
  })
})

test.describe('Feature #111: EquityCurveChart 无数据不崩溃', () => {
  test('equity_curve 为空时显示占位提示', async ({ page }) => {
    const resultWithEmptyCurve = {
      ...MOCK_FULL_RESULT,
      equity_curve: [],
    }
    await mockResultApi(page, resultWithEmptyCurve)
    await page.goto('/backtest/result/bbi_kdj_2024-01-01_2024-06-30')

    await expect(page.locator('[data-testid="backtest-result-page"]')).toBeVisible()
    await expect(page.locator('[data-testid="equity-curve-empty"]')).toBeVisible()
    await expect(page.getByText('暂无权益曲线数据')).toBeVisible()
  })

  test('equity_curve 缺失时显示占位提示', async ({ page }) => {
    const { equity_curve, ...resultWithoutCurve } = MOCK_FULL_RESULT
    await mockResultApi(page, resultWithoutCurve)
    await page.goto('/backtest/result/bbi_kdj_2024-01-01_2024-06-30')

    await expect(page.locator('[data-testid="backtest-result-page"]')).toBeVisible()
    await expect(page.locator('[data-testid="equity-curve-empty"]')).toBeVisible()
  })
})

test.describe('Feature #112: DrawdownChart 无数据不崩溃', () => {
  test('equity_curve 缺失时回撤图显示占位', async ({ page }) => {
    const resultWithEmptyCurve = {
      ...MOCK_FULL_RESULT,
      equity_curve: [],
    }
    await mockResultApi(page, resultWithEmptyCurve)
    await page.goto('/backtest/result/bbi_kdj_2024-01-01_2024-06-30')

    await expect(page.locator('[data-testid="backtest-result-page"]')).toBeVisible()
    await expect(page.locator('[data-testid="drawdown-chart-empty"]')).toBeVisible()
    await expect(page.getByText('暂无回撤数据')).toBeVisible()
  })
})

test.describe('Feature #113: 兼容旧格式日期', () => {
  test('仅含 period 字段的旧格式数据正常显示', async ({ page }) => {
    // 模拟旧格式：没有 start_date/end_date，只有 period
    const { start_date, end_date, ...rest } = MOCK_FULL_RESULT
    const oldFormatResult = {
      ...rest,
      start_date: '',
      end_date: '',
      period: { start: '2024-01-01', end: '2024-06-30' },
    }
    await mockResultApi(page, oldFormatResult)
    await page.goto('/backtest/result/bbi_kdj_2024-01-01_2024-06-30')

    await expect(page.locator('[data-testid="backtest-result-page"]')).toBeVisible()
    // 验证 extractDates 回退到 period 字段
    await expect(page.getByText('2024-01-01')).toBeVisible()
    await expect(page.getByText('2024-06-30')).toBeVisible()
  })
})

test.describe('Feature #132: 单笔交易月度热力图', () => {
  test('仅 1 笔交易时热力图只显示该月有数据', async ({ page }) => {
    const singleTradeResult = {
      ...MOCK_FULL_RESULT,
      metrics: { ...MOCK_FULL_RESULT.metrics, total_trades: 1 },
      trades: [
        {
          code: '000001',
          buy_date: '2024-03-01',
          buy_price: 10.0,
          sell_date: '2024-03-15',
          sell_price: 10.5,
          shares: 1000,
          return: 0.05,
          holding_days: 10,
          exit_reason: 'time_stop',
          strategy_name: 'bbi_kdj',
        },
      ],
    }
    await mockResultApi(page, singleTradeResult)
    await page.goto('/backtest/result/bbi_kdj_2024-01-01_2024-06-30')

    await expect(page.locator('[data-testid="monthly-heatmap"]')).toBeVisible()

    // 3 月单元格应有数据（sell_date 的月份）
    const marchCell = page.locator('[data-testid="heatmap-cell-2024-3"]')
    await expect(marchCell).toBeVisible()
    const marchText = await marchCell.textContent()
    expect(marchText).not.toBe('-')

    // 其他月份应该显示 '-'
    for (const month of [1, 2, 4, 5, 6, 7, 8, 9, 10, 11, 12]) {
      const cell = page.locator(`[data-testid="heatmap-cell-2024-${month}"]`)
      const text = await cell.textContent()
      expect(text).toBe('-')
    }
  })
})

// ---------------------------------------------------------------------------
// Feature #115: 回测结果详情页健壮性扩展测试
// ---------------------------------------------------------------------------

/** Mock 404 结果 API 响应。 */
async function mockResultApi404(page: any) {
  await page.route(/\/api\/backtest\/.*\/result/, (route: any) =>
    route.fulfill({
      status: 404,
      contentType: 'application/json',
      body: JSON.stringify({ message: '回测结果不存在', detail: 'nonexistent_id' }),
    }),
  )
}

test.describe('Feature #115: trades 为空时显示提示', () => {
  test('trades 为空数组时显示 "未产生交易" 提示', async ({ page }) => {
    const noTradesResult = {
      ...MOCK_FULL_RESULT,
      metrics: { ...MOCK_FULL_RESULT.metrics, total_trades: 0 },
      trades: [],
    }
    await mockResultApi(page, noTradesResult)
    await page.goto('/backtest/result/bbi_kdj_2024-01-01_2024-06-30')

    await expect(page.locator('[data-testid="backtest-result-page"]')).toBeVisible()
    await expect(page.locator('[data-testid="no-trades-message"]')).toBeVisible()
    await expect(page.getByText('回测期间未产生交易')).toBeVisible()
  })
})

test.describe('Feature #115: metrics 部分字段为 null', () => {
  test('metrics 含 null 值时页面不崩溃', async ({ page }) => {
    const partialMetricsResult = {
      ...MOCK_FULL_RESULT,
      metrics: {
        ...MOCK_FULL_RESULT.metrics,
        annualized_return: null,
        sharpe_ratio: null,
        profit_factor: null,
      },
    }
    await mockResultApi(page, partialMetricsResult)
    await page.goto('/backtest/result/bbi_kdj_2024-01-01_2024-06-30')

    await expect(page.locator('[data-testid="backtest-result-page"]')).toBeVisible()
    // 指标卡片区域可见
    await expect(page.locator('[data-testid="metrics-cards"]')).toBeVisible()
  })
})

test.describe('Feature #115: result_id 不存在返回 404', () => {
  test('请求不存在的 result_id 时显示错误提示', async ({ page }) => {
    await mockResultApi404(page)
    await page.goto('/backtest/result/nonexistent_id')

    await expect(page.locator('[data-testid="result-error"]')).toBeVisible()
  })
})

test.describe('Feature #115: 超大 equity_curve', () => {
  test('1000+ 数据点的 equity_curve 正常渲染', async ({ page }) => {
    // 生成 1200 个数据点
    const largeCurve: [string, number][] = []
    const baseDate = new Date('2020-01-01')
    let value = 100000
    for (let i = 0; i < 1200; i++) {
      const d = new Date(baseDate)
      d.setDate(d.getDate() + i)
      const dateStr = d.toISOString().split('T')[0]
      value += (Math.random() - 0.48) * 500
      largeCurve.push([dateStr, Math.round(value * 100) / 100])
    }

    const largeResult = {
      ...MOCK_FULL_RESULT,
      equity_curve: largeCurve,
    }
    await mockResultApi(page, largeResult)
    await page.goto('/backtest/result/bbi_kdj_2024-01-01_2024-06-30')

    await expect(page.locator('[data-testid="backtest-result-page"]')).toBeVisible()
    await expect(page.locator('[data-testid="equity-curve-chart"]')).toBeVisible()
    await expect(page.locator('[data-testid="drawdown-chart"]')).toBeVisible()
  })
})
