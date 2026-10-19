import { test, expect } from './fixtures';

test('login HTML, GET logout inofensivo, POST protegido e refresh React', async ({ page, context }, info) => {
  await page.goto('/login');
  await page.locator('[name="usuario"]').fill('preview');
  await page.locator('[name="senha"]').fill('preview-local');
  await page.getByRole('button', { name: /Entrar no Sistema/ }).click();
  await expect(page).toHaveURL(process.env.MAPSCOUT_INTERFACE_PRINCIPAL === 'react' ? /\/legado$/ : /\/$/);
  await page.goto('/logout');
  await expect(page.getByRole('heading', { name: 'Encerrar sessao?' })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  expect((await page.request.get('/api/v1/sessao')).status()).toBe(200);
  await page.screenshot({ path: `test-results/logout-${info.project.name}.png`, fullPage: true });
  expect((await page.request.post('/logout', { headers: { Origin: 'https://evil.example' } })).status()).toBe(403);
  expect((await page.request.get('/api/v1/sessao')).status()).toBe(200);
  await page.locator('form[action="/logout"]').last().getByRole('button', { name: 'Sair', exact: true }).click();
  await expect(page).toHaveURL(/\/login$/);
  expect((await page.request.get('/api/v1/sessao')).status()).toBe(401);
  expect((await context.cookies()).some((c) => c.name === 'mapscout_session')).toBe(false);
  await page.goto('/app/leads/preview-8?cidade=Campinas');
  await page.getByLabel('Usuário').fill('preview');
  await page.getByLabel('Senha').fill('preview-local');
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Empresa de teste 08', exact: true })).toBeVisible();
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Empresa de teste 08', exact: true })).toBeVisible();
  await page.getByRole('link', { name: 'Voltar à lista' }).click();
  await expect(page.getByLabel('Cidade')).toHaveValue('Campinas');
});

test('limite compartilhado HTML/REST, sem retry automatico no React', async ({ page, request }) => {
  const headers = { Origin: 'http://127.0.0.1:8765' };
  for (let i = 0; i < 10; i++) {
    const response = i % 2
      ? await request.post('/login', { headers, form: { usuario: 'preview', senha: 'errada' } })
      : await request.post('/api/v1/login', { headers, data: { usuario: 'preview', senha: 'errada' } });
    expect(response.status()).toBe(401);
  }
  let attempts = 0;
  page.on('request', (r) => { if (r.url().endsWith('/api/v1/login')) attempts++; });
  await page.goto('/app/leads');
  await page.getByLabel('Usuário').fill('preview');
  await page.getByLabel('Senha').fill('preview-local');
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
  await expect(page.getByRole('alert')).toContainText('Muitas tentativas');
  await page.waitForTimeout(1500);
  expect(attempts).toBe(1);
});
