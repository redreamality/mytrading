// ABOUTME: Portfolio 持仓管理模块的 E2E 测试，覆盖路由导航、Tab 切换、持仓 CRUD、历史交易和分析图表。
// Feature #125: E2E 测试

import { test, expect } from '@playwright/test'

// --- 辅助函数 ---

/** 清理测试数据（holdings + trades） */
async function cleanupMode(request: any, mode: string) {
  const holdings = await request.get(`/api/portfolio/holdings?mode=${mode}`)
  if (holdings.ok()) {
    const list = await holdings.json()
    for (const h of list) {
      await request.delete(`/api/portfolio/holdings/${h.code}?mode=${mode}`)
    }
  }
  // 清理交易记录
  await request.delete(`/api/portfolio/trades?mode=${mode}`)
}

// --- 路由和导航 (#119) --- (不需要数据，可并行)

test.describe('Feature #119: Portfolio 页面路由和导航', () => {
  test('侧边栏包含持仓管理导航入口', async ({ page }) => {
    await page.goto('/dashboard')
    const menuItem = page.locator('.ant-menu-item').filter({ hasText: '持仓管理' })
    await expect(menuItem).toBeVisible()

    // 点击跳转
    await menuItem.click()
    await expect(page).toHaveURL(/\/portfolio/)
  })

  test('直接访问 /portfolio 页面正常加载', async ({ page }) => {
    await page.goto('/portfolio')
    await expect(page.getByTestId('portfolio-page')).toBeVisible()
    await expect(page.getByTestId('portfolio-mode-switch')).toBeVisible()
    await expect(page.getByTestId('portfolio-tabs')).toBeVisible()
  })

  test('概览/历史/分析 子Tab 切换', async ({ page }) => {
    await page.goto('/portfolio')
    await page.waitForTimeout(300)

    const tabs = page.getByTestId('portfolio-tabs')

    // 切换到历史交易
    await tabs.getByText('历史交易').click()
    await expect(page.getByTestId('trade-history-table')).toBeVisible()

    // 切换到持仓分析
    await tabs.getByText('持仓分析').click()
    await expect(page.getByTestId('position-pie-chart')).toBeVisible()

    // 切换回概览
    await tabs.getByText('持仓概览').click()
    await expect(page.getByTestId('holdings-table')).toBeVisible()
  })
})

// --- 使用 sim 模式进行 CRUD/交易/分析测试，串行执行避免数据冲突 ---

test.describe('Feature #120/#123: 持仓 CRUD 操作 (sim 模式)', () => {
  test.describe.configure({ mode: 'serial' })

  test.beforeAll(async ({ request }) => {
    await cleanupMode(request, 'sim')
  })

  test.afterAll(async ({ request }) => {
    await cleanupMode(request, 'sim')
  })

  test('空持仓显示占位提示', async ({ page }) => {
    await page.goto('/portfolio')
    await page.waitForTimeout(300)
    // 切到 sim 模式
    await page.getByTestId('portfolio-mode-switch').locator('.ant-segmented-item').filter({ hasText: '模拟' }).click()
    await page.waitForTimeout(500)
    await expect(page.getByText('暂无持仓')).toBeVisible()
  })

  test('买入操作：API 创建持仓后列表更新', async ({ page, request }) => {
    const resp = await request.post('/api/portfolio/buy?mode=sim', {
      data: {
        code: 'SIM001',
        name: 'SIM买入测试',
        buy_date: '2024-03-01',
        buy_price: 20.0,
        shares: 500,
      },
    })
    expect(resp.status()).toBe(200)

    await page.goto('/portfolio')
    // 切到 sim
    await page.getByTestId('portfolio-mode-switch').locator('.ant-segmented-item').filter({ hasText: '模拟' }).click()
    await expect(page.getByText('SIM001')).toBeVisible({ timeout: 10000 })
    await expect(page.getByText('SIM买入测试')).toBeVisible()
  })

  test('持仓列表显示正确计算字段', async ({ page, request }) => {
    // 确保 SIM001 存在（前一个测试可能创建了它，但以防万一）
    const check = await request.get('/api/portfolio/holdings/SIM001?mode=sim')
    if (!check.ok()) {
      await request.post('/api/portfolio/buy?mode=sim', {
        data: { code: 'SIM001', name: 'SIM买入测试', buy_date: '2024-03-01', buy_price: 20.0, shares: 500 },
      })
    }
    // 设置现价
    await request.put('/api/portfolio/holdings/SIM001?mode=sim', {
      data: { current_price: 24.0 },
    })

    await page.goto('/portfolio')
    await page.getByTestId('portfolio-mode-switch').locator('.ant-segmented-item').filter({ hasText: '模拟' }).click()
    await expect(page.getByText('SIM001')).toBeVisible({ timeout: 10000 })

    const table = page.getByTestId('holdings-table')
    // 浮动盈亏 = (24-20)*500 = +2000
    await expect(table.getByText('+2000.00').first()).toBeVisible()
  })

  test('删除持仓', async ({ page, request }) => {
    await page.goto('/portfolio')
    await page.getByTestId('portfolio-mode-switch').locator('.ant-segmented-item').filter({ hasText: '模拟' }).click()
    await expect(page.getByText('SIM001')).toBeVisible({ timeout: 10000 })

    // 点击删除
    await page.getByTestId('delete-btn-SIM001').click()
    await page.locator('.ant-popconfirm').waitFor({ state: 'visible' })
    await page.locator('.ant-popconfirm .ant-btn-primary').click()

    // 等待删除成功
    await expect(page.getByText('删除成功')).toBeVisible({ timeout: 10000 })
    await expect(page.getByText('SIM001')).not.toBeVisible({ timeout: 10000 })
  })

  test('卖出操作：计算盈亏并移入历史', async ({ page, request }) => {
    // 买入
    await request.post('/api/portfolio/buy?mode=sim', {
      data: {
        code: 'SIM002',
        name: 'SIM卖出测试',
        buy_date: '2024-01-10',
        buy_price: 10.0,
        shares: 1000,
      },
    })

    // 卖出
    await request.post('/api/portfolio/sell?mode=sim', {
      data: {
        code: 'SIM002',
        sell_date: '2024-02-15',
        sell_price: 12.0,
        shares: 1000,
      },
    })

    await page.goto('/portfolio')
    await page.getByTestId('portfolio-mode-switch').locator('.ant-segmented-item').filter({ hasText: '模拟' }).click()
    await page.waitForTimeout(500)

    // 持仓应为空
    await expect(page.getByText('暂无持仓')).toBeVisible({ timeout: 10000 })

    // 切换到历史交易
    await page.getByTestId('portfolio-tabs').getByText('历史交易').click()
    await page.waitForTimeout(300)
    await expect(page.getByText('SIM002').first()).toBeVisible()
  })
})

// --- 实盘/模拟模式隔离测试 ---

test.describe('Feature #119: 实盘/模拟模式切换', () => {
  test('实盘/模拟数据隔离', async ({ page, request }) => {
    // 使用 API 创建数据（不清理全部，避免与其他并行测试冲突）
    await request.post('/api/portfolio/buy?mode=live', {
      data: { code: 'ISOLIVE', name: '隔离实盘', buy_date: '2024-01-15', buy_price: 10.0, shares: 1000 },
    })

    await page.goto('/portfolio')
    await page.waitForTimeout(500)

    // 实盘模式能看到
    await expect(page.getByText('ISOLIVE')).toBeVisible({ timeout: 10000 })

    // 切到模拟
    await page.getByTestId('portfolio-mode-switch').locator('.ant-segmented-item').filter({ hasText: '模拟' }).click()
    await page.waitForTimeout(500)

    // 模拟模式不应该看到 ISOLIVE
    await expect(page.getByText('ISOLIVE')).not.toBeVisible()

    // 清理
    await request.delete('/api/portfolio/holdings/ISOLIVE?mode=live')
  })
})

// --- 历史交易 (#121) --- 使用 live 模式，清理 trades 后测试

test.describe('Feature #121: 历史交易表格', () => {
  test('历史交易筛选和统计', async ({ page, request }) => {
    // 仅清理 live trades，不清理 holdings（避免与其他并行测试冲突）
    await request.delete('/api/portfolio/trades?mode=live')

    // 创建盈利交易
    await request.post('/api/portfolio/buy?mode=live', {
      data: { code: 'TRD001', name: '盈利股', buy_date: '2024-01-01', buy_price: 10.0, shares: 100 },
    })
    await request.post('/api/portfolio/sell?mode=live', {
      data: { code: 'TRD001', sell_date: '2024-02-01', sell_price: 12.0, shares: 100 },
    })

    // 创建亏损交易
    await request.post('/api/portfolio/buy?mode=live', {
      data: { code: 'TRD002', name: '亏损股', buy_date: '2024-01-01', buy_price: 10.0, shares: 100 },
    })
    await request.post('/api/portfolio/sell?mode=live', {
      data: { code: 'TRD002', sell_date: '2024-02-01', sell_price: 8.0, shares: 100 },
    })

    await page.goto('/portfolio')
    await page.waitForTimeout(500)

    await page.getByTestId('portfolio-tabs').getByText('历史交易').click()
    await page.waitForTimeout(300)

    const tradeTable = page.getByTestId('trade-history-table')
    // 应能看到两条记录
    await expect(tradeTable.getByText('TRD001').first()).toBeVisible()
    await expect(tradeTable.getByText('TRD002').first()).toBeVisible()

    // 盈利筛选
    await page.getByTestId('trade-filter-profit').click()
    await page.waitForTimeout(300)
    await expect(tradeTable.getByText('TRD001').first()).toBeVisible()
    await expect(tradeTable.getByText('TRD002')).not.toBeVisible()

    // 亏损筛选
    await page.getByTestId('trade-filter-loss').click()
    await page.waitForTimeout(300)
    await expect(tradeTable.getByText('TRD002').first()).toBeVisible()
    await expect(tradeTable.getByText('TRD001')).not.toBeVisible()

    // 全部
    await page.getByTestId('trade-filter-all').click()
    await page.waitForTimeout(300)
    await expect(tradeTable.getByText('TRD001').first()).toBeVisible()
    await expect(tradeTable.getByText('TRD002').first()).toBeVisible()

    // 验证统计
    const stats = page.getByTestId('trade-stats')
    await expect(stats).toBeVisible()
    await expect(stats.getByText('总交易笔数')).toBeVisible()
    await expect(stats.getByText('胜率')).toBeVisible()
  })
})

// --- 持仓分析 (#122) ---

test.describe('Feature #122: 持仓分析可视化', () => {
  test('空持仓分析显示占位', async ({ page, request }) => {
    await cleanupMode(request, 'sim')
    await page.goto('/portfolio')
    await page.getByTestId('portfolio-mode-switch').locator('.ant-segmented-item').filter({ hasText: '模拟' }).click()
    await page.waitForTimeout(500)
    await page.getByTestId('portfolio-tabs').getByText('持仓分析').click()
    await page.waitForTimeout(300)

    await expect(page.getByTestId('position-pie-chart').getByText('暂无分布数据')).toBeVisible()
    await expect(page.getByTestId('industry-pie-chart').getByText('暂无分布数据')).toBeVisible()
  })

  test('持仓分析图表渲染', async ({ page, request }) => {
    await cleanupMode(request, 'live')

    await request.post('/api/portfolio/buy?mode=live', {
      data: {
        code: 'CHART1',
        name: '图表测试',
        buy_date: '2024-01-10',
        buy_price: 10.0,
        shares: 1000,
        industry: '科技',
      },
    })
    await request.put('/api/portfolio/holdings/CHART1?mode=live', {
      data: { current_price: 12.0 },
    })

    await page.goto('/portfolio')
    await page.waitForTimeout(500)
    await page.getByTestId('portfolio-tabs').getByText('持仓分析').click()
    await page.waitForTimeout(500)

    const positionChart = page.getByTestId('position-pie-chart')
    await expect(positionChart).toBeVisible()
    await expect(positionChart.locator('canvas').first()).toBeVisible()

    // 清理
    await request.delete('/api/portfolio/holdings/CHART1?mode=live')
  })
})

// --- 样式 (#124) ---

test.describe('Feature #124: 样式验证', () => {
  test('汇总卡片网格布局', async ({ page }) => {
    await page.goto('/portfolio')
    await page.waitForTimeout(500)

    const summaryCards = page.getByTestId('portfolio-summary-cards')
    await expect(summaryCards).toBeVisible()
    const cards = summaryCards.locator('.ant-card')
    await expect(cards).toHaveCount(3)
  })

  test('盈亏颜色编码', async ({ page, request }) => {
    await cleanupMode(request, 'live')

    await request.post('/api/portfolio/buy?mode=live', {
      data: {
        code: 'COLOR1',
        name: '颜色测试',
        buy_date: '2024-01-10',
        buy_price: 10.0,
        shares: 1000,
      },
    })
    await request.put('/api/portfolio/holdings/COLOR1?mode=live', {
      data: { current_price: 12.0 },
    })

    await page.goto('/portfolio')
    await page.waitForTimeout(500)

    // 在持仓表格中检查盈利颜色
    const table = page.getByTestId('holdings-table')
    const pnlCell = table.getByText('+2000.00').first()
    await expect(pnlCell).toBeVisible()
    await expect(pnlCell).toHaveCSS('color', 'rgb(82, 196, 26)')

    // 清理
    await request.delete('/api/portfolio/holdings/COLOR1?mode=live')
  })
})

// --- API 端点测试 (纯 API，不涉及 UI 并发问题) ---

test.describe('Feature #116: Portfolio API 端点', () => {
  test('GET /api/portfolio/holdings 返回列表', async ({ request }) => {
    const resp = await request.get('/api/portfolio/holdings?mode=live')
    expect(resp.status()).toBe(200)
    expect(Array.isArray(await resp.json())).toBe(true)
  })

  test('POST /api/portfolio/buy 创建持仓', async ({ request }) => {
    await cleanupMode(request, 'sim')
    const resp = await request.post('/api/portfolio/buy?mode=sim', {
      data: {
        code: 'API001',
        name: 'API测试',
        buy_date: '2024-01-01',
        buy_price: 10.0,
        shares: 100,
      },
    })
    expect(resp.status()).toBe(200)
    const body = await resp.json()
    expect(body.code).toBe('API001')
    expect(body.shares).toBe(100)

    // 清理
    await request.delete('/api/portfolio/holdings/API001?mode=sim')
  })

  test('GET /api/portfolio/analysis 分析数据', async ({ request }) => {
    const resp = await request.get('/api/portfolio/analysis?mode=live')
    expect(resp.status()).toBe(200)
    const body = await resp.json()
    expect(body.summary).toBeDefined()
    expect(body.summary.total_assets).toBeGreaterThan(0)
  })
})
