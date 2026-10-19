import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  testIgnore: '**/piloto/**',
  testDir: './e2e', fullyParallel: false, workers: 1,
  use: { baseURL: 'http://127.0.0.1:8765', trace: 'retain-on-failure', channel: process.env.MAPSCOUT_BROWSER_CHANNEL },
  projects: [{ name: 'desktop', use: { ...devices['Desktop Chrome'] } },
    { name: 'mobile', use: { ...devices['iPhone 13'], defaultBrowserType: 'chromium' } }],
  webServer: {
    command: `${process.env.MAPSCOUT_PYTHON || (process.platform === 'win32' ? '..\\.venv\\Scripts\\python.exe' : '../.venv/bin/python')} ../scripts/preview_frontend.py --port 8765`,
    url: 'http://127.0.0.1:8765/health', reuseExistingServer: false,
  },
});
