import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './e2e',
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  workers: process.env.CI ? 1 : undefined,
  reporter: 'html',
  use: {
    baseURL: 'http://127.0.0.1:18066',
    trace: 'on-first-retry',
  },
  webServer: {
    command: 'cd ../.. && uv run python -m mytrading web --no-open --port 18066',
    url: 'http://127.0.0.1:18066/api/health',
    reuseExistingServer: !process.env.CI,
    timeout: 30000,
  },
})
