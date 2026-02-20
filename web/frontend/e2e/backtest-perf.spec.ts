// ABOUTME: E2E 测试 - 回测图表渲染性能 < 3 秒 (#137)。
import { test, expect } from '@playwright/test'

/** 生成 250 个数据点的 Mock 回测结果。 */
function generateLargeResult() {
  const curve: [string, number][] = []
  const baseDate = new Date('2023-01-01')
  let value = 100000
  for (let i = 0; i < 250; i++) {
    const d = new Date(baseDate)
    d.setDate(d.getDate() + i)
    const dateStr = d.toISOString().split('T')[0]
    value += (Math.random() - 0.48) * 500
    curve.push([dateStr, Math.round(value * 100) / 100])
  }

  return {
    result_id: 'perf_test_2023-01-01_2023-09-30',
    strategy: 'bbi_kdj',
    start_date: '2023-01-01',
    end_date: '2023-09-30',
    generated_at: '2023-10-01T12:00:00',
    params: { initial_capital: 100000, max_positions: 5 },
    metrics: {
      total_return: 0.15,
      annualized_return: 0.16,
      win_rate: 0.55,
      max_drawdown: 0.12,
      sharpe_ratio: 1.2,
      total_trades: 20,
      winning_trades: 11,
      losing_trades: 9,
      avg_return_per_trade: 0.003,
      avg_holding_days: 4.8,
      profit_factor: 1.6,
    },
    trades: [
      {
        code: '000001',
        buy_date: '2023-01-15',
        buy_price: 10.5,
        sell_date: '2023-01-22',
        sell_price: 11.2,
        shares: 1000,
        return: 0.067,
        holding_days: 5,
        exit_reason: 'time_stop',
        strategy_name: 'bbi_kdj',
      },
    ],
    equity_curve: curve,
  }
}

test.describe('Feature #137: 回测图表渲染 < 3 秒', () => {
  test('含 250 个数据点的回测结果图表渲染 < 3 秒', async ({ page }) => {
    const mockResult = generateLargeResult()

    await page.route(/\/api\/backtest\/.*\/result/, (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(mockResult),
      }),
    )

    const start = Date.now()
    await page.goto('/backtest/result/perf_test_2023-01-01_2023-09-30')

    // 等待图表渲染完成
    await expect(
      page.locator('[data-testid="equity-curve-chart"]'),
    ).toBeVisible({ timeout: 3000 })
    const elapsed = Date.now() - start

    expect(elapsed).toBeLessThan(3000)
  })
})
