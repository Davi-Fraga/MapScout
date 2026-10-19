import { test, expect } from './fixtures';

test('relatos: resposta perdida, avaliação explícita, histórico e catálogo contextual', async ({ page, context }, info) => {
  test.setTimeout(120_000);
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  page.on('dialog', dialog => void dialog.accept());
  await page.goto('/app/leads?cidade=ProcessoTeste&ordenacao=nome_asc&pagina=1');
  await page.getByLabel('Usuário').fill('preview');
  await page.getByLabel('Senha').fill('preview-local');
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Sair', exact: true })).toBeVisible();
  const origin = new URL(page.url()).origin;
  const post = async (path: string, data: unknown) => {
    const response = await page.request.post(path, { headers: { Origin: origin }, data });
    expect(response.ok()).toBe(true);
    return response.json();
  };
  expect((await page.request.post('/__preview__/processos/iniciar', { headers: { Origin: origin } })).status()).toBe(204);
  try {
    await page.reload();
    await page.getByRole('link', { name: 'Processo teste 00', exact: true }).click();
    const section = page.locator('.process-evidence-section');
    await section.getByRole('button', { name: 'Novo relato', exact: true }).click();
    const form = section.getByRole('form', { name: 'Registrar relato', exact: true });
    await form.getByLabel('Processo ou atividade relatada').fill('Conferência manual de pedidos');
    await form.getByLabel('Necessidade relatada', { exact: true }).fill('<img onerror=alert(1)> Relato artificial de sistema');
    await form.getByLabel('Serviço candidato').selectOption('sistema_personalizado');
    await form.getByRole('checkbox', { name: /Confirmo esta declaração/ }).check();
    let posts = 0;
    await page.route('**/api/v1/leads/processo-teste-00/relatos', async route => {
      posts++;
      const response = await route.fetch();
      expect(response.status()).toBe(201);
      await route.abort('failed');
    });
    await form.getByRole('button', { name: 'Salvar relato', exact: true }).click();
    await expect(section.getByText('Ação pendente de confirmação. Nenhum reenvio automático.')).toBeVisible();
    await page.reload();
    await expect(section.getByRole('button', { name: 'Consultar recibo do relato' })).toBeVisible();
    expect(posts).toBe(1);
    const storage = await page.evaluate(() => JSON.stringify(sessionStorage));
    expect(storage).not.toContain('Conferência');
    expect(storage).not.toContain('onerror');
    await page.unroute('**/api/v1/leads/processo-teste-00/relatos');
    await section.getByRole('button', { name: 'Consultar recibo do relato' }).click();
    await expect(section.getByText('Registro confirmado no servidor.', { exact: true })).toBeVisible();
    await section.getByRole('button', { name: 'Avaliar relato explicitamente' }).click();
    await expect(section.getByText('Avaliação do relato atual', { exact: true })).toBeVisible();
    expect(await section.locator('img, script').count()).toBe(0);
    await section.getByRole('button', { name: 'Obter abordagem da oportunidade' }).click();
    const draft = section.getByLabel('Rascunho WhatsApp');
    await expect(draft).toContainText('');
    expect(await draft.inputValue()).toContain('declaracao da empresa');
    expect(await draft.inputValue()).toContain('data da conversa desconhecida');
    await section.getByRole('button', { name: 'Copiar WhatsApp' }).click();
    await expect(section.getByText('Texto da oportunidade copiado.', { exact: true })).toBeVisible();
    const whatsapp = new URL((await section.getByRole('link', { name: 'Abrir WhatsApp' }).getAttribute('href'))!);
    expect(whatsapp.searchParams.get('text')).toContain('declaracao da empresa');
    const revision = (await (await page.request.get('/api/v1/leads/processo-teste-00/relatos')).json()).items[0];
    const assessment = await (await page.request.get(`/api/v1/relatos/${revision.raiz_id}/avaliacao`)).json();
    const opportunity = assessment.oportunidades[0].id;
    const trackingPath = `/api/v1/oportunidades/${opportunity}/acompanhamento`;
    const before = await (await page.request.get(trackingPath)).json();
    expect(before.eventos.total).toBe(0);
    const reviewForm = section.getByRole('form', { name: 'Registrar decisão humana', exact: true });
    await reviewForm.getByRole('combobox', { name: 'Decisão', exact: true }).selectOption('confirmada');
    await reviewForm.getByLabel('Observação obrigatória').fill('Relato artificial confirmado manualmente');
    await reviewForm.getByRole('checkbox').check();
    await reviewForm.getByRole('button', { name: 'Registrar decisão humana', exact: true }).click();
    await expect(section.getByText('Relato artificial confirmado manualmente', { exact: false }).first()).toBeVisible();
    const eventForm = section.getByRole('form', { name: 'Registrar evento comercial', exact: true });
    await eventForm.getByRole('combobox', { name: 'Canal', exact: true }).selectOption('telefone');
    await eventForm.getByLabel('Observação obrigatória').fill('Contato artificial declarado manualmente');
    await eventForm.getByRole('checkbox').check();
    await eventForm.getByRole('button', { name: 'Registrar evento comercial', exact: true }).click();
    await expect.poll(async () => (await (await page.request.get(trackingPath)).json()).eventos.total).toBe(1);
    const original = revision.conteudo;
    const corrected = await post(`/api/v1/relatos/${revision.raiz_id}/revisoes`, {
      request_id: crypto.randomUUID(), operacao: 'corrigir', alvo_id: revision.id, contexto: revision.contexto,
      confirmar_declaracao: true, motivo: 'Correção artificial', conteudo: { ...original, necessidade_relatada: 'Necessidade revisada' },
    });
    await post(`/api/v1/relatos/${revision.raiz_id}/avaliar`, { confirmar: true, revisao_id: corrected.id, contexto: corrected.contexto });
    const current = await (await page.request.get(`/api/v1/relatos/${revision.raiz_id}/avaliacao`)).json();
    const newTracking = await (await page.request.get(`/api/v1/oportunidades/${current.oportunidades[0].id}/acompanhamento`)).json();
    expect(newTracking.qualificacao).toBeNull();
    expect((await (await page.request.get(trackingPath)).json()).atual).toBe(false);
    for (let i = 0; i < 30; i++) {
      const lead = `processo-teste-${String(i).padStart(2, '0')}`;
      const row = await post(`/api/v1/leads/${lead}/relatos`, { request_id: crypto.randomUUID(), confirmar_declaracao: true, operacao: 'registrar', conteudo: { ...original, processo: `Processo independente ${i}`, necessidade_relatada: 'Sistema relatado para conferência' } });
      await post(`/api/v1/relatos/${row.raiz_id}/avaliar`, { confirmar: true, revisao_id: row.id, contexto: row.contexto });
    }
    expect((await (await page.request.get('/api/v1/leads/processo-teste-00')).json()).status_lead).toBe('novo');
    await page.reload();
    await page.getByRole('link', { name: 'Voltar à lista' }).click();
    await expect(page).toHaveURL(/cidade=ProcessoTeste.*ordenacao=nome_asc.*pagina=1/);
    await page.goto('/app/oportunidades?origem_evidencia=relato_humano&servico=sistema_personalizado&cidade=ProcessoTeste&pagina=2');
    await expect(page.getByRole('status').filter({ hasText: '31 oportunidades' })).toBeVisible();
    await page.locator('.discovery-row').first().getByRole('link', { name: 'Examinar evidências' }).click();
    await page.reload();
    await expect(section.getByText('Avaliação do relato atual', { exact: true })).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    await section.screenshot({ path: `test-results/process-${info.project.name}.png` });
    await page.getByRole('link', { name: 'Voltar às oportunidades' }).click();
    await expect(page).toHaveURL(/origem_evidencia=relato_humano.*servico=sistema_personalizado.*pagina=2/);
  } finally {
    expect((await page.request.post('/__preview__/processos/limpar', { headers: { Origin: origin }, timeout: 5000 })).status()).toBe(204);
  }
});
