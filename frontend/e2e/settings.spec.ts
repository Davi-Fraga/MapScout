import { test, expect, type Page } from './fixtures';

async function login(page: Page) {
  await page.goto('/app/configuracoes');
  await page.getByLabel('Usuário').fill('preview');
  await page.getByLabel('Senha').fill('preview-local');
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Configurações e automações', exact: true })).toBeVisible();
}

test('configuracoes reais com scheduler desativado apos refresh e login', async ({ page }, info) => {
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  let posts = 0;
  page.on('request', (request) => { if (request.method() === 'POST' && request.url().includes('/automacoes/')) posts++; });
  await login(page);
  await expect(page.getByRole('table')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Iniciar varredura' })).toHaveCount(0);
  const monitor = page.getByRole('region', { name: 'Monitor de sites fora do ar (nivel 2)', exact: true });
  await expect(monitor.getByRole('button', { name: 'Executar agora' })).toBeDisabled();
  const state = (await (await page.request.get('/api/v1/automacoes')).json());
  expect(state.scheduler_estado).toBe('parado');
  expect(state.rotinas.every((routine: { registrada: boolean; execucao: unknown; ultimo_resultado: unknown }) => !routine.registrada && routine.execucao === null && routine.ultimo_resultado === null)).toBe(true);
  await page.reload();
  await expect(monitor.getByRole('button', { name: 'Executar agora' })).toBeDisabled();
  await page.getByRole('button', { name: 'Sair', exact: true }).click();
  await page.getByLabel('Usuário').fill('preview');
  await page.getByLabel('Senha').fill('preview-local');
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
  await expect(page).toHaveURL(/\/app\/configuracoes$/);
  await expect(monitor.getByRole('button', { name: 'Executar agora' })).toBeDisabled();
  expect(posts).toBe(0);
  await page.screenshot({ path: `test-results/settings-${info.project.name}.png`, fullPage: true });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  expect(errors).toEqual([]);
});

test('scheduler desativado recusa execucao por REST mesmo com confirmacao', async ({ page }) => {
  await login(page);
  const state = (await (await page.request.get('/api/v1/automacoes')).json());
  for (const id of ['conformidade_google', 'rechecar_sites_caidos']) {
    const response = await page.request.post(`/api/v1/automacoes/${id}/executar`, {
      headers: { Origin: new URL(page.url()).origin }, data: { confirmar: true, processo_id: state.processo_id },
    });
    expect(response.status()).toBe(503);
  }
  const routine = page.getByRole('region', { name: 'Verificacao de dados antigos (refresh pendente)', exact: true });
  await expect(routine.getByRole('button', { name: 'Executar agora' })).toBeDisabled();
  await page.reload();
  const after = (await (await page.request.get('/api/v1/automacoes')).json());
  expect(after.rotinas.every((item: { execucao: unknown; ultimo_resultado: unknown }) => item.execucao === null && item.ultimo_resultado === null)).toBe(true);
});
