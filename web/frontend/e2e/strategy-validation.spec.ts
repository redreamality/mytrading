// ABOUTME: E2E 测试 - 策略参数校验红色提示 (#79)。
import { test, expect } from '@playwright/test'

// Mock schema 带有 min/max 约束，便于测试校验逻辑
const MOCK_SCHEMA = {
  name: 'bbi_kdj',
  params: [
    { name: 'j_threshold', type: 'int', default: -5, min: -10, max: 100, step: 1, description: '' },
    { name: 'bbi_min_window', type: 'int', default: 90, min: 1, max: 500, step: 1, description: '' },
  ],
}

test.describe('Feature #79: 参数校验', () => {
  test.beforeEach(async ({ page }) => {
    // Mock schema API 返回带 min/max 的参数
    await page.route('**/api/strategies/bbi_kdj/schema', route => {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(MOCK_SCHEMA),
      })
    })
  })

  test('超出 min 范围时显示红色错误', async ({ page }) => {
    await page.goto('/strategy-config')

    // 展开 bbi_kdj 参数编辑
    const editBtn = page.locator('[data-testid="edit-params-btn-bbi_kdj"]')
    await expect(editBtn).toBeVisible()
    await editBtn.click()
    await expect(page.locator('[data-testid="param-editor-bbi_kdj"]')).toBeVisible({ timeout: 5000 })

    // 定位 j_threshold 输入框
    const paramField = page.locator('[data-testid="param-field-j_threshold"]')
    await expect(paramField).toBeVisible()
    const input = paramField.locator('input[role="spinbutton"]')
    await expect(input).toBeVisible()

    // 输入超出 min(-10) 范围的值
    await input.click()
    await input.fill('-20')
    await page.click('body')

    // 验证错误提示
    await expect(page.locator('[data-testid="param-error-j_threshold"]')).toBeVisible({ timeout: 3000 })
    await expect(page.locator('[data-testid="param-error-j_threshold"]')).toContainText('不能小于')
  })

  test('超出 max 范围时显示红色错误', async ({ page }) => {
    await page.goto('/strategy-config')

    await page.locator('[data-testid="edit-params-btn-bbi_kdj"]').click()
    await expect(page.locator('[data-testid="param-editor-bbi_kdj"]')).toBeVisible({ timeout: 5000 })

    const paramField = page.locator('[data-testid="param-field-j_threshold"]')
    await expect(paramField).toBeVisible()
    const input = paramField.locator('input[role="spinbutton"]')
    await expect(input).toBeVisible()

    // 输入超出 max(100) 范围的值
    await input.click()
    await input.fill('150')
    await page.click('body')

    await expect(page.locator('[data-testid="param-error-j_threshold"]')).toBeVisible({ timeout: 3000 })
    await expect(page.locator('[data-testid="param-error-j_threshold"]')).toContainText('不能大于')
  })

  test('参数校验失败时保存按钮禁用', async ({ page }) => {
    await page.goto('/strategy-config')

    await page.locator('[data-testid="edit-params-btn-bbi_kdj"]').click()
    await expect(page.locator('[data-testid="param-editor-bbi_kdj"]')).toBeVisible({ timeout: 5000 })

    const paramField = page.locator('[data-testid="param-field-j_threshold"]')
    await expect(paramField).toBeVisible()
    const input = paramField.locator('input[role="spinbutton"]')
    await expect(input).toBeVisible()

    // 输入超出 max(100) 范围的值
    await input.click()
    await input.fill('9999')
    await page.click('body')

    // 验证保存按钮被禁用
    const saveBtn = page.locator('[data-testid="save-params-bbi_kdj"]')
    await expect(saveBtn).toBeDisabled()
  })
})
