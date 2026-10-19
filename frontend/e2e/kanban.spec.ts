import { test, expect, type Page } from './fixtures';

async function login(page: Page, path: string) {
  await page.goto(path);
  await page.getByLabel('Usuário').fill('preview');
  await page.getByLabel('Senha').fill('preview-local');
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Kanban', exact: true })).toBeVisible();
}

test('kanban paginado: login, filtros, detalhe, refresh, retorno e status confirmado', async ({ page }, info) => {
  const errors: string[] = []; page.on('pageerror', (error) => errors.push(error.message));
  await login(page, '/app/kanban?busca=Empresa%20de%20teste&cidade=Campinas&ordenacao=nome_asc');
  const before = await (await page.request.get('/api/v1/kanban?busca=Empresa%20de%20teste&cidade=Campinas&ordenacao=nome_asc')).json();
  expect(before.colunas[0].total).toBeGreaterThan(25);
  await expect(page.locator('.kanban-column')).toHaveCount(6);
  await expect(page.locator('#kanban-novo .kanban-count')).toHaveText(String(before.colunas[0].total));
  await expect(page.locator('#kanban-novo .kanban-card')).toHaveCount(25);
  await page.getByRole('button', { name: 'Próxima página: Novo', exact: true }).click();
  await expect(page).toHaveURL(/pagina_novo=2/);
  await expect(page.locator('#kanban-novo .pagination')).toContainText('Página 2');
  await expect(page.locator('#kanban-contatado .pagination')).toContainText('Página 1');
  const url = page.url();
  const link = page.locator('#kanban-novo .company').first();
  const href = (await link.getAttribute('href'))!;
  const id = decodeURIComponent(href.split('/leads/')[1].split('?')[0]);
  const original = await (await page.request.get(`/api/v1/leads/${encodeURIComponent(id)}`)).json();
  await link.click();
  await expect(page.getByRole('heading', { name: original.display_name, exact: true })).toBeVisible();
  await page.reload();
  await expect(page.getByRole('heading', { name: original.display_name, exact: true })).toBeVisible();
  await page.getByRole('link', { name: 'Voltar ao Kanban' }).click();
  await expect(page).toHaveURL(url);
  await expect(page.locator('#kanban-novo .pagination')).toContainText('Página 2');
  const card = page.getByRole('article', { name: original.display_name, exact: true });
  await card.getByLabel('Status desejado').selectOption('contatado');
  await card.getByRole('button', { name: 'Salvar status' }).click();
  await expect(page.locator('#kanban-novo .kanban-count')).toHaveText(String(before.colunas[0].total - 1));
  await expect(page.locator('#kanban-contatado .kanban-count')).toHaveText(String(before.colunas[1].total + 1));
  expect((await (await page.request.get(`/api/v1/leads/${encodeURIComponent(id)}`)).json()).status_lead).toBe('contatado');
  await expect(page).toHaveURL(url);
  const current = await (await page.request.get(`/api/v1/kanban?${new URL(url).searchParams}`)).json();
  const ids = current.colunas.flatMap((column: { items: { place_id: string }[] }) => column.items.map((lead) => lead.place_id));
  expect(new Set(ids).size).toBe(ids.length);
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: `test-results/kanban-${info.project.name}.png` });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  if (info.project.name === 'mobile') {
    await page.getByLabel('Ir para coluna').selectOption('contatado');
    await expect(page.locator('#kanban-contatado')).toBeInViewport();
  } else {
    await page.getByRole('button', { name: 'Próximas colunas' }).click();
    await expect.poll(() => page.locator('.kanban-board').evaluate((element) => element.scrollLeft)).toBeGreaterThan(0);
  }
  await page.reload();
  await expect(page.locator('#kanban-novo .pagination')).toContainText('Página 2');
  const restored = await page.request.patch(`/api/v1/leads/${encodeURIComponent(id)}/status`, { data: { status_lead: original.status_lead }, headers: { Origin: 'http://127.0.0.1:8765' } });
  expect(restored.ok()).toBe(true);
  expect(errors).toEqual([]);
});

test('pagina esvaziada, blocklist e operacoes atualizam o quadro sem reload', async ({ page }, info) => {
  await login(page, '/app/kanban?busca=Empresa%20de%20teste%200&ordenacao=nome_asc&limite=1&pagina_novo=999');
  await expect(page.locator('#kanban-novo .pagination')).toContainText('Página 10 de 10');
  await expect(page).toHaveURL(/pagina_novo=10/);
  const card = page.getByRole('article', { name: 'Empresa de teste 09', exact: true });
  await card.getByLabel('Status desejado').selectOption('proposta');
  await card.getByRole('button', { name: 'Salvar status' }).click();
  await expect(page).toHaveURL(/pagina_novo=9/);
  await expect(page.locator('#kanban-novo .pagination')).toContainText('Página 9 de 9');
  await expect(page.locator('#kanban-proposta .kanban-count')).toHaveText('1');
  await page.request.patch('/api/v1/leads/preview-9/status', { data: { status_lead: 'novo' }, headers: { Origin: 'http://127.0.0.1:8765' } });
  const blockedName = info.project.name === 'desktop' ? 'Empresa de teste 00' : 'Empresa de teste 10';
  await page.goto(`/app/kanban?busca=${encodeURIComponent(blockedName)}`);
  await page.getByRole('link', { name: blockedName, exact: true }).click();
  await page.getByRole('button', { name: 'Bloquear / opt-out' }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Confirmar bloqueio' }).click();
  await expect(page.getByText('Bloqueio registrado.', { exact: true })).toBeVisible();
  await page.getByRole('link', { name: 'Voltar ao Kanban' }).click();
  await expect(page.getByRole('article').getByText('Bloqueado para exportação')).toBeVisible();
  const category = `Kanban ${info.project.name}`;
  await page.goto(`/app/kanban?busca=${encodeURIComponent(`Empresa operacional ${category}`)}`);
  await expect(page.locator('.kanban-card')).toHaveCount(0);
  const response = await page.request.post('/api/v1/varreduras', { data: { categoria: category, cidade: 'Campinas', raio_km: 1 }, headers: { Origin: 'http://127.0.0.1:8765' } });
  expect(response.ok()).toBe(true);
  await expect(page.getByRole('article', { name: `Empresa operacional ${category}`, exact: true })).toBeVisible({ timeout: 15000 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});
