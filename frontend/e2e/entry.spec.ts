import { test, expect } from './fixtures';

test('entrada selecionada, bookmarks normalizados e painel anterior protegido', async ({ page, request }) => {
  const react = process.env.MAPSCOUT_INTERFACE_PRINCIPAL === 'react';
  const root = await request.get('/', { maxRedirects: 0 });
  expect(root.status()).toBe(303);
  expect(root.headers().location).toBe(react ? '/app' : '/login');
  await page.goto('/app/leads?cidade=Campinas&limite=1&pagina=2');
  await page.getByLabel('Usuário').fill('preview');
  await page.getByLabel('Senha').fill('preview-local');
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
  await expect(page.locator('tbody tr')).toHaveCount(1);
  await expect(page.getByRole('link', { name: 'Painel anterior' })).toHaveAttribute('href', '/legado');
  expect((await page.request.get('/legado')).status()).toBe(200);
  expect((await page.request.get('/?next=https://evil.invalid', { maxRedirects: 0 })).status()).toBe(422);
  if (react) {
    await page.goto('/?cidade=%20Campinas%20&pagina=2&limite=1');
    await expect(page).toHaveURL(/\/app\/leads\?cidade=Campinas&pagina=2&limite=1$/);
    await expect(page.locator('tbody tr')).toHaveCount(1);
    await page.reload();
    await expect(page.getByLabel('Cidade')).toHaveValue('Campinas');
  }
  await page.getByRole('link', { name: 'Painel anterior' }).click();
  await expect(page).toHaveURL(/\/legado$/);
  await expect(page.locator('.nav-links a').first()).toHaveAttribute('href', '/legado');
});
