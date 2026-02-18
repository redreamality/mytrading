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

test.describe('Feature #77: 策略参数 Schema 渲染', () => {
  test('点击编辑参数按钮展开参数编辑面板', async ({ page }) => {
    await page.goto('/strategy-config')

    // 点击 bbi_kdj 卡片的编辑参数按钮
    const editBtn = page.locator('[data-testid="edit-params-btn-bbi_kdj"]')
    await expect(editBtn).toBeVisible()
    await editBtn.click()

    // 参数编辑面板可见
    const editorPanel = page.locator('[data-testid="param-editor-panel-bbi_kdj"]')
    await expect(editorPanel).toBeVisible({ timeout: 5000 })
  })

  test('参数编辑器根据 schema 渲染控件', async ({ page }) => {
    await page.goto('/strategy-config')

    await page.locator('[data-testid="edit-params-btn-bbi_kdj"]').click()
    const editor = page.locator('[data-testid="param-editor-bbi_kdj"]')
    await expect(editor).toBeVisible({ timeout: 5000 })

    // 验证 j_threshold 参数输入控件存在
    await expect(page.locator('[data-testid="param-input-j_threshold"]')).toBeVisible()
  })
})

test.describe('Feature #78: 保存策略配置', () => {
  test('开关可操作并调用 PUT API', async ({ page }) => {
    await page.goto('/strategy-config')

    // 拦截 PUT 请求
    let putCalled = false
    await page.route('/api/strategies/bbi_kdj', async route => {
      if (route.request().method() === 'PUT') {
        putCalled = true
        const body = JSON.parse(route.request().postData() || '{}')
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            name: 'bbi_kdj',
            description: '少妇战法',
            enabled: body.enabled ?? true,
            params: {},
          }),
        })
      } else {
        await route.continue()
      }
    })

    // 点击 bbi_kdj 开关
    const bbiSwitch = page.locator('[data-testid="strategy-switch-bbi_kdj"]')
    await bbiSwitch.click()

    // 验证 PUT 被调用
    expect(putCalled).toBe(true)
  })

  test('保存参数按钮在无变更时禁用', async ({ page }) => {
    await page.goto('/strategy-config')

    await page.locator('[data-testid="edit-params-btn-bbi_kdj"]').click()
    await expect(page.locator('[data-testid="param-editor-bbi_kdj"]')).toBeVisible({ timeout: 5000 })

    // 保存按钮应为 disabled
    const saveBtn = page.locator('[data-testid="save-params-bbi_kdj"]')
    await expect(saveBtn).toBeDisabled()
  })
})
