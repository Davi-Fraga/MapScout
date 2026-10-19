import { defineConfig, devices } from '@playwright/test';

const url = process.env.MAPSCOUT_INFRA_URL;
const pin = process.env.MAPSCOUT_TLS_SPKI;
if (!['https://localhost:8443', 'https://localhost:11443'].includes(url || '') || !pin || !process.env.NODE_EXTRA_CA_CERTS) {
  throw new Error('Use apenas o proxy TLS descartavel e o certificado de teste explicito.');
}

export default defineConfig({
  testDir: './infra-e2e', fullyParallel: false, workers: 1,
  outputDir: process.env.MAPSCOUT_INFRA_RESULTS || 'infra-results',
  use: { baseURL: url, trace: 'retain-on-failure',
    channel: process.env.MAPSCOUT_BROWSER_CHANNEL,
    launchOptions: { args: [`--ignore-certificate-errors-spki-list=${pin}`] },
  },
  projects: [{ name: 'desktop', use: { ...devices['Desktop Chrome'] } },
    { name: 'mobile', use: { ...devices['iPhone 13'], defaultBrowserType: 'chromium' } }],
});
