// ABOUTME: E2E 测试 - 回测结果展示全部功能 (#62-68)。
import { test, expect } from '@playwright/test'

/** Mock 回测结果数据（完整 11 个指标 + trades + equity_curve）。 */
const MOCK_RESULT = {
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

/** Mock 空交易的回测结果。 */
const MOCK_EMPTY_RESULT = {
  ...MOCK_RESULT,
  trades: [],
  metrics: {
    ...MOCK_RESULT.metrics,
    total_trades: 0,
    winning_trades: 0,
    losing_trades: 0,
  },
}

/** 为 backtest result API 设置 Mock。 */
async function mockResultApi(page: any, data: any) {
  await page.route(/\/api\/backtest\/.*\/result/, (route: any) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(data),
    }),
  )
}

test.describe('Feature #62: 绩效指标卡片', () => {
  test('展示 11 个指标', async ({ page }) => {
    await mockResultApi(page, MOCK_RESULT)
    await page.goto('/backtest/result/bbi_kdj_2024-01-01_2024-06-30')

    await expect(page.locator('[data-testid="backtest-result-page"]')).toBeVisible()
    await expect(page.locator('[data-testid="metrics-grid"]')).toBeVisible()

    // 验证 11 个指标卡片都存在
    const metricKeys = [
      'total_return', 'annualized_return', 'win_rate', 'max_drawdown',
      'sharpe_ratio', 'total_trades', 'winning_trades', 'losing_trades',
      'avg_return_per_trade', 'avg_holding_days', 'profit_factor',
    ]
    for (const key of metricKeys) {
      await expect(page.locator(`[data-testid="metric-card-${key}"]`)).toBeVisible()
    }
  })
})

test.describe('Feature #63: 权益曲线图', () => {
  test('图表可见', async ({ page }) => {
    await mockResultApi(page, MOCK_RESULT)
    await page.goto('/backtest/result/bbi_kdj_2024-01-01_2024-06-30')

    await expect(page.locator('[data-testid="equity-curve-chart"]')).toBeVisible()
    // ECharts 渲染为 canvas
    await expect(page.locator('[data-testid="equity-curve-chart"] canvas')).toBeVisible()
  })
})

test.describe('Feature #64: 回撤曲线图', () => {
  test('回撤图可见', async ({ page }) => {
    await mockResultApi(page, MOCK_RESULT)
    await page.goto('/backtest/result/bbi_kdj_2024-01-01_2024-06-30')

    await expect(page.locator('[data-testid="drawdown-chart"]')).toBeVisible()
    await expect(page.locator('[data-testid="drawdown-chart"] canvas')).toBeVisible()
  })
})

test.describe('Feature #65: 月度收益热力图', () => {
  test('热力图可见且包含单元格', async ({ page }) => {
    await mockResultApi(page, MOCK_RESULT)
    await page.goto('/backtest/result/bbi_kdj_2024-01-01_2024-06-30')

    await expect(page.locator('[data-testid="monthly-heatmap"]')).toBeVisible()
    // 验证存在至少一个热力图单元格
    const cells = page.locator('[data-testid^="heatmap-cell-"]')
    const count = await cells.count()
    expect(count).toBeGreaterThan(0)
  })
})

test.describe('Feature #66: 交易明细表', () => {
  test('表格可见且有数据', async ({ page }) => {
    await mockResultApi(page, MOCK_RESULT)
    await page.goto('/backtest/result/bbi_kdj_2024-01-01_2024-06-30')

    await expect(page.locator('[data-testid="trade-table"]')).toBeVisible()
    // 验证有 2 笔交易
    await expect(page.getByText('000001')).toBeVisible()
    await expect(page.getByText('000002')).toBeVisible()
  })

  test('筛选下拉框可见', async ({ page }) => {
    await mockResultApi(page, MOCK_RESULT)
    await page.goto('/backtest/result/bbi_kdj_2024-01-01_2024-06-30')

    await expect(page.locator('[data-testid="trade-filter-select"]')).toBeVisible()
  })
})

test.describe('Feature #67: 无交易提示', () => {
  test('trades 为空时显示提示', async ({ page }) => {
    await mockResultApi(page, MOCK_EMPTY_RESULT)
    await page.goto('/backtest/result/bbi_kdj_2024-01-01_2024-06-30')

    await expect(page.locator('[data-testid="no-trades-message"]')).toBeVisible()
    await expect(page.getByText('回测期间未产生交易')).toBeVisible()
  })
})

test.describe('Feature #68: 指标卡片网格布局和颜色', () => {
  test('指标卡片以网格排列', async ({ page }) => {
    await mockResultApi(page, MOCK_RESULT)
    await page.goto('/backtest/result/bbi_kdj_2024-01-01_2024-06-30')

    const grid = page.locator('[data-testid="metrics-grid"]')
    await expect(grid).toBeVisible()
    // 验证 CSS Grid
    const display = await grid.evaluate((el: Element) => getComputedStyle(el).display)
    expect(display).toBe('grid')
  })

  test('盈利指标绿色', async ({ page }) => {
    await mockResultApi(page, MOCK_RESULT)
    await page.goto('/backtest/result/bbi_kdj_2024-01-01_2024-06-30')

    // total_return 为正 → 绿色
    const valueEl = page.locator('[data-testid="metric-value-total_return"]')
    await expect(valueEl).toBeVisible()
    const color = await valueEl.evaluate((el: Element) => getComputedStyle(el).color)
    // rgb(82, 196, 26) = #52c41a (绿色)
    expect(color).toBe('rgb(82, 196, 26)')
  })
})
