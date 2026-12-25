import { defineConfig, devices } from '@playwright/test'

// `make web-end-to-end` gives each worktree its own port, so their runs do not meet.
const port = Number(process.env.WEB_E2E_PORT || 4173)

export default defineConfig({
  testDir: './e2e',
  forbidOnly: !!process.env.CI,
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  use: { baseURL: `http://localhost:${port}` },
  webServer: {
    command: `npx vite preview --port ${port} --strictPort`,
    url: `http://localhost:${port}`,
    reuseExistingServer: false,
  },
})
