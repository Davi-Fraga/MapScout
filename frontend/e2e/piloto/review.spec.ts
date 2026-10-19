import { test, expect } from '@playwright/test';

test('real restricted stack: review, context, history, denial, persistence and logout', async ({ page, context, baseURL }, info) => {
  const mode = process.env.MAPSCOUT_PILOTO_MODE!;
  const requests: { method: string; path: string }[] = [];
  const external: string[] = [];
  const errors: string[] = [];
  await context.route('**/*', route => {
    const url = new URL(route.request().url());
    if (url.origin !== new URL(baseURL!).origin) {
      external.push(url.href);
      return route.abort();
    }
    return route.continue();
  });
  page.on('pageerror', error => errors.push(error.message));
  page.on('request', request => {
    const url = new URL(request.url());
    requests.push({ method: request.method(), path: url.pathname });
  });
  const catalogPath = '/app/oportunidades?cidade=PilotoArtificial&ordenacao=nome_asc&pagina=1';
  await page.goto(catalogPath);
  await page.getByLabel('Usuário').fill(process.env.MAPSCOUT_PILOTO_USER!);
  await page.getByLabel('Senha').fill(process.env.MAPSCOUT_PILOTO_PASSWORD!);
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Oportunidades', exact: true })).toBeVisible();
  await page.getByRole('combobox', { name: 'Próximo passo', exact: true }).selectOption('qualificar');
  await page.getByRole('button', { name: 'Aplicar', exact: true }).click();
  await page.getByRole('button', { name: 'Próxima página', exact: true }).click();
  await expect(page.getByRole('status')).toContainText('Página 2');
  const catalogUrl = page.url();
  await expect(page.getByRole('link', { name: 'Examinar evidências' }).first()).toBeVisible();
  await page.getByRole('link', { name: 'Examinar evidências' }).first().click();
  await page.reload();
  await expect(page.getByRole('link', { name: 'Voltar às oportunidades' })).toBeVisible();
  await page.getByRole('link', { name: 'Voltar às oportunidades' }).click();
  await expect(page).toHaveURL(catalogUrl);
  await page.goBack();
  await expect(page.getByRole('link', { name: 'Voltar às oportunidades' })).toBeVisible();

  const index = info.project.name === 'desktop' ? '00' : '03';
  const assessment = await (await page.request.get(`/api/v1/leads/piloto-tech-${index}/oportunidades`)).json();
  const id = assessment.oportunidades[0].id;
  await page.goto(`/app/leads/piloto-tech-${index}?oportunidade=${id}`);
  const section = page.locator(`#oportunidade-${id}`);
  await expect(section).toBeVisible();
  const before = await (await page.request.get(`/api/v1/oportunidades/${id}/acompanhamento`)).json();
  const review = section.getByRole('form', { name: 'Registrar decisão humana' });
  if (mode === 'qualificacao') {
    await review.getByLabel('Decisão').selectOption('confirmada');
    await review.getByLabel('Observação obrigatória').fill(`ARTIFICIAL ${info.project.name}: revisão sem contato`);
    await review.getByLabel('Confirmo esta declaração manual').check();
    await review.getByRole('button', { name: 'Registrar decisão humana' }).click();
    await expect(review.getByText('Registro salvo no servidor.')).toBeVisible();
    await page.reload();
    const after = await (await page.request.get(`/api/v1/oportunidades/${id}/acompanhamento`)).json();
    expect(after.revisoes.total).toBe(before.revisoes.total + 1);
    expect(after.eventos.total).toBe(before.eventos.total);
  } else {
    await expect(review).toHaveCount(0);
  }
  for (const lead of ['piloto-tech-01', 'piloto-tech-02', 'piloto-human-00', 'piloto-human-01']) {
    await page.goto(`/app/leads/${lead}`);
    await expect(page.getByRole('link', { name: 'Voltar às oportunidades' })).toBeVisible();
    await page.reload();
    expect(await page.locator('a[href^="http"],a[href^="mailto:"],a[href^="tel:"]').count()).toBe(0);
    expect(await page.getByRole('form', { name: /Registrar evento comercial|Registrar relato/ }).count()).toBe(0);
    expect(await page.getByRole('button', { name: /Avaliar|Gerar abordagem|Copiar|WhatsApp/ }).count()).toBe(0);
    expect(await page.evaluate(() => Reflect.get(window, 'pilotoXss'))).toBeUndefined();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    await page.screenshot({ path: info.outputPath(`${mode}-${info.project.name}-${lead}.png`), fullPage: true });
  }
  const operational = requests.filter(request => /\/(operacoes|varreduras|enriquecimentos|configuracoes|automacoes|dashboard|abordagem|notas|eventos|avaliar|exportacoes)(\/|$)/.test(request.path));
  expect(operational).toEqual([]);
  expect(requests.filter(request => request.method === 'POST').every(request => request.path === '/api/v1/login' || (mode === 'qualificacao' && /^\/api\/v1\/oportunidades\/\d+\/revisoes$/.test(request.path)))).toBe(true);
  expect(external).toEqual([]);
  expect(errors).toEqual([]);
  const denied = await page.request.post('/api/v1/leads/piloto-tech-00/oportunidades/avaliar', { headers: { Origin: baseURL! }, data: { confirmar: true } });
  expect(denied.status()).toBe(403);
  // Push client-side forbidden history, then dispatch the browser event without a reload.
  await page.evaluate(() => { history.pushState({}, '', '/app/operacoes'); dispatchEvent(new PopStateEvent('popstate')); });
  await expect(page).toHaveURL(/\/app\/oportunidades/);
  await expect(page.getByRole('heading', { name: 'Oportunidades', exact: true })).toBeVisible();
  const direct = await page.request.get('/app/operacoes', { maxRedirects: 0 });
  expect(direct.status()).toBe(403);
  await page.getByRole('button', { name: 'Sair', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Entrar', exact: true })).toBeVisible();
  expect((await page.request.get('/api/v1/sessao')).status()).toBe(401);
  await info.attach('requests', { body: JSON.stringify({ requests, external, errors }, null, 2), contentType: 'application/json' });
});
