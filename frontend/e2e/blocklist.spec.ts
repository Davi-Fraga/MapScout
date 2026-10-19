import { test, expect } from './fixtures';

test('opt-out confirmado persiste e retorno mantem contexto sem retirar registro da base', async ({ page }, info) => {
  const index = info.project.name === 'desktop' ? 51 : 52;
  const params = new URLSearchParams({ busca: 'Empresa de teste 5', cidade: 'Campinas', status_lead: 'novo', min_score: '0', ordenacao: 'nome_asc', pagina: String(index - 49), limite: '1' });
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  await page.goto(`/app/leads?${params}`);
  await page.getByLabel('Usuário').fill('preview');
  await page.getByLabel('Senha').fill('preview-local');
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
  await expect(page.locator('tbody .company-link')).toHaveText(`Empresa de teste ${index}`);
  const listUrl = page.url();
  const prepared = await page.request.post('/api/v1/exportacoes', {
    headers: { Origin: new URL(page.url()).origin },
    data: { filtros: {}, formato: 'csv', gerar_abordagens: true, max_geracoes: 61 },
  });
  expect(prepared.status()).toBe(200);
  const before = await page.request.get('/__preview__/export');
  expect(before.status()).toBe(200);
  expect(await before.text()).toContain(`Empresa de teste ${index}`);
  await page.locator('tbody .company-link').click();
  const detailUrl = page.url();
  const trigger = page.getByRole('button', { name: 'Bloquear / opt-out' });
  await trigger.click();
  await expect(page.getByRole('dialog', { name: 'Confirmar opt-out' })).toBeVisible();
  await expect(page.getByText(/Domínio de plataforma compartilhada/)).toBeVisible();
  await page.getByRole('button', { name: 'Cancelar', exact: true }).click();
  await expect(page.getByRole('dialog')).not.toBeVisible();
  await expect(trigger).toBeFocused();
  expect((await (await page.request.get(`/api/v1/leads/preview-${index}/block`)).json()).bloqueado).toBe(false);
  await trigger.click();
  await page.getByRole('dialog').screenshot({ path: `test-results/block-confirm-${info.project.name}.png` });
  await page.getByRole('button', { name: 'Confirmar bloqueio' }).click();
  await expect(page.getByText('Bloqueio registrado.', { exact: true })).toBeVisible();
  await expect(trigger).toBeDisabled();
  const blocked = await page.request.get(`/api/v1/leads/preview-${index}/block`);
  expect(blocked.status()).toBe(200);
  const data = await blocked.json();
  expect(data.bloqueado).toBe(true);
  expect(data.identificadores.dominio_aplicavel).toBe(false);
  expect(data.registro.motivo).toBe('Opt-out pelo painel web');
  const exported = await page.request.get('/__preview__/export');
  expect(exported.status()).toBe(200);
  expect(await exported.text()).not.toContain(`Empresa de teste ${index}`);
  expect(await exported.text()).toContain('Empresa de teste 49');
  await page.reload();
  await expect(page).toHaveURL(detailUrl);
  await expect(page.locator('.block-notice')).toContainText('Bloqueado para exportação');
  await expect(trigger).toBeDisabled();
  await page.locator('.block-section').screenshot({ path: `test-results/block-state-${info.project.name}.png` });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.getByRole('link', { name: 'Voltar à lista' }).click();
  await expect(page).toHaveURL(listUrl);
  await expect(page.locator('tbody tr')).toHaveCount(1);
  await expect(page.locator('tbody .blocked-label')).toHaveText('Bloqueado para exportação');
  expect(errors).toEqual([]);
});
