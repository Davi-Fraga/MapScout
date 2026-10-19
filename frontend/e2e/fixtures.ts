import { test as base, expect, type Page } from '@playwright/test';

export const test = base.extend<{ isolatedLoginWindow: void }>({
  isolatedLoginWindow: [async ({ request, context, baseURL }, use) => {
    await request.get('/__preview__/reset-login');
    await context.route('**/*', (route) => {
      const url = new URL(route.request().url());
      return url.origin === new URL(baseURL!).origin ? route.continue() : route.abort();
    });
    await use();
  }, { auto: true }],
});
export { expect, type Page };
