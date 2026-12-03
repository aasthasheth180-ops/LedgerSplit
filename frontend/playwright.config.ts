
import { defineConfig, devices } from '@playwright/test'

export default defineConfig({
  testDir: './e2e',

  fullyParallel: false,
  workers: 1,
  retries: 0,

  timeout: 60_000,

  expect: {
    timeout: 30_000,
  },

  reporter: 'list',

  use: {
    baseURL: process.env.TEST_BROWSER_BASE_URL ?? 'http://localhost:8081',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },

  projects: [
    {
      name: 'chromium',
      use: {
        ...devices['Desktop Chrome'],
      },
    },
  ],
})
