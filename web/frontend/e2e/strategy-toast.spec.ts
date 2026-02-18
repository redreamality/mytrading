// ABOUTME: E2E 测试 - 策略参数保存成功 Toast 提示 (#80)。
import { test, expect } from '@playwright/test'

test.describe('Feature #80: 保存成功 Toast', () => {
  test('保存参数后显示成功提示', async ({ page }) => {
    // Mock PUT API 以避免修改真实数据
    await page.route('/api/strategies/bbi_kdj', route => {
      if (route.request().method() === 'PUT') {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            name: 'bbi_kdj',
            description: '少妇战法',
            enabled: true,
            params: { j_threshold: 25 },
          }),
        })
      }
      return route.continue()
    })

    await page.goto('/strategy-config')

    // 展开参数编辑
    const editBtn = page.locator('[data-testid="edit-params-btn-bbi_kdj"]')
    await expect(editBtn).toBeVisible()
    await editBtn.click()
    await expect(page.locator('[data-testid="param-editor-bbi_kdj"]')).toBeVisible({ timeout: 5000 })

    // 修改参数值
    const paramField = page.locator('[data-testid="param-field-j_threshold"]')
    await expect(paramField).toBeVisible()
    const input = paramField.locator('input[role="spinbutton"]')
    await expect(input).toBeVisible()

    await input.click()
    await input.fill('25')
    await page.click('body') // 触发 blur 确保 onChange

    // 点击保存
    const saveBtn = page.locator('[data-testid="save-params-bbi_kdj"]')
    await expect(saveBtn).toBeEnabled({ timeout: 3000 })
    await saveBtn.click()

    // 验证 Toast 成功提示
    await expect(page.locator('.ant-message-success')).toBeVisible({ timeout: 5000 })
  })
})
