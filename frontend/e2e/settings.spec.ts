import { test, expect, type Page } from './fixtures';

async function login(page: Page) {
  await page.goto('/app/configuracoes');
  await page.getByLabel('Usuário').fill('preview');
  await page.getByLabel('Senha').fill('preview-local');
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Configurações e automações', exact: true })).toBeVisible();
}

test('configuracoes reais, confirmacao, parcial, coordenacao e refresh/login', async ({ page }, info) => {
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  let posts = 0;
  page.on('request', (request) => { if (request.method() === 'POST' && request.url().includes('/automacoes/')) posts++; });
  await login(page);
  await expect(page.getByRole('table')).toBeVisible();
  await expect(page.getByText('24 horas', { exact: true })).toBeVisible();
  await expect(page.getByText('12 horas', { exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Iniciar varredura' })).toHaveCount(0);
  const monitor = page.getByRole('region', { name: 'Monitor de sites fora do ar (nivel 2)', exact: true });
  await monitor.getByRole('button', { name: 'Executar agora' }).click();
  await page.getByRole('button', { name: 'Cancelar execução' }).click();
  expect(posts).toBe(0);
  await monitor.getByRole('button', { name: 'Executar agora' }).click();
  await page.getByRole('button', { name: 'Confirmar execução', exact: true }).click();
  await expect(page.getByText(/Aguardando conclusão no servidor/)).toBeVisible();
  await expect.poll(async () => (await (await page.request.get('/api/v1/automacoes')).json()).rotinas[1].execucao !== null).toBe(true);
  const runningId = (await (await page.request.get('/api/v1/automacoes')).json()).rotinas[1].execucao.execucao_id;
  const conflict = await page.request.post('/api/v1/enriquecimentos', { data: { limite: 1 }, headers: { Origin: new URL(page.url()).origin } });
  expect(conflict.status()).toBe(409);
  await expect.poll(async () => (await (await page.request.get('/api/v1/automacoes')).json()).rotinas[1].ultimo_resultado?.execucao_id).toBe(runningId);
  await expect(monitor.getByText('Parcialmente concluído', { exact: true })).toBeVisible({ timeout: 15000 });
  const data = (await (await page.request.get('/api/v1/automacoes')).json()).rotinas[1].ultimo_resultado;
  expect(data.execucao_id).toBe(runningId);
  await expect(monitor.getByText(`Execução ${runningId} · Manual`)).toBeVisible();
  expect(data.falhas).toBe(1); expect(data.itens_processados).toBeGreaterThan(0);
  expect((await (await page.request.get('/api/v1/operacoes')).json()).operacao.leads_alterados).toContain('preview-2');
  const lead = (await (await page.request.get('/api/v1/leads/preview-2')).json());
  expect(lead.presence_evidence).toContain('Reanalise controlada');
  await page.reload();
  await expect(monitor.getByText(`Execução ${data.execucao_id} · Manual`)).toBeVisible();
  await page.getByRole('button', { name: 'Sair', exact: true }).click();
  await page.getByLabel('Usuário').fill('preview');
  await page.getByLabel('Senha').fill('preview-local');
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
  await expect(page).toHaveURL(/\/app\/configuracoes$/);
  await expect(monitor.getByText('Parcialmente concluído', { exact: true })).toBeVisible();
  expect(posts).toBe(1);
  await page.screenshot({ path: `test-results/settings-${info.project.name}.png`, fullPage: true });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  expect(errors).toEqual([]);
});

test('execucao real concluida com resposta perdida nao e repetida automaticamente', async ({ page }) => {
  await login(page);
  let id = ''; let posts = 0;
  await page.route('**/api/v1/automacoes/conformidade_google/executar', async (route) => {
    posts++;
    const response = await route.fetch();
    expect(response.status()).toBe(200);
    id = (await response.json()).execucao_id;
    await route.abort('failed');
  });
  const routine = page.getByRole('region', { name: 'Verificacao de dados antigos (refresh pendente)', exact: true });
  await routine.getByRole('button', { name: 'Executar agora' }).click();
  await page.getByRole('button', { name: 'Confirmar execução', exact: true }).click();
  await expect(page.getByText('Resposta não confirmada. A rotina pode ter concluído no servidor.')).toBeVisible();
  await expect(routine.getByText(`Execução ${id} · Manual`)).toBeVisible();
  await expect(routine.getByRole('button', { name: 'Executar agora' })).toBeDisabled();
  await page.getByRole('button', { name: 'Verificar estado antes de repetir' }).click();
  await expect(page.getByText('Resposta não confirmada. A rotina pode ter concluído no servidor.')).toHaveCount(0);
  expect(posts).toBe(1);
  await page.reload();
  await expect(routine.getByText(`Execução ${id} · Manual`)).toBeVisible();
  expect(posts).toBe(1);
});
