// ABOUTME: E2E 测试 - 回测历史列表、筛选、排序、删除、空列表提示、损坏文件标记 (#56-61)。
import { test, expect } from '@playwright/test'

// 辅助：Mock 回测历史 API 返回
function mockHistoryApi(
  page: any,
  records: any[],
) {
  return page.route('/api/backtest/history*', (route: any) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ records, total: records.length }),
    }),
  )
}

// 示例记录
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

const RECORD_CORRUPTED = {
  result_id: 'corrupted_file',
  strategy: '',
  start_date: '',
  end_date: '',
  total_return: null,
  max_drawdown: null,
  generated_at: '',
  is_corrupted: true,
}

test.describe('Feature #56: 回测历史列表', () => {
  test('历史列表区域可见', async ({ page }) => {
    await mockHistoryApi(page, [RECORD_A])
    await page.goto('/backtest')
    await expect(
      page.locator('[data-testid="backtest-history-list"]'),
    ).toBeVisible()
  })

  test('有记录时显示列表', async ({ page }) => {
    await mockHistoryApi(page, [RECORD_A, RECORD_B])
    await page.goto('/backtest')

    // 验证表格行存在
    await expect(page.locator('table')).toBeVisible()
    await expect(page.getByText('bbi_kdj')).toBeVisible()
    await expect(page.getByText('big_bullish')).toBeVisible()
  })
})

test.describe('Feature #57: 按策略筛选', () => {
  test('筛选控件可见', async ({ page }) => {
    await mockHistoryApi(page, [RECORD_A, RECORD_B])
    await page.goto('/backtest')
    await expect(
      page.locator('[data-testid="history-strategy-filter"]'),
    ).toBeVisible()
  })
})

test.describe('Feature #58: 按时间排序', () => {
  test('默认按执行时间降序显示', async ({ page }) => {
    // RECORD_B 的 generated_at 更新，应排在前面
    await mockHistoryApi(page, [RECORD_B, RECORD_A])
    await page.goto('/backtest')

    // 第一行应是 big_bullish（最新）
    const firstRow = page.locator('table tbody tr').first()
    await expect(firstRow).toContainText('big_bullish')
  })
})

test.describe('Feature #59: 删除回测记录', () => {
  test('点击删除弹出确认框', async ({ page }) => {
    await mockHistoryApi(page, [RECORD_A])
    await page.goto('/backtest')

    // 点击删除按钮
    const deleteBtn = page.locator(
      `[data-testid="delete-btn-${RECORD_A.result_id}"]`,
    )
    await expect(deleteBtn).toBeVisible()
    await deleteBtn.click()

    // 验证 Modal 确认框出现（Ant Design Modal.confirm 的内容区域）
    await expect(page.locator('.ant-modal-confirm-content')).toBeVisible()
  })

  test('确认删除后调用 API', async ({ page }) => {
    await mockHistoryApi(page, [RECORD_A])
    await page.goto('/backtest')

    // Mock DELETE API
    let deleteCalled = false
    await page.route(`/api/backtest/${RECORD_A.result_id}`, (route: any) => {
      if (route.request().method() === 'DELETE') {
        deleteCalled = true
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ deleted: true, result_id: RECORD_A.result_id }),
        })
      }
      return route.continue()
    })

    // 点击删除按钮
    await page.locator(`[data-testid="delete-btn-${RECORD_A.result_id}"]`).click()

    // 等待 Modal 出现后点击确认按钮（Modal.confirm 中的 OK 按钮）
    const confirmBtn = page.locator('.ant-modal-confirm-btns .ant-btn-dangerous')
    await expect(confirmBtn).toBeVisible()
    await confirmBtn.click()

    // 等待 API 调用
    await page.waitForTimeout(500)
    expect(deleteCalled).toBeTruthy()
  })
})

test.describe('Feature #60: 空列表提示', () => {
  test('无记录时显示提示', async ({ page }) => {
    await mockHistoryApi(page, [])
    await page.goto('/backtest')

    await expect(
      page.locator('[data-testid="empty-history"]'),
    ).toBeVisible()
    await expect(page.getByText('暂无历史回测记录')).toBeVisible()
  })
})

test.describe('Feature #61: 损坏文件', () => {
  test('损坏 JSON 显示标记', async ({ page }) => {
    await mockHistoryApi(page, [RECORD_CORRUPTED])
    await page.goto('/backtest')

    await expect(
      page.locator('[data-testid="corrupted-tag"]'),
    ).toBeVisible()
    await expect(page.getByText('数据损坏')).toBeVisible()
  })

  test('损坏记录有删除按钮', async ({ page }) => {
    await mockHistoryApi(page, [RECORD_CORRUPTED])
    await page.goto('/backtest')

    await expect(
      page.locator(`[data-testid="delete-btn-${RECORD_CORRUPTED.result_id}"]`),
    ).toBeVisible()
  })
})
