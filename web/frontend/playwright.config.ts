import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './e2e',
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  reporter: 'html',
  timeout: 60000,
  use: {
    baseURL: 'http://127.0.0.1:18066',
    trace: 'on-first-retry',
    navigationTimeout: 30000,
  },
  webServer: {
    command: 'cd ../.. && uv run python -m mytrading web --no-open --port 18066',
    url: 'http://127.0.0.1:18066/api/health',
    reuseExistingServer: !process.env.CI,
    timeout: 30000,
  },
  projects: [
    {
      name: 'default',
      testIgnore: /selection-run\.spec\.ts/,
      fullyParallel: true,
      workers: process.env.CI ? 1 : 2,
    },
    {
      name: 'selection-run',
      testMatch: /selection-run\.spec\.ts/,
      fullyParallel: false,
      workers: 1,
      dependencies: ['default'],
    },
  ],
})
