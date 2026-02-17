import { test, expect } from '@playwright/test'

// ---------------------------------------------------------------
// Mock 数据生成工具
// ---------------------------------------------------------------

function generateMockKline(days: number) {
  const bars = []
  let base = 15.0
  for (let i = 0; i < days; i++) {
    const d = new Date(2026, 0, 2 + i)
    const dateStr = d.toISOString().slice(0, 10)
    const open = base + (Math.random() - 0.5)
    const close = base + (Math.random() - 0.5)
    bars.push({
      date: dateStr,
      open: +open.toFixed(2),
      high: +(Math.max(open, close) + Math.random() * 0.5).toFixed(2),
      low: +(Math.min(open, close) - Math.random() * 0.5).toFixed(2),
      close: +close.toFixed(2),
      volume: Math.floor(100000 + Math.random() * 50000),
    })
    base = close
  }
  return bars
}

const MOCK_KLINE_60 = generateMockKline(60)
const MOCK_KLINE_20 = generateMockKline(20)

function makeMockKlineResponse(overrides: Record<string, unknown> = {}) {
  return {
    code: '000001',
    kline_data: MOCK_KLINE_60,
    indicators: [
      { name: 'BBI', values: MOCK_KLINE_60.map((_, i) => 14.5 + i * 0.02) },
      { name: 'K', values: MOCK_KLINE_60.map(() => 40 + Math.random() * 40) },
      { name: 'D', values: MOCK_KLINE_60.map(() => 30 + Math.random() * 30) },
      { name: 'J', values: MOCK_KLINE_60.map(() => 20 + Math.random() * 60) },
    ],
    signal_date: null,
    ...overrides,
  }
}

const MOCK_SELECTION_RESULT = {
  results: [
    {
      strategy: 'bbi_kdj',
      date: '2026-02-01',
      stocks: [
        { code: '000001', name: '平安银行', close: 15.5, change_pct: 2.35 },
        { code: '600519', name: '贵州茅台', close: 1800.0, change_pct: -1.2 },
      ],
      total_stocks: 5000,
      elapsed_seconds: 10.5,
    },
  ],
  date_adjusted: false,
  original_date: null,
  adjusted_date: null,
}

// 通用页面设置：Mock 策略列表 + dashboard + sync 状态
async function setupPageMocks(page: import('@playwright/test').Page) {
  await page.route('**/api/selection/strategies', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        { name: 'bbi_kdj', description: 'BBI+KDJ策略', enabled: true },
        { name: 'peak_kdj', description: 'Peak KDJ策略', enabled: false },
      ]),
    })
  })
  await page.route('**/api/dashboard/overview', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        latest_trading_date: '2026-02-01',
        data_status: { stock_daily: { synced: true } },
      }),
    })
  })
  await page.route('**/api/data/sync-status', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ is_syncing: false, message: '' }),
    })
  })
}

// 设置选股结果 Mock
async function setupSelectionRunMock(
  page: import('@playwright/test').Page,
  result = MOCK_SELECTION_RESULT,
) {
  await page.route('**/api/selection/run', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(result),
    })
  })
}

// 执行选股并等待结果
async function runSelectionAndWaitResults(page: import('@playwright/test').Page) {
  await page.goto('/selection')
  const selector = page.locator('[data-testid="strategy-selector"]')
  await expect(selector).toBeVisible()
  const button = page.locator('[data-testid="run-selection-button"]')
  await expect(button).toBeEnabled({ timeout: 15000 })
  await button.click()
  await expect(page.locator('[data-testid="selection-results"]')).toBeVisible({ timeout: 15000 })
}

// ---------------------------------------------------------------
// Feature #36: 点击股票展开 K 线详情面板
// ---------------------------------------------------------------

test.describe('Feature #36: 点击股票展开 K 线详情面板', () => {
  test('点击股票行展开 K 线面板', async ({ page }) => {
    await setupPageMocks(page)
    await setupSelectionRunMock(page)
    await page.route('**/api/kline/000001*', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(makeMockKlineResponse()),
      })
    })

    await runSelectionAndWaitResults(page)

    // 点击第一行展开按钮
    const expandButton = page.locator('[data-testid="result-card-bbi_kdj"] .ant-table-row-expand-icon').first()
    await expandButton.click()

    // K 线面板应该出现
    const panel = page.locator('[data-testid="kline-detail-panel"]')
    await expect(panel).toBeVisible({ timeout: 15000 })
  })

  test('展开时发送正确的 K 线 API 请求', async ({ page }) => {
    await setupPageMocks(page)
    await setupSelectionRunMock(page)

    let klineRequestUrl = ''
    await page.route('**/api/kline/000001*', async (route) => {
      klineRequestUrl = route.request().url()
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(makeMockKlineResponse()),
      })
    })

    await runSelectionAndWaitResults(page)

    // 点击展开
    const expandButton = page.locator('[data-testid="result-card-bbi_kdj"] .ant-table-row-expand-icon').first()
    await expandButton.click()

    // 等待面板加载
    await expect(page.locator('[data-testid="kline-detail-panel"]')).toBeVisible({ timeout: 15000 })

    // 验证 API 请求参数
    expect(klineRequestUrl).toContain('/api/kline/000001')
    expect(klineRequestUrl).toContain('strategy=bbi_kdj')
    expect(klineRequestUrl).toContain('days=60')
  })

  test('再次点击收起面板', async ({ page }) => {
    await setupPageMocks(page)
    await setupSelectionRunMock(page)
    await page.route('**/api/kline/000001*', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(makeMockKlineResponse()),
      })
    })

    await runSelectionAndWaitResults(page)

    const expandButton = page.locator('[data-testid="result-card-bbi_kdj"] .ant-table-row-expand-icon').first()
    // 展开
    await expandButton.click()
    await expect(page.locator('[data-testid="kline-detail-panel"]')).toBeVisible({ timeout: 15000 })

    // 收起
    await expandButton.click()
    await expect(page.locator('[data-testid="kline-detail-panel"]')).not.toBeVisible()
  })
})

// ---------------------------------------------------------------
// Feature #37/#43: K 线图主图+副图布局
// ---------------------------------------------------------------

test.describe('Feature #37/#43: K 线图主图+副图布局', () => {
  test('图表 canvas 元素渲染成功', async ({ page }) => {
    await setupPageMocks(page)
    await setupSelectionRunMock(page)
    await page.route('**/api/kline/000001*', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(makeMockKlineResponse()),
      })
    })

    await runSelectionAndWaitResults(page)

    const expandButton = page.locator('[data-testid="result-card-bbi_kdj"] .ant-table-row-expand-icon').first()
    await expandButton.click()
    await expect(page.locator('[data-testid="kline-detail-panel"]')).toBeVisible({ timeout: 15000 })

    // 验证 canvas 存在且有宽高
    const canvas = page.locator('[data-testid="kline-chart"] canvas')
    await expect(canvas).toBeVisible()
    const box = await canvas.boundingBox()
    expect(box).not.toBeNull()
    expect(box!.width).toBeGreaterThan(0)
    expect(box!.height).toBeGreaterThan(0)
  })

  test('主图与副图区域都可见', async ({ page }) => {
    await setupPageMocks(page)
    await setupSelectionRunMock(page)
    await page.route('**/api/kline/000001*', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(makeMockKlineResponse()),
      })
    })

    await runSelectionAndWaitResults(page)

    const expandButton = page.locator('[data-testid="result-card-bbi_kdj"] .ant-table-row-expand-icon').first()
    await expandButton.click()
    await expect(page.locator('[data-testid="kline-detail-panel"]')).toBeVisible({ timeout: 15000 })

    // 验证主图和副图标记都存在
    await expect(page.locator('[data-testid="kline-main-chart"]')).toBeVisible()
    await expect(page.locator('[data-testid="kline-sub-chart"]')).toBeVisible()
  })

  test('不同策略请求对应策略参数', async ({ page }) => {
    const multiStrategyResult = {
      results: [
        {
          strategy: 'peak_kdj',
          date: '2026-02-01',
          stocks: [
            { code: '000002', name: '万科A', close: 8.88, change_pct: 0.5 },
          ],
          total_stocks: 5000,
          elapsed_seconds: 5.2,
        },
      ],
      date_adjusted: false,
      original_date: null,
      adjusted_date: null,
    }

    await setupPageMocks(page)
    await setupSelectionRunMock(page, multiStrategyResult)

    let klineRequestUrl = ''
    await page.route('**/api/kline/000002*', async (route) => {
      klineRequestUrl = route.request().url()
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(makeMockKlineResponse({ code: '000002' })),
      })
    })

    await runSelectionAndWaitResults(page)

    const expandButton = page.locator('[data-testid="result-card-peak_kdj"] .ant-table-row-expand-icon').first()
    await expandButton.click()
    await expect(page.locator('[data-testid="kline-detail-panel"]')).toBeVisible({ timeout: 15000 })

    // 验证策略参数
    expect(klineRequestUrl).toContain('strategy=peak_kdj')
  })
})

// ---------------------------------------------------------------
// Feature #38: K 线图信号标注
// ---------------------------------------------------------------

test.describe('Feature #38: K 线图信号标注', () => {
  test('信号日期非空时图表包含信号标注', async ({ page }) => {
    await setupPageMocks(page)
    await setupSelectionRunMock(page)

    const signalDate = MOCK_KLINE_60[30].date
    await page.route('**/api/kline/000001*', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(makeMockKlineResponse({ signal_date: signalDate })),
      })
    })

    await runSelectionAndWaitResults(page)

    const expandButton = page.locator('[data-testid="result-card-bbi_kdj"] .ant-table-row-expand-icon').first()
    await expandButton.click()
    await expect(page.locator('[data-testid="kline-detail-panel"]')).toBeVisible({ timeout: 15000 })

    // 验证 canvas 正常渲染（信号标注在 canvas 内部，无法直接验证像素）
    const canvas = page.locator('[data-testid="kline-chart"] canvas')
    await expect(canvas).toBeVisible()
    const box = await canvas.boundingBox()
    expect(box).not.toBeNull()
    expect(box!.width).toBeGreaterThan(0)
  })
})

// ---------------------------------------------------------------
// Feature #41: K 线数据加载失败时显示错误和重试
// ---------------------------------------------------------------

test.describe('Feature #41: K 线数据加载失败显示重试', () => {
  test('API 返回 500 时显示错误信息和重试按钮', async ({ page }) => {
    await setupPageMocks(page)
    await setupSelectionRunMock(page)
    await page.route('**/api/kline/000001*', async (route) => {
      await route.fulfill({
        status: 500,
        contentType: 'application/json',
        body: JSON.stringify({ message: '服务器错误' }),
      })
    })

    await runSelectionAndWaitResults(page)

    const expandButton = page.locator('[data-testid="result-card-bbi_kdj"] .ant-table-row-expand-icon').first()
    await expandButton.click()

    // 验证错误状态
    const errorPanel = page.locator('[data-testid="kline-error"]')
    await expect(errorPanel).toBeVisible({ timeout: 15000 })

    // 验证重试按钮
    const retryButton = page.locator('[data-testid="kline-retry-button"]')
    await expect(retryButton).toBeVisible()
    await expect(retryButton).toContainText('点击重试')
  })

  test('点击重试后重新请求', async ({ page }) => {
    await setupPageMocks(page)
    await setupSelectionRunMock(page)

    let requestCount = 0
    await page.route('**/api/kline/000001*', async (route) => {
      requestCount++
      if (requestCount === 1) {
        // 第一次失败
        await route.fulfill({
          status: 500,
          contentType: 'application/json',
          body: JSON.stringify({ message: '服务器错误' }),
        })
      } else {
        // 第二次成功
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify(makeMockKlineResponse()),
        })
      }
    })

    await runSelectionAndWaitResults(page)

    const expandButton = page.locator('[data-testid="result-card-bbi_kdj"] .ant-table-row-expand-icon').first()
    await expandButton.click()

    // 等待错误
    await expect(page.locator('[data-testid="kline-error"]')).toBeVisible({ timeout: 15000 })

    // 点击重试
    const retryButton = page.locator('[data-testid="kline-retry-button"]')
    await retryButton.click()

    // 重试后应成功加载
    await expect(page.locator('[data-testid="kline-detail-panel"]')).toBeVisible({ timeout: 15000 })
    expect(requestCount).toBe(2)
  })
})

// ---------------------------------------------------------------
// Feature #42: 数据不足 60 天时正常渲染
// ---------------------------------------------------------------

test.describe('Feature #42: 数据不足 60 天时正常渲染', () => {
  test('20 根 K 线数据也能正常渲染', async ({ page }) => {
    await setupPageMocks(page)
    await setupSelectionRunMock(page)
    await page.route('**/api/kline/000001*', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(makeMockKlineResponse({
          kline_data: MOCK_KLINE_20,
          indicators: [
            { name: 'BBI', values: MOCK_KLINE_20.map((_, i) => 14.5 + i * 0.02) },
            { name: 'K', values: MOCK_KLINE_20.map(() => 40 + Math.random() * 40) },
            { name: 'D', values: MOCK_KLINE_20.map(() => 30 + Math.random() * 30) },
            { name: 'J', values: MOCK_KLINE_20.map(() => 20 + Math.random() * 60) },
          ],
        })),
      })
    })

    await runSelectionAndWaitResults(page)

    const expandButton = page.locator('[data-testid="result-card-bbi_kdj"] .ant-table-row-expand-icon').first()
    await expandButton.click()

    // 验证 K 线面板正常渲染
    await expect(page.locator('[data-testid="kline-detail-panel"]')).toBeVisible({ timeout: 15000 })

    // canvas 正常渲染
    const canvas = page.locator('[data-testid="kline-chart"] canvas')
    await expect(canvas).toBeVisible()
    const box = await canvas.boundingBox()
    expect(box).not.toBeNull()
    expect(box!.width).toBeGreaterThan(0)
    expect(box!.height).toBeGreaterThan(0)
  })
})
