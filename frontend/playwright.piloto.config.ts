import { defineConfig, devices } from '@playwright/test';

const baseURL = process.env.MAPSCOUT_PILOTO_URL;
const spki = process.env.MAPSCOUT_PILOTO_SPKI;
const outputDir = process.env.MAPSCOUT_PILOTO_RESULTS_DIR || './piloto-results';
if (!baseURL || new URL(baseURL).hostname !== '127.0.0.2' || new URL(baseURL).protocol !== 'https:') {
  throw new Error('Real artificial HTTPS stack on 127.0.0.2 required');
}
if (!spki || !process.env.NODE_EXTRA_CA_CERTS || !['consulta', 'qualificacao'].includes(process.env.MAPSCOUT_PILOTO_MODE || '')) {
  throw new Error('Specific artificial CA, leaf SPKI and restricted mode required');
}

export default defineConfig({
  testDir: './e2e/piloto',
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 90_000,
  expect: { timeout: process.env.MAPSCOUT_CLOUD_ARTIFICIAL === '1' ? 15_000 : 5_000 },
  outputDir,
  reporter: [['list'], ['json', { outputFile: `${outputDir}/results.json` }]],
  use: {
    baseURL,
    channel: process.env.MAPSCOUT_BROWSER_CHANNEL,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    // Trust only this artificial leaf in Chromium. API requests use the run CA.
    launchOptions: { args: [`--ignore-certificate-errors-spki-list=${spki}`] },
  },
  projects: [
    { name: 'desktop', use: { ...devices['Desktop Chrome'] } },
    { name: 'mobile', use: { ...devices['iPhone 13'], defaultBrowserType: 'chromium' } },
  ],
});
