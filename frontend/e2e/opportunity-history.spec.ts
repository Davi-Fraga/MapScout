import { test, expect } from './fixtures';

test('qualificacao/resultados: commit perdido, refresh, recibo, correcao, anulacao e retorno', async ({ page }, info) => {
  test.setTimeout(90_000);
  const index = info.project.name === 'desktop' ? 42 : 32;
  const leadId = `preview-${index}`;
  const origin = 'http://127.0.0.1:8765';
  await page.goto('/app/leads?cidade=Campinas&nivel=2&ordenacao=nome_asc&pagina=1&limite=50');
  await page.getByLabel('Usuário').fill('preview');
  await page.getByLabel('Senha').fill('preview-local');
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
  await page.getByRole('link', { name: `Empresa de teste ${index}`, exact: true }).click();
  const section = page.locator('.opportunities-section');
  const assessment = await page.request.post(`/api/v1/leads/${leadId}/oportunidades/avaliar`, { data: { confirmar: true }, headers: { Origin: origin } });
  expect(assessment.status()).toBe(200);
  const id = (await assessment.json()).oportunidades[0].id;
  const path = `/api/v1/oportunidades/${id}`;
  await page.reload();
  const tracking = section.locator('.opportunity-tracking');
  await expect(tracking.getByText('Não avaliada humanamente')).toBeVisible();
  const before = await (await page.request.get(`/api/v1/leads/${leadId}`)).json();
  let posts = 0;
  let uuid = '';
  await page.route(`**/oportunidades/${id}/revisoes`, async route => {
    posts++;
    uuid = route.request().postDataJSON().request_id;
    const response = await route.fetch();
    expect(response.status()).toBe(200);
    await route.abort('failed');
  });
  const review = tracking.getByRole('form', { name: 'Registrar decisão humana' });
  await review.getByLabel('Decisão').selectOption('confirmada');
  await review.getByLabel('Observação obrigatória').fill('<script>alert(1)</script> Verificação manual do cadastro');
  await review.getByLabel('Confirmo esta declaração manual').check();
  await review.getByRole('button', { name: 'Registrar decisão humana' }).click();
  await expect(tracking.getByRole('button', { name: 'Consultar ação pendente' })).toBeVisible();
  await page.reload();
  await expect(tracking.getByRole('button', { name: 'Consultar ação pendente' })).toBeVisible();
  expect(posts).toBe(1);
  const stored = await page.evaluate(() => Object.keys(sessionStorage).filter(key => key.startsWith('mapscout-opportunity-pending:')).map(key => JSON.parse(sessionStorage.getItem(key)!)));
  expect(stored).toEqual([{ request_id: uuid, opportunity_id: id, tipo: 'revisoes' }]);
  await tracking.getByRole('button', { name: 'Consultar ação pendente' }).click();
  await expect(tracking.getByText('Registro confirmado no servidor.')).toBeVisible();
  await page.unroute(`**/oportunidades/${id}/revisoes`);
  expect((await (await page.request.get(`${path}/acompanhamento`)).json()).revisoes.total).toBe(1);
  expect(await tracking.locator('script, img').count()).toBe(0);
  const eventForm = tracking.getByRole('form', { name: 'Registrar evento comercial' });
  await eventForm.getByLabel('Evento').selectOption('negocio_fechado');
  await eventForm.getByLabel('Observação obrigatória').fill('Aceite manual do serviço de revisão de link; sem comprovação de pagamento');
  await eventForm.getByLabel('Confirmo esta declaração manual').check();
  await eventForm.getByRole('button', { name: 'Registrar evento comercial' }).click();
  await expect(eventForm.getByText('Registro salvo no servidor.')).toBeVisible();
  let state = await (await page.request.get(`${path}/acompanhamento`)).json();
  const eventId = state.eventos.items[0].id;
  const reviewId = state.revisoes.items[0].id;
  await tracking.getByRole('button', { name: `Corrigir #${reviewId}`, exact: true }).first().click();
  const correction = tracking.getByRole('form', { name: 'Confirmar correção' });
  await correction.getByLabel('Decisão').selectOption('insuficiente');
  await correction.getByLabel('Motivo da correção').fill('Verificação não foi suficiente');
  await correction.getByLabel('Confirmo esta declaração manual').check();
  await correction.getByRole('button', { name: 'Confirmar correção' }).click();
  await expect(tracking.locator('p > strong').filter({ hasText: /^Insuficiente$/ })).toBeVisible();
  // Commercial and review IDs are table-local; scope the event history.
  const eventHistory = tracking.locator('div').filter({ has: page.getByRole('heading', { name: /Histórico de resultados/ }) }).last();
  await eventHistory.getByRole('button', { name: `Anular #${eventId}`, exact: true }).click();
  const annul = tracking.getByRole('form', { name: 'Confirmar anulação' });
  await annul.getByLabel('Motivo da anulação').fill('Aceite registrado por engano no teste');
  await annul.getByLabel('Confirmo esta declaração manual e sua anulação auditável').check();
  await annul.getByRole('button', { name: 'Confirmar anulação' }).click();
  await expect(tracking.getByText(/Anulação/, { exact: false }).first()).toBeVisible();
  await page.reload();
  state = await (await page.request.get(`${path}/acompanhamento`)).json();
  expect(state.revisoes.total).toBe(2);
  expect(state.eventos.total).toBe(2);
  expect(state.qualificacao.decisao).toBe('insuficiente');
  expect(state.eventos.items.filter((item: { vigente: boolean }) => item.vigente)).toHaveLength(0);
  const after = await (await page.request.get(`/api/v1/leads/${leadId}`)).json();
  expect(after.status_lead).toBe(before.status_lead);
  expect(after.score).toBe(before.score);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await tracking.screenshot({ path: `test-results/qualification-${info.project.name}.png` });
  // More than one page: projection stays authoritative outside the loaded page.
  for (let index = 0; index < 26; index++) {
    const response = await page.request.post(`${path}/revisoes`, { headers: { Origin: origin }, data: {
      confirmar: true, request_id: crypto.randomUUID(), contexto: state.contexto,
      decisao: 'insuficiente', observacao: `Revisão paginada artificial ${index}`,
    } });
    expect(response.status()).toBe(200);
  }
  await page.reload();
  await tracking.getByRole('button', { name: 'Próxima página de revisoes' }).click();
  await expect(tracking.getByText('Página 2 de 2', { exact: true })).toBeVisible();
  await expect(tracking.getByText('Página 1 de 1', { exact: true })).toBeVisible();
  // Existing scheduler, controlled enrichment mock: no new diagnostic or network.
  const automations = await (await page.request.get('/api/v1/automacoes')).json();
  const monitor = await page.request.post('/api/v1/automacoes/rechecar_sites_caidos/executar', {
    headers: { Origin: origin }, data: { confirmar: true, processo_id: automations.processo_id },
  });
  expect(monitor.status()).toBe(200);
  await expect(tracking.getByText('Sem decisão humana atual', { exact: true })).toBeVisible({ timeout: 15_000 });
  await section.getByRole('button', { name: 'Reavaliar dados registrados' }).click();
  const fresh = section.locator('.opportunity-tracking').first();
  await expect(fresh.getByText('Não avaliada humanamente', { exact: true })).toBeVisible();
  const newAssessment = await (await page.request.get(`/api/v1/leads/${leadId}/oportunidades`)).json();
  expect(newAssessment.oportunidades[0].id).not.toBe(id);
  await section.getByRole('button', { name: 'Histórico de oportunidades' }).click();
  await section.getByLabel('Avaliação anterior').selectOption(String(id));
  const historical = section.locator('.opportunity-tracking').last();
  await expect(historical.getByText('Sem decisão humana atual', { exact: true })).toBeVisible();
  await historical.getByText(`Evidências originais · assessment #${state.assessment_id}`, { exact: true }).click();
  await expect(historical.getByText('https://example.com', { exact: true })).toBeVisible();
  const previous = (await (await page.request.get(`${path}/acompanhamento`)).json()).revisoes.items[0];
  await historical.getByRole('button', { name: `Corrigir #${previous.id}`, exact: true }).click();
  const oldCorrection = historical.getByRole('form', { name: 'Confirmar correção' });
  await oldCorrection.getByLabel('Motivo da correção').fill('Correção auditável de declaração histórica');
  await oldCorrection.getByLabel(`Confirmo atribuição ao assessment histórico #${state.assessment_id}`).check();
  await oldCorrection.getByLabel('Confirmo esta declaração manual').check();
  await oldCorrection.getByRole('button', { name: 'Confirmar correção' }).click();
  await expect(historical.getByRole('form', { name: 'Confirmar correção' })).toHaveCount(0);
  expect((await (await page.request.get(`${path}/acompanhamento`)).json()).qualificacao).toBeNull();
  await page.getByRole('link', { name: 'Voltar à lista' }).click();
  await expect(page).toHaveURL(/cidade=Campinas.*nivel=2.*ordenacao=nome_asc.*pagina=1/);
  // Logout removes only local pending IDs, never saved server history.
  await page.evaluate(({ id }) => sessionStorage.setItem(`mapscout-opportunity-pending:preview:${id}`, JSON.stringify({ request_id: crypto.randomUUID(), opportunity_id: id, tipo: 'eventos' })), { id });
  await page.getByRole('button', { name: 'Sair', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Entrar', exact: true })).toBeVisible();
  expect(await page.evaluate(() => Object.keys(sessionStorage).filter(key => key.startsWith('mapscout-opportunity-pending:')))).toHaveLength(0);
});
