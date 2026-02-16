import { test, expect } from '@playwright/test'

test.describe('Feature #20: 选股页面策略多选列表', () => {
  test('策略列表以 checkbox 形式展示', async ({ page }) => {
    await page.goto('/selection')
    // 等待策略列表加载
    const selector = page.locator('[data-testid="strategy-selector"]')
    await expect(selector).toBeVisible()

    // 获取所有 checkbox（Ant Design 将 data-testid 传递给内部 input）
    const checkboxes = page.locator('[data-testid^="strategy-checkbox-"]')
    const count = await checkboxes.count()
    expect(count).toBeGreaterThan(0)
  })

  test('策略列表与 API 返回一致', async ({ page, request }) => {
    const apiResp = await request.get('/api/selection/strategies')
    const strategies = await apiResp.json()

    await page.goto('/selection')
    const selector = page.locator('[data-testid="strategy-selector"]')
    await expect(selector).toBeVisible()

    for (const s of strategies) {
      const checkbox = page.locator(`[data-testid="strategy-checkbox-${s.name}"]`)
      await expect(checkbox).toBeAttached()
    }
  })

  test('enabled=true 的策略默认选中', async ({ page, request }) => {
    const apiResp = await request.get('/api/selection/strategies')
    const strategies = await apiResp.json()
    const enabledNames = strategies.filter((s: any) => s.enabled).map((s: any) => s.name)

    await page.goto('/selection')
    const selector = page.locator('[data-testid="strategy-selector"]')
    await expect(selector).toBeVisible()

    for (const name of enabledNames) {
      // Ant Design Checkbox: data-testid 在 input 上，input 有 checked 属性
      const checkbox = page.locator(`[data-testid="strategy-checkbox-${name}"]`)
      await expect(checkbox).toBeChecked()
    }
  })

  test('super_b1 默认未选中', async ({ page }) => {
    await page.goto('/selection')
    const selector = page.locator('[data-testid="strategy-selector"]')
    await expect(selector).toBeVisible()

    const checkbox = page.locator('[data-testid="strategy-checkbox-super_b1"]')
    await expect(checkbox).not.toBeChecked()
  })
})

test.describe('Feature #22: 复权方式下拉框', () => {
  test('复权方式下拉框存在且包含三个选项', async ({ page }) => {
    await page.goto('/selection')
    const selectEl = page.locator('[data-testid="adjust-select"]')
    await expect(selectEl).toBeVisible()

    // 点击展开下拉框
    await selectEl.click()

    // 验证三个选项（使用 dropdown 容器限定范围）
    const dropdown = page.locator('.ant-select-dropdown')
    await expect(dropdown.getByText('前复权')).toBeVisible()
    await expect(dropdown.getByText('后复权')).toBeVisible()
    await expect(dropdown.getByText('不复权')).toBeVisible()
  })

  test('默认值为前复权', async ({ page }) => {
    await page.goto('/selection')
    const selectEl = page.locator('[data-testid="adjust-select"]')
    await expect(selectEl).toBeVisible()
    // Ant Design Select 的选中值显示
    await expect(selectEl).toContainText('前复权')
  })
})

test.describe('Feature #23: 按钮禁用状态', () => {
  test('取消所有策略后按钮禁用', async ({ page }) => {
    await page.goto('/selection')
    const selector = page.locator('[data-testid="strategy-selector"]')
    await expect(selector).toBeVisible()

    // 找到所有已选中的 checkbox 并取消（点击其父 label）
    const allCheckboxInputs = page.locator('[data-testid^="strategy-checkbox-"]')
    const count = await allCheckboxInputs.count()
    for (let i = 0; i < count; i++) {
      const input = allCheckboxInputs.nth(i)
      if (await input.isChecked()) {
        // 点击 checkbox 的父级 label（ant-checkbox-wrapper）
        await input.locator('..').locator('..').click()
      }
    }

    // 验证按钮禁用
    const button = page.locator('[data-testid="run-selection-button"]')
    await expect(button).toBeDisabled()
  })

  test('选中策略后按钮恢复可用', async ({ page }) => {
    await page.goto('/selection')
    const selector = page.locator('[data-testid="strategy-selector"]')
    await expect(selector).toBeVisible()

    // 先全部取消
    const allCheckboxInputs = page.locator('[data-testid^="strategy-checkbox-"]')
    const count = await allCheckboxInputs.count()
    for (let i = 0; i < count; i++) {
      const input = allCheckboxInputs.nth(i)
      if (await input.isChecked()) {
        await input.locator('..').locator('..').click()
      }
    }

    // 验证禁用
    const button = page.locator('[data-testid="run-selection-button"]')
    await expect(button).toBeDisabled()

    // 选中第一个（点击 wrapper label）
    const firstInput = allCheckboxInputs.first()
    await firstInput.locator('..').locator('..').click()

    // 验证恢复
    await expect(button).toBeEnabled()
  })
})

test.describe('Feature #21: 日期选择器默认最近交易日', () => {
  test('日期选择器存在且有默认值', async ({ page }) => {
    await page.goto('/selection')
    const datePicker = page.locator('[data-testid="date-picker"]')
    await expect(datePicker).toBeVisible()

    // 等待 DatePicker 加载完成（dateLoading=false 后才渲染 DatePicker）
    const input = datePicker.locator('input')
    await expect(input).toBeVisible({ timeout: 10000 })

    // 默认值应为 API 返回的 latest_trading_date（非空）
    const value = await input.inputValue()
    expect(value).toBeTruthy()
    // 格式应为 YYYY-MM-DD
    expect(value).toMatch(/^\d{4}-\d{2}-\d{2}$/)
  })

  test('日期选择器默认值与 API 的 latest_trading_date 一致', async ({ page, request }) => {
    const apiResp = await request.get('/api/dashboard/overview')
    const overview = await apiResp.json()
    const expectedDate = overview.latest_trading_date

    if (expectedDate) {
      await page.goto('/selection')
      const datePicker = page.locator('[data-testid="date-picker"]')
      const input = datePicker.locator('input')
      await expect(input).toBeVisible({ timeout: 10000 })
      const value = await input.inputValue()
      expect(value).toBe(expectedDate)
    }
  })
})
