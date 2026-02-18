// ABOUTME: E2E 测试 - 策略配置页面卡片展示和启用/禁用状态 (#75)。
import { test, expect } from '@playwright/test'

test.describe('Feature #75: 策略配置页面', () => {
  test('页面以卡片形式展示所有策略', async ({ page }) => {
    await page.goto('/strategy-config')
    await expect(page.locator('[data-testid="strategy-config-page"]')).toBeVisible()

    // 验证策略卡片数量 >= 5
    const cards = page.locator('[data-testid^="strategy-card-"]')
    await expect(cards.first()).toBeVisible()
    const count = await cards.count()
    expect(count).toBeGreaterThanOrEqual(5)
  })

  test('每个卡片包含策略名称和描述', async ({ page }) => {
    await page.goto('/strategy-config')
    const bbiCard = page.locator('[data-testid="strategy-card-bbi_kdj"]')
    await expect(bbiCard).toBeVisible()
    await expect(bbiCard).toContainText('少妇战法')
  })

  test('启用/禁用开关状态正确', async ({ page }) => {
    await page.goto('/strategy-config')

    // bbi_kdj: enabled = true → 开关打开
    const bbiSwitch = page.locator('[data-testid="strategy-switch-bbi_kdj"]')
    await expect(bbiSwitch).toBeVisible()
    await expect(bbiSwitch).toHaveAttribute('aria-checked', 'true')

    // super_b1: enabled = false → 开关关闭
    const superSwitch = page.locator('[data-testid="strategy-switch-super_b1"]')
    await expect(superSwitch).toBeVisible()
    await expect(superSwitch).toHaveAttribute('aria-checked', 'false')
  })

  test('disabled 策略显示禁用标签', async ({ page }) => {
    await page.goto('/strategy-config')
    const tag = page.locator('[data-testid="strategy-enabled-tag-super_b1"]')
    await expect(tag).toBeVisible()
    await expect(tag).toContainText('已禁用')
  })

  test('参数预览区可见', async ({ page }) => {
    await page.goto('/strategy-config')
    const paramsArea = page.locator('[data-testid="strategy-params-bbi_kdj"]')
    await expect(paramsArea).toBeVisible()
    await expect(paramsArea).toContainText('j_threshold')
  })
})
