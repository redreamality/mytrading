// ABOUTME: E2E 测试 - 回测对比功能（勾选、对比按钮、对比页面、权益曲线、指标表）。
// Features: #69(对比API), #70(权益曲线叠加), #71(指标对比表), #72(勾选按钮), #73(日期范围), #103(对比E2E)
import { test, expect, type Page } from '@playwright/test'

// 示例回测历史记录
const RECORD_A = {
  result_id: 'bbi_kdj_2024-01-01_2024-03-31',
  strategy: 'bbi_kdj',
  start_date: '2024-01-01',
  end_date: '2024-03-31',
  total_return: 0.15,
  max_drawdown: -0.05,
  generated_at: '2024-04-01T12:00:00',
  is_corrupted: false,
}

const RECORD_B = {
  result_id: 'big_bullish_2024-01-01_2024-06-30',
  strategy: 'big_bullish',
  start_date: '2024-01-01',
  end_date: '2024-06-30',
  total_return: 0.25,
  max_drawdown: -0.1,
  generated_at: '2024-07-01T12:00:00',
  is_corrupted: false,
}

const RECORD_C = {
  result_id: 'macd_cross_2024-01-01_2024-06-30',
  strategy: 'macd_cross',
  start_date: '2024-01-01',
  end_date: '2024-06-30',
  total_return: 0.08,
  max_drawdown: -0.03,
  generated_at: '2024-07-02T12:00:00',
  is_corrupted: false,
}

const RECORDS_5 = [
  RECORD_A, RECORD_B, RECORD_C,
  { ...RECORD_A, result_id: 'test_d', strategy: 'test_d', generated_at: '2024-08-01T12:00:00' },
  { ...RECORD_A, result_id: 'test_e', strategy: 'test_e', generated_at: '2024-09-01T12:00:00' },
]

// Mock 对比 API 响应
const COMPARE_RESPONSE = {
  items: [
    {
      result_id: RECORD_A.result_id,
      strategy: 'bbi_kdj',
      start_date: '2024-01-01',
      end_date: '2024-03-31',
      metrics: {
        total_return: 0.15,
        annualized_return: 0.16,
        win_rate: 0.55,
        max_drawdown: 0.05,
        sharpe_ratio: 1.2,
        total_trades: 10,
        winning_trades: 6,
        losing_trades: 4,
        avg_return_per_trade: 0.015,
        avg_holding_days: 4.5,
        profit_factor: 1.6,
      },
      equity_curve: [
        ['2024-01-02', 100000], ['2024-01-15', 102000],
        ['2024-02-01', 105000], ['2024-03-01', 110000],
        ['2024-03-31', 115000],
      ],
      params: null,
    },
    {
      result_id: RECORD_B.result_id,
      strategy: 'big_bullish',
      start_date: '2024-01-01',
      end_date: '2024-06-30',
      metrics: {
        total_return: 0.25,
        annualized_return: 0.28,
        win_rate: 0.60,
        max_drawdown: 0.10,
        sharpe_ratio: 1.5,
        total_trades: 15,
        winning_trades: 9,
        losing_trades: 6,
        avg_return_per_trade: 0.017,
        avg_holding_days: 5.2,
        profit_factor: 2.0,
      },
      equity_curve: [
        ['2024-01-02', 100000], ['2024-02-01', 108000],
        ['2024-03-01', 115000], ['2024-04-15', 118000],
        ['2024-05-01', 122000], ['2024-06-30', 125000],
      ],
      params: null,
    },
  ],
  metric_keys: [
    'total_return', 'annualized_return', 'win_rate', 'max_drawdown',
    'sharpe_ratio', 'total_trades', 'winning_trades', 'losing_trades',
    'avg_return_per_trade', 'avg_holding_days', 'profit_factor',
  ],
}

/** 设置回测历史列表 API mock，返回指定的历史记录数组 */
function mockHistoryApi(page: Page, records: Record<string, unknown>[]) {
  return page.route('/api/backtest/history*', route =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ records, total: records.length }),
    }),
  )
}

/** 设置回测对比 API mock，返回指定的对比结果（默认使用 COMPARE_RESPONSE） */
function mockCompareApi(page: Page, response = COMPARE_RESPONSE) {
  return page.route('/api/backtest/compare', route =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(response),
    }),
  )
}

test.describe('Feature #72: 勾选和对比按钮', () => {
  test('对比按钮在勾选少于 2 个时禁用', async ({ page }) => {
    await mockHistoryApi(page, [RECORD_A, RECORD_B])
    await page.goto('/backtest')

    const compareBtn = page.locator('[data-testid="compare-btn"]')
    await expect(compareBtn).toBeVisible()
    await expect(compareBtn).toBeDisabled()
  })

  test('勾选 2 个时对比按钮启用', async ({ page }) => {
    await mockHistoryApi(page, [RECORD_A, RECORD_B])
    await page.goto('/backtest')

    // 勾选两行
    const checkboxes = page.locator('.ant-table-selection-column .ant-checkbox-input')
    await checkboxes.nth(0).check()
    await checkboxes.nth(1).check()

    const compareBtn = page.locator('[data-testid="compare-btn"]')
    await expect(compareBtn).toBeEnabled()
  })

  test('勾选超过 4 个时点击对比显示 Toast', async ({ page }) => {
    await mockHistoryApi(page, RECORDS_5)
    await page.goto('/backtest')

    // 勾选所有 5 行
    const checkboxes = page.locator('.ant-table-selection-column .ant-checkbox-input')
    for (let i = 0; i < 5; i++) {
      await checkboxes.nth(i).check()
    }

    await page.locator('[data-testid="compare-btn"]').click()
    await expect(page.getByText('最多选择 4 个回测记录进行对比')).toBeVisible()
  })
})

test.describe('Feature #103: 对比页面', () => {
  test('对比页面加载成功', async ({ page }) => {
    await mockCompareApi(page)
    await page.goto(
      `/backtest/compare?ids=${RECORD_A.result_id},${RECORD_B.result_id}`,
    )
    await expect(page.locator('[data-testid="comparison-page"]')).toBeVisible()
  })

  test('权益曲线叠加图可见', async ({ page }) => {
    await mockCompareApi(page)
    await page.goto(
      `/backtest/compare?ids=${RECORD_A.result_id},${RECORD_B.result_id}`,
    )
    await expect(
      page.locator('[data-testid="comparison-equity-chart"]'),
    ).toBeVisible()
    // ECharts 渲染 canvas
    await expect(
      page.locator('[data-testid="comparison-equity-chart"] canvas'),
    ).toBeVisible()
  })

  test('指标对比表可见且包含 11 行', async ({ page }) => {
    await mockCompareApi(page)
    await page.goto(
      `/backtest/compare?ids=${RECORD_A.result_id},${RECORD_B.result_id}`,
    )
    await expect(
      page.locator('[data-testid="comparison-metrics-table"]'),
    ).toBeVisible()

    // 至少 11 个指标行（通过 data-testid 精确匹配）
    const rows = page.locator('tr[data-testid^="comparison-metric-row-"]')
    await expect(rows).toHaveCount(11)
  })

  test('最优值高亮', async ({ page }) => {
    await mockCompareApi(page)
    await page.goto(
      `/backtest/compare?ids=${RECORD_A.result_id},${RECORD_B.result_id}`,
    )

    // big_bullish 的 total_return=0.25 > bbi_kdj 的 0.15，应高亮
    const bestCell = page.locator('[data-testid="comparison-best-total_return"]')
    await expect(bestCell).toBeVisible()
    await expect(bestCell).toHaveCSS('color', 'rgb(82, 196, 26)')
  })

  test('不同日期范围的曲线都渲染', async ({ page }) => {
    await mockCompareApi(page)
    await page.goto(
      `/backtest/compare?ids=${RECORD_A.result_id},${RECORD_B.result_id}`,
    )
    // 验证 ECharts canvas 存在且有内容
    const chart = page.locator('[data-testid="comparison-equity-chart"] canvas')
    await expect(chart).toBeVisible()
    // canvas 应有大于 0 的尺寸
    const box = await chart.boundingBox()
    expect(box).toBeTruthy()
    expect(box!.width).toBeGreaterThan(0)
    expect(box!.height).toBeGreaterThan(0)
  })

  test('返回按钮导航到回测页面', async ({ page }) => {
    await mockCompareApi(page)
    await mockHistoryApi(page, [RECORD_A, RECORD_B])
    await page.goto(
      `/backtest/compare?ids=${RECORD_A.result_id},${RECORD_B.result_id}`,
    )
    await page.locator('button:has-text("返回")').click()
    await expect(page).toHaveURL(/\/backtest$/)
  })
})
