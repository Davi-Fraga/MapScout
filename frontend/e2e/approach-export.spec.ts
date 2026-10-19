import { test, expect } from './fixtures';
import { readFile } from 'node:fs/promises';

test('abordagem explicita, copiar, WhatsApp seguro e exportacao consentida de todos os filtrados', async ({ page, context }, info) => {
  const index = info.project.name === 'desktop' ? 41 : 42;
  const blockedIndex = info.project.name === 'desktop' ? 43 : 44;
  const params = new URLSearchParams({ busca: 'Empresa de teste 4', cidade: 'Campinas', status_lead: 'novo', min_score: '0', ordenacao: 'nome_asc', pagina: String(index - 39), limite: '1' });
  const errors: string[] = [];
  const external: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  page.on('request', (request) => { if (!request.url().startsWith('http://127.0.0.1:8765')) external.push(request.url()); });
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  await page.goto(`/app/leads?${params}`);
  await page.getByLabel('Usuário').fill('preview');
  await page.getByLabel('Senha').fill('preview-local');
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
  await expect(page.locator('tbody .company-link')).toHaveText(`Empresa de teste ${index}`);
  const listUrl = page.url();
  const block = await page.request.post(`/api/v1/leads/preview-${blockedIndex}/block`, { data: { confirmar: true }, headers: { Origin: new URL(page.url()).origin } });
  expect(block.status()).toBe(201);
  await page.locator('tbody .company-link').click();
  const initial = await page.request.get(`/api/v1/leads/preview-${index}/abordagem`);
  expect(initial.status()).toBe(200);
  const initialData = await initial.json();
  if (!initialData.abordagem) {
    await expect(page.getByText(initialData.estado === 'cache_invalido'
      ? 'O cache existente está incompatível ou não passou pela validação. Uma nova geração é necessária.'
      : 'Nenhuma abordagem válida disponível.')).toBeVisible();
    await page.getByRole('button', { name: 'Gerar / obter abordagem' }).click();
    await expect(page.getByText('Abordagem recém-gerada.')).toBeVisible();
  } else {
    await expect(page.getByText('Abordagem recuperada de cache válido.')).toBeVisible();
  }
  const current = (await (await page.request.get(`/api/v1/leads/preview-${index}/abordagem`)).json());
  expect(current.estado).toBe('cache_valido');
  const whatsapp = page.getByRole('link', { name: 'Abrir WhatsApp' });
  await expect(whatsapp).toHaveAttribute('href', current.whatsapp_url);
  expect(new URL(current.whatsapp_url).hostname).toBe('wa.me');
  await expect(whatsapp).toHaveAttribute('rel', 'noopener noreferrer');
  await page.getByRole('button', { name: 'Copiar WhatsApp' }).click();
  await expect(page.getByText('Texto copiado.')).toBeVisible();
  const copied = await page.evaluate(() => navigator.clipboard.readText());
  expect(copied.replace(/\r\n/g, '\n')).toBe(current.abordagem.mensagem_whatsapp);
  await page.locator('.approach-section').screenshot({ path: `test-results/approach-${info.project.name}.png` });
  await page.reload();
  await expect(page.getByText('Abordagem recuperada de cache válido.')).toBeVisible();
  await page.getByRole('link', { name: 'Voltar à lista' }).click();
  await expect(page).toHaveURL(listUrl);
  await expect(page.locator('tbody tr')).toHaveCount(1);
  await page.getByRole('button', { name: 'Exportar resultados' }).click();
  await expect(page.getByRole('dialog', { name: 'Exportar leads' })).toBeVisible();
  await expect(page.getByText('Bloqueados, excluídos')).toBeVisible();
  const preview = await page.request.get(`/api/v1/exportacoes/previa?${params}`);
  const counts = await preview.json();
  expect(counts.elegiveis).toBeGreaterThan(1);
  expect(counts.bloqueados).toBeGreaterThan(0);
  const denied = await page.request.post('/api/v1/exportacoes', { headers: { Origin: new URL(page.url()).origin }, data: { filtros: counts.filtros, formato: 'json' } });
  expect(denied.status()).toBe(counts.sem_abordagem > 0 ? 409 : 200);
  if (counts.sem_abordagem > 0) {
    await expect(page.getByRole('button', { name: 'Baixar arquivo' })).toBeDisabled();
    await page.getByRole('dialog').getByRole('checkbox', { name: /Autorizo gerar/ }).check();
  }
  await page.getByLabel('Formato').selectOption('json');
  await page.getByRole('dialog').screenshot({ path: `test-results/export-preview-${info.project.name}.png` });
  const downloaded = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Baixar arquivo' }).click();
  const download = await downloaded;
  expect(download.suggestedFilename()).toBe('leads_mapscout.json');
  const path = await download.path();
  const records = JSON.parse(await readFile(path!, 'utf8')) as Array<{ Nome: string }>;
  expect(records).toHaveLength(counts.elegiveis);
  expect(records.some((record) => record.Nome === `Empresa de teste ${blockedIndex}`)).toBe(false);
  expect(records.every((record) => record.Nome.startsWith('Empresa de teste 4'))).toBe(true);
  await expect(page.getByText(/Download iniciado/)).toBeVisible();
  await expect(page).toHaveURL(listUrl);
  await page.getByRole('button', { name: 'Fechar exportação' }).click();
  await page.reload();
  await expect(page.locator('tbody .company-link')).toHaveText(`Empresa de teste ${index}`);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  expect(external).toEqual([]);
  expect(errors).toEqual([]);
});
