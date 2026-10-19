import { afterEach, expect, it, vi } from 'vitest';
import { allowedReviewDestination, allowedReviewRequest, loginDestination, resolveReviewMode } from './review-mode';
import { api } from './api/client';
import { leadReturn } from './queries/kanban';

afterEach(() => { document.head.querySelectorAll('meta[name="mapscout-modo-revisao"]').forEach(tag => tag.remove()); vi.unstubAllGlobals(); });
function mode(value: string) { const meta = document.createElement('meta'); meta.name = 'mapscout-modo-revisao'; meta.content = value; document.head.append(meta); }

it('requires exactly one valid production bootstrap marker, with test-only compatibility', () => {
  expect(resolveReviewMode(document, 'production')).toBeNull();
  expect(resolveReviewMode(document, 'development')).toBeNull();
  expect(resolveReviewMode(document, 'test')).toBe('desativado');
  mode('invalid'); expect(resolveReviewMode(document, 'test')).toBeNull();
  document.head.querySelector('meta')!.remove();
  for (const value of ['desativado', 'consulta', 'qualificacao'] as const) {
    mode(value); expect(resolveReviewMode(document, 'production')).toBe(value); document.head.querySelector('meta')!.remove();
  }
  mode('consulta'); mode('desativado'); expect(resolveReviewMode(document, 'production')).toBeNull();
});

it.each(['/operacoes', '/', '/kanban', '/leads', '/legado', '//example.test', 'https://example.test', '/leads/..', '/leads/a%2fb', '/leads/a%252fb', '/leads/a%41', '/leads/a\\b', '/leads/%zz', '/leads/a#hash'])('rejects unsafe or operational login destination %s', value => {
  mode('consulta'); expect(allowedReviewDestination(value)).toBe(false); expect(loginDestination(value)).toBe('/oportunidades');
});

it('preserves permitted catalog/lead context and restricted catalog return only', () => {
  mode('qualificacao');
  const destination = '/leads/artificial?origem=oportunidades&oportunidade=1&cidade=Teste&pagina=2';
  expect(loginDestination(destination)).toBe(destination);
  expect(loginDestination('/oportunidades?cidade=Teste&pagina=2')).toBe('/oportunidades?cidade=Teste&pagina=2');
  expect(leadReturn('?origem=lote&lote=fb39a810-fb6d-448d-a511-34a3f13e03d4').to).toBe('/oportunidades');
  expect(leadReturn('').to).toBe('/oportunidades');
  expect(leadReturn('?origem=oportunidades&cidade=Teste&pagina=2&oportunidade=1').to).toContain('/oportunidades?cidade=Teste&pagina=2');
});

it.each(['consulta', 'qualificacao'])('blocks forbidden reads and mutations before fetch in %s', async value => {
  mode(value); const fetch = vi.fn(); vi.stubGlobal('fetch', fetch);
  for (const path of ['/operacoes', '/dashboard', '/leads', '/leads/a/notas', '/leads/a/block', '/leads/a/abordagem', '/oportunidades/1/abordagem', '/leads/a/relatos/recibos/uuid']) {
    await expect(api(path)).rejects.toMatchObject({ status: 403 });
  }
  for (const path of ['/leads/a/status', '/leads/a/oportunidades/avaliar', '/relatos/1/avaliar', '/oportunidades/1/eventos', '/leads/a/relatos', '/oportunidades/avaliacoes/lotes']) {
    await expect(api(path, { method: 'POST' })).rejects.toMatchObject({ status: 403 });
  }
  expect(fetch).not.toHaveBeenCalled();
  expect(allowedReviewRequest('/oportunidades/1/revisoes', 'POST')).toBe(value === 'qualificacao');
  for (const path of ['/sessao', '/oportunidades?pagina=2', '/leads/a', '/leads/a/oportunidades', '/leads/a/oportunidades/historico', '/leads/a/relatos', '/oportunidades/1/acompanhamento', '/relatos/1', '/relatos/1/historico', '/relatos/1/avaliacao']) expect(allowedReviewRequest(path, 'GET')).toBe(true);
  expect(allowedReviewRequest('/login', 'POST')).toBe(true);
  expect(allowedReviewRequest('/logout', 'POST')).toBe(true);
  expect(allowedReviewRequest('/sessao', 'HEAD')).toBe(false);
});

it('retains normal requests and normal default destination', () => {
  mode('desativado'); expect(loginDestination(null)).toBe('/'); expect(allowedReviewRequest('/operacoes', 'POST')).toBe(true);
});

it('freezes the bootstrap mode before mounting components', async () => {
  vi.resetModules();
  const isolated = await import('./review-mode');
  mode('consulta'); expect(isolated.initializeReviewMode()).toBe('consulta');
  document.head.querySelector('meta')!.setAttribute('content', 'desativado');
  expect(isolated.reviewMode()).toBe('consulta');
  expect(isolated.allowedReviewRequest('/operacoes', 'GET')).toBe(false);
});
