import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, useLocation } from 'react-router';
import { queryClient, type Lead } from '../../queries';
import { clearOpportunityPending } from '../../queries/opportunity-pending';
import { pendingBatch, storeBatch } from '../../queries/opportunity-batch';
import { LeadSelection } from './LeadSelection';
import { BatchReceipt } from './BatchReceipt';

const id = 'b0000000-0000-4000-8000-000000000001';
const lead = { place_id: 'a', display_name: 'Empresa A', cidade: 'Teste', score: 0, rating: null, user_rating_count: null, website_uri: null, presence_level: null, status_lead: 'novo', bloqueado: false } as Lead;
const coverage = { rules_version: 'opportunities-v2', total: 1, ausentes: [], contagens: { atual: 0, nunca_avaliado: 1, obsoleta: 0, incompativel: 0, bloqueados: 0, com_oportunidades: 0, sem_tipo_detectado: 0, inconclusivos: 0 }, elegiveis: { atual: 0 }, executavel: true, hash_previa: 'a'.repeat(64), limite: 100, items: [{ place_id: 'a', nome: 'Empresa A', estado: 'nunca_avaliado', bloqueado: false }] };
const receipt = { request_id: id, estado: 'concluido', total: 1, resolvidos: 1, pagina: 1, paginas: 1, contagens: { criada: 1 }, items: [{ place_id: 'a', estado: 'criada', assessment_id: 1, oportunidades: 1 }], processo_id: 'p', rules_version: 'opportunities-v2', leads_alterados: ['a'], oportunidades_afetadas: [1] };
const json = (value: unknown, status = 200) => new Response(JSON.stringify(value), { status });
beforeEach(() => {
  queryClient.clear(); queryClient.setDefaultOptions({ queries: { retry: false, staleTime: 30_000 } }); queryClient.setQueryData(['sessao'], { usuario: 'admin' }); sessionStorage.clear();
  Object.defineProperty(HTMLDialogElement.prototype, 'showModal', { configurable: true, value: function (this: HTMLDialogElement) { this.setAttribute('open', ''); } });
  Object.defineProperty(HTMLDialogElement.prototype, 'close', { configurable: true, value: function (this: HTMLDialogElement) { this.removeAttribute('open'); } });
});
afterEach(() => { cleanup(); queryClient.clear(); vi.unstubAllGlobals(); });
function Location() { return <span data-testid="location">{useLocation().pathname}{useLocation().search}</span>; }
function mount(component = <LeadSelection leads={[lead]} filters="cidade=Teste" context="cidade=Teste&pagina=2" />, url = '/leads?cidade=Teste') {
  return render(<QueryClientProvider client={queryClient}><MemoryRouter initialEntries={[url]}><Location />{component}</MemoryRouter></QueryClientProvider>);
}
async function confirm() {
  await screen.findByText(/1 empresas nos filtros/);
  await userEvent.click(screen.getByLabelText('Selecionar Empresa A'));
  await userEvent.click(screen.getByRole('button', { name: 'Avaliar selecionadas' }));
  await waitFor(() => expect((within(screen.getByRole('dialog')).getByRole('button', { name: 'Confirmar avaliacao' }) as HTMLButtonElement).disabled).toBe(false));
  await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Confirmar avaliacao' }));
}
it('previa e selecao nao iniciam POST; lista mantem score zero', async () => {
  const fetch = vi.fn().mockResolvedValue(json(coverage)); vi.stubGlobal('fetch', fetch); mount();
  await screen.findByText(/1 empresas nos filtros/);
  await userEvent.click(screen.getByRole('button', { name: 'Selecionar todos os filtrados' }));
  expect((screen.getByLabelText('Selecionar Empresa A') as HTMLInputElement).checked).toBe(true);
  expect(fetch.mock.calls.every(call => call[1]?.method !== 'POST')).toBe(true);
  expect(screen.getByText(/Sem tipo detectado nao significa/)).toBeTruthy();
});
it('mais de100 nao permite selecionar todos nem trunca silenciosamente', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(json({ ...coverage, total: 101, executavel: false, items: [], hash_previa: null }))); mount();
  await screen.findByText(/Mais de 100 resultados/);
  expect((screen.getByRole('button', { name: 'Selecionar todos os filtrados' }) as HTMLButtonElement).disabled).toBe(true);
});
it('confirmacao envia IDs e hash; sucesso mantem retorno contextual', async () => {
  let body: Record<string, unknown> = {};
  vi.stubGlobal('fetch', vi.fn(async (_url, opts) => { if (opts?.method === 'POST') { body = JSON.parse(opts.body); return json({ ...receipt, request_id: body.request_id }); } return json(coverage); })); mount();
  await confirm();
  await waitFor(() => expect(screen.getByTestId('location').textContent).toContain('/operacoes?lote='));
  expect(body.place_ids).toEqual(['a']); expect(body.hash_previa).toBe(coverage.hash_previa); expect(body.confirmar).toBe(true);
  expect(screen.getByTestId('location').textContent).toContain('pagina%3D2'); expect(pendingBatch('admin')).toBeNull();
});
it('POST pending e resposta perdida nao provocam retry e storage guarda apenas IDs autorizados', async () => {
  let done!: (value: Response) => void; let posts = 0;
  vi.stubGlobal('fetch', vi.fn(async (_url, opts) => { if (opts?.method === 'POST') { posts++; return new Promise<Response>(resolve => { done = resolve; }); } return json(coverage); })); mount();
  await confirm(); expect(posts).toBe(1);
  const raw = JSON.parse(sessionStorage.getItem('mapscout-opportunity-pending:batch:admin')!);
  expect(Object.keys(raw).sort()).toEqual(['request_id', 'tipo']); expect(pendingBatch('outro')).toBeNull();
  done(json({ detail: 'resposta perdida' }, 503));
  await screen.findByRole('link', { name: 'Consultar recibo antes de nova tentativa' }); expect(posts).toBe(1);
});
it.each([403, 409, 422])('erro %s limpa intencao rejeitada sem retry', async status => {
  let posts = 0; vi.stubGlobal('fetch', vi.fn(async (_url, opts) => { if (opts?.method === 'POST') { posts++; return json({ detail: 'Rejeitado' }, status); } return json(coverage); })); mount();
  await confirm(); await screen.findByText('Rejeitado'); expect(posts).toBe(1); expect(pendingBatch('admin')).toBeNull();
});
it('refresh consulta recibo persistido sem POST e invalida somente familias de oportunidade', async () => {
  storeBatch('admin', id); const invalidate = vi.spyOn(queryClient, 'invalidateQueries');
  const fetch = vi.fn().mockResolvedValue(json(receipt)); vi.stubGlobal('fetch', fetch);
  mount(<BatchReceipt />, `/operacoes?lote=${id}&retorno=%2Fleads%3Fcidade%3DTeste`);
  await screen.findByText(/concluido · 1/); expect(pendingBatch('admin')).toBeNull();
  expect(fetch.mock.calls.every(call => call[1]?.method !== 'POST')).toBe(true);
  expect(invalidate.mock.calls.some(call => call[0]?.queryKey?.[0] === 'opportunity-coverage')).toBe(true);
  expect(invalidate.mock.calls.some(call => call[0]?.queryKey?.[0] === 'dashboard')).toBe(false);
});
it('404 exige resolucao explicita e nunca aceita retorno externo', async () => {
  const confirm = vi.spyOn(window, 'confirm').mockReturnValue(true);
  let posts = 0; vi.stubGlobal('fetch', vi.fn(async (_url, opts) => { if (opts?.method === 'POST') { posts++; return json({ ...receipt, estado: 'nao_admitido', items: [] }); } return posts ? json({ ...receipt, estado: 'nao_admitido', items: [] }) : json({ detail: 'Ausente' }, 404); }));
  mount(<BatchReceipt />, `/operacoes?lote=${id}&retorno=https://evil.example`);
  await screen.findByText(/Nao encontrado nao comprova/); expect(posts).toBe(0);
  expect(screen.getByRole('link', { name: 'Voltar a selecao' }).getAttribute('href')).toBe('/leads');
  await userEvent.click(screen.getByRole('button', { name: 'Resolver pendencia explicitamente' }));
  await screen.findByText(/nao_admitido/); expect(posts).toBe(1); confirm.mockRestore();
});
it('logout limpa pendencia sem textos/payload persistidos', () => { storeBatch('admin', id); clearOpportunityPending(); expect(pendingBatch('admin')).toBeNull(); });
