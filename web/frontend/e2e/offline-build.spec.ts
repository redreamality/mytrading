// ABOUTME: E2E 测试 - 离线可用验证，确保构建产物无外部 CDN 引用 (#142)。
import { test, expect } from '@playwright/test'
import * as fs from 'fs'
import * as path from 'path'
import { fileURLToPath } from 'url'

// ESM 模块中 __dirname 不可用，需通过 import.meta.url 手动构造
const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)

/** 外部 CDN 域名关键词列表。 */
const CDN_PATTERNS = [
  'cdn.jsdelivr.net',
  'cdnjs.cloudflare.com',
  'unpkg.com',
  'cdn.bootcdn.net',
  'cdn.staticfile.org',
  'fonts.googleapis.com',
  'fonts.gstatic.com',
  'ajax.googleapis.com',
]

test.describe('Feature #142: 离线可用（无 CDN）', () => {
  test('index.html 不包含外部 CDN 引用', async ({ page }) => {
    const response = await page.goto('/')
    expect(response?.status()).toBe(200)

    const html = await page.content()
    for (const cdn of CDN_PATTERNS) {
      expect(html).not.toContain(cdn)
    }
  })

  test('所有资源引用为相对路径', async ({ page }) => {
    await page.goto('/')
    const html = await page.content()

    // script 标签的 src 不应包含 http:// 或 https://
    const scriptSrcs = await page.locator('script[src]').evaluateAll((scripts) =>
      scripts.map((s) => s.getAttribute('src')).filter(Boolean),
    )
    for (const src of scriptSrcs) {
      expect(src).not.toMatch(/^https?:\/\//)
    }

    // link 标签的 href 不应包含外部 URL（排除 data: 和 blob:）
    const linkHrefs = await page.locator('link[href]').evaluateAll((links) =>
      links.map((l) => l.getAttribute('href')).filter(Boolean),
    )
    for (const href of linkHrefs) {
      if (href && !href.startsWith('data:') && !href.startsWith('blob:')) {
        expect(href).not.toMatch(/^https?:\/\//)
      }
    }
  })

  test('package.json 无 CDN 相关外部依赖', async () => {
    // 检查 package.json 不包含 CDN 相关配置
    const pkgPath = path.resolve(__dirname, '../package.json')
    const pkgContent = fs.readFileSync(pkgPath, 'utf-8')

    for (const cdn of CDN_PATTERNS) {
      expect(pkgContent).not.toContain(cdn)
    }
  })

  test('页面在无网络请求外部资源时仍可渲染', async ({ page }) => {
    // 拦截所有外部请求（非 127.0.0.1），确认页面不依赖它们
    const externalRequests: string[] = []
    page.on('request', (req) => {
      const url = req.url()
      if (!url.includes('127.0.0.1') && !url.startsWith('data:')) {
        externalRequests.push(url)
      }
    })

    await page.goto('/dashboard')
    await page.waitForLoadState('networkidle')

    // 不应有外部请求
    expect(externalRequests.length).toBe(0)
  })
})
