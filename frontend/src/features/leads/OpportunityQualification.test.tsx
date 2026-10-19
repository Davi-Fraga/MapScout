import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClientProvider } from '@tanstack/react-query';
import { queryClient } from '../../queries';
import type { HistoryRecord, Tracking } from '../../queries/opportunity-history';
import { clearOpportunityPending, readPending, savePending } from '../../queries/opportunity-pending';
import { OpportunityQualification } from './OpportunityQualification';
import { qualityFixture } from '../../test/quality-fixture';

const uuid = 'fb39a810-fb6d-448d-a511-34a3f13e03d4';
const empty: Tracking = { opportunity_id: 1, assessment_id: 1, place_id: 'a', contexto: 'a'.repeat(64), atual: true, qualificacao: null, snapshot: { schema_version: 1, resultado: 'avaliado', motivo: 'HTTP 404 histórico.', evidencias: [], limitacoes: [] },
  qualidade: qualityFixture, incompatibilidade: false, revisoes: { items: [], total: 0, pagina: 1, paginas: 1 }, eventos: { items: [], total: 0, pagina: 1, paginas: 1 }, reconciliado: null };
const row: HistoryRecord = { id: 1, opportunity_id: 1, assessment_id: 1, place_id: 'a', request_id: uuid, operacao: 'registrar', raiz_id: 1, alvo_id: null, decisao: 'confirmada', tipo: null, canal: null,
  observacao: '<img onerror=alert(1)> <script>alert(1)</script>', motivo: null, autor: 'admin', registrado_em: '2026-10-08T12:00:00', contexto: empty.contexto, vigente: true, historico: false };
const json = (value: unknown, status = 200) => new Response(JSON.stringify(value), { status });
beforeEach(() => { queryClient.clear(); queryClient.setDefaultOptions({ queries: { retry: false, staleTime: 30_000 } }); sessionStorage.clear(); queryClient.setQueryData(['sessao'], { usuario: 'admin' }); });
afterEach(() => { cleanup(); queryClient.clear(); sessionStorage.clear(); vi.unstubAllGlobals(); vi.restoreAllMocks(); });
function mount(data: Tracking | null = empty) {
  if (data) queryClient.setQueryData(['opportunity-history', 1, 1, 1], data);
  return render(<QueryClientProvider client={queryClient}><OpportunityQualification id={1} /></QueryClientProvider>);
}
async function fillReview() {
  const form = within(screen.getByRole('form', { name: 'Registrar decisão humana' }));
  await userEvent.selectOptions(form.getByLabelText('Decisão'), 'confirmada');
  await userEvent.type(form.getByLabelText('Observação obrigatória'), 'Verifiquei manualmente o cadastro');
  await userEvent.click(form.getByLabelText('Confirmo esta declaração manual'));
  return form;
}

it('empty state, decisao/eventos separados e nenhum POST automatico', () => {
  const fetch = vi.fn(); vi.stubGlobal('fetch', fetch); mount();
  expect(screen.getByText('Não avaliada humanamente')).toBeTruthy();
  expect(screen.getAllByText('Nenhum registro.')).toHaveLength(2);
  expect(fetch).not.toHaveBeenCalled();
});
it('loading e GET sem envio', async () => {
  let resolve!: (value: Response) => void;
  const fetch = vi.fn().mockReturnValue(new Promise<Response>(r => { resolve = r; }));
  vi.stubGlobal('fetch', fetch); mount(null); expect(screen.getByRole('status')).toBeTruthy();
  resolve(json(empty)); await screen.findByText('Não avaliada humanamente');
  expect(fetch.mock.calls[0][1].method).toBeUndefined();
});
it.each([403, 404, 422, 500])('GET erro %s e retry explicito', async status => {
  const fetch = vi.fn().mockResolvedValue(json({ detail: 'Falha na consulta' }, status));
  vi.stubGlobal('fetch', fetch); mount(null);
  await screen.findByText('Falha na consulta');
  fetch.mockImplementation(() => Promise.resolve(json(empty))); await userEvent.click(screen.getByRole('button', { name: /Tentar novamente/ }));
  await screen.findByText('Não avaliada humanamente');
});
it('historico XSS e autoria exibidos como texto; historico nao confirma contexto atual', () => {
  mount({ ...empty, revisoes: { ...empty.revisoes, total: 1, items: [{ ...row, historico: true }] } });
  expect(screen.getByText(row.observacao!)).toBeTruthy();
  expect(document.querySelector('img, script')).toBeNull();
  expect(screen.getByText('Sem decisão humana atual')).toBeTruthy();
  expect(screen.getByText(/assessment/i, { selector: '.muted' })).toBeTruthy();
});
it('pending, sucesso, cache autoritativo e storage apenas IDs', async () => {
  let resolve!: (value: Response) => void;
  let payload: Record<string, unknown>;
  const persisted = { ...empty, qualificacao: row, revisoes: { ...empty.revisoes, total: 1, items: [row] } };
  const fetch = vi.fn().mockImplementation((_url: string, options: RequestInit) => {
    if (options.method === 'POST') { payload = JSON.parse(options.body as string); return new Promise<Response>(r => { resolve = r; }); }
    return Promise.resolve(json(persisted));
  });
  vi.stubGlobal('fetch', fetch); queryClient.setQueryData(['lead', 'a'], { status_lead: 'novo' }); mount();
  const form = await fillReview(); await userEvent.click(form.getByRole('button', { name: 'Registrar decisão humana' }));
  expect(screen.getByText('Salvando...')).toBeTruthy();
  expect((screen.getByRole('button', { name: 'Consultar ação pendente' }) as HTMLButtonElement).disabled).toBe(true);
  const pending = readPending('admin', 1)!;
  expect(Object.keys(pending).sort()).toEqual(['opportunity_id', 'request_id', 'tipo']);
  expect(sessionStorage.getItem(sessionStorage.key(0)!)).not.toContain('Verifiquei');
  resolve(json({ ...row, request_id: payload!.request_id }));
  await screen.findByText('Registro salvo no servidor.');
  expect(readPending('admin', 1)).toBeNull();
  expect(queryClient.getQueryData(['lead', 'a'])).toEqual({ status_lead: 'novo' });
  expect(payload!).not.toHaveProperty('autor');
});
it('resposta perdida bloqueia novo envio; refresh reconcilia sem POST e limpa pendencia', async () => {
  const invalidate = vi.spyOn(queryClient, 'invalidateQueries');
  const fetch = vi.fn().mockRejectedValue(new TypeError('Resposta perdida'));
  vi.stubGlobal('fetch', fetch); const view = mount();
  const form = await fillReview(); await userEvent.click(form.getByRole('button', { name: 'Registrar decisão humana' }));
  await screen.findByText('Não foi possivel conectar ao servidor.');
  const pending = readPending('admin', 1)!;
  expect(fetch).toHaveBeenCalledTimes(1);
  view.unmount(); queryClient.setQueryData(['opportunity-history', 1, 1, 1], empty);
  fetch.mockImplementation(() => Promise.resolve(json({ ...empty, reconciliado: { ...row, request_id: pending.request_id } })));
  mount();
  await userEvent.click(screen.getByRole('button', { name: 'Consultar ação pendente' }));
  await screen.findByText('Registro confirmado no servidor.');
  expect(readPending('admin', 1)).toBeNull();
  expect(fetch.mock.calls.filter(call => call[1].method === 'POST')).toHaveLength(1);
  expect(fetch.mock.calls.some(call => String(call[0]).includes(pending.request_id))).toBe(true);
  await waitFor(() => expect(invalidate).toHaveBeenCalledWith({ queryKey: ['opportunity-discovery'], refetchType: 'all' }));
  invalidate.mockRestore();
});
it('UUID nao encontrada libera nova intencao, nunca reenviando texto perdido', async () => {
  savePending('admin', { request_id: uuid, opportunity_id: 1, tipo: 'eventos' });
  const fetch = vi.fn().mockImplementation(() => Promise.resolve(json(empty))); vi.stubGlobal('fetch', fetch); mount();
  await userEvent.click(screen.getByRole('button', { name: 'Consultar ação pendente' }));
  await screen.findByText(/UUID não encontrada/);
  expect(readPending('admin', 1)).toBeNull();
  expect(fetch.mock.calls.every(call => call[1].method !== 'POST')).toBe(true);
});
it('correcao/anulacao explicita envia alvo e motivo sem apagar original', async () => {
  const fetch = vi.fn().mockImplementation((_url: string, options: RequestInit) => options.method === 'POST'
    ? Promise.resolve(json({ ...row, id: 2, operacao: 'anular', request_id: JSON.parse(options.body as string).request_id, alvo_id: 1, decisao: null })) : Promise.resolve(json(empty)));
  vi.stubGlobal('fetch', fetch); mount({ ...empty, revisoes: { ...empty.revisoes, total: 1, items: [row] } });
  await userEvent.click(screen.getByRole('button', { name: 'Anular #1' }));
  const form = within(screen.getByRole('form', { name: 'Confirmar anulação' }));
  await userEvent.type(form.getByLabelText('Motivo da anulação'), 'Registro incorreto');
  await userEvent.click(form.getByLabelText('Confirmo esta declaração manual e sua anulação auditável'));
  await userEvent.click(form.getByRole('button', { name: 'Confirmar anulação' }));
  await waitFor(() => expect(fetch.mock.calls.some(call => call[1].method === 'POST')).toBe(true));
  const payload = JSON.parse(fetch.mock.calls.find(call => call[1].method === 'POST')![1].body);
  expect(payload.operacao).toBe('anular'); expect(payload.alvo_id).toBe(1); expect(payload).not.toHaveProperty('decisao');
});
it('paginacao independente preserva pagina de eventos', async () => {
  const fetch = vi.fn().mockResolvedValue(json({ ...empty, revisoes: { ...empty.revisoes, pagina: 2, paginas: 2 } }));
  vi.stubGlobal('fetch', fetch); mount({ ...empty, revisoes: { ...empty.revisoes, paginas: 2, total: 26 } });
  await userEvent.click(screen.getByRole('button', { name: 'Próxima página de revisoes' }));
  await waitFor(() => expect(fetch).toHaveBeenCalled());
  expect(fetch.mock.calls[0][0]).toContain('pagina_revisoes=2&pagina_eventos=1');
});
it('eventos historicos exigem confirmacao; nenhuma nova qualificacao obsoleta', () => {
  mount({ ...empty, atual: false });
  expect(screen.queryByRole('form', { name: 'Registrar decisão humana' })).toBeNull();
  expect(screen.getByLabelText('Confirmo atribuição ao assessment histórico #1')).toBeTruthy();
});
it('401 limpa pendencia e caches protegidos', async () => {
  savePending('admin', { request_id: uuid, opportunity_id: 1, tipo: 'revisoes' });
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(json({ detail: 'Sessão expirada' }, 401)));
  mount(null);
  await waitFor(() => expect(queryClient.getQueryData(['sessao'])).toBeNull());
  expect(readPending('admin', 1)).toBeNull();
});
it('pendencia isolada por usuario/oportunidade; limpeza nao remove storage alheio', () => {
  sessionStorage.setItem('outro', 'preservar');
  savePending('admin', { request_id: uuid, opportunity_id: 1, tipo: 'revisoes' });
  expect(readPending('outro', 1)).toBeNull(); expect(readPending('admin', 2)).toBeNull();
  clearOpportunityPending(); expect(sessionStorage.getItem('outro')).toBe('preservar'); expect(readPending('admin', 1)).toBeNull();
});

it('tentativa consciente apos recibo ausente mantem UUID apenas com payload identico', async () => {
  const fetch = vi.fn().mockImplementation((_url: string, options: RequestInit) => options.method === 'POST' ? Promise.reject(new TypeError('Sem resposta')) : Promise.resolve(json(empty)));
  vi.stubGlobal('fetch', fetch); mount();
  const form = await fillReview(); await userEvent.click(form.getByRole('button', { name: 'Registrar decisão humana' }));
  await screen.findByText('Não foi possivel conectar ao servidor.');
  const original = readPending('admin', 1)!;
  await userEvent.click(screen.getByRole('button', { name: 'Consultar ação pendente' }));
  await screen.findByText(/UUID não encontrada/);
  await userEvent.click(form.getByRole('button', { name: 'Registrar decisão humana' }));
  await waitFor(() => expect(fetch.mock.calls.filter(call => call[1].method === 'POST')).toHaveLength(2));
  expect(readPending('admin', 1)?.request_id).toBe(original.request_id);
  await userEvent.click(screen.getByRole('button', { name: 'Consultar ação pendente' }));
  await screen.findByText(/UUID não encontrada/);
  await userEvent.type(form.getByLabelText('Observação obrigatória'), ' Outra intenção');
  await userEvent.click(form.getByRole('button', { name: 'Registrar decisão humana' }));
  await waitFor(() => expect(fetch.mock.calls.filter(call => call[1].method === 'POST')).toHaveLength(3));
  expect(readPending('admin', 1)?.request_id).not.toBe(original.request_id);
});

it('registro comercial manual sem funil ou mutacao CRM; canal dispensavel para fechamento', async () => {
  const fetch = vi.fn().mockImplementation((_url: string, options: RequestInit) => options.method === 'POST'
    ? Promise.resolve(json({ ...row, tipo: 'negocio_fechado', decisao: null, request_id: JSON.parse(options.body as string).request_id })) : Promise.resolve(json(empty)));
  vi.stubGlobal('fetch', fetch); mount();
  const form = within(screen.getByRole('form', { name: 'Registrar evento comercial' }));
  await userEvent.selectOptions(form.getByLabelText('Evento'), 'negocio_fechado');
  await userEvent.type(form.getByLabelText('Observação obrigatória'), 'Aceite manual do serviço');
  await userEvent.click(form.getByLabelText('Confirmo esta declaração manual'));
  await userEvent.click(form.getByRole('button', { name: 'Registrar evento comercial' }));
  await screen.findByText('Registro salvo no servidor.');
  const posts = fetch.mock.calls.filter(call => call[1].method === 'POST');
  expect(posts).toHaveLength(1); expect(posts[0][0]).toBe('/api/v1/oportunidades/1/eventos');
  expect(JSON.parse(posts[0][1].body).canal).toBeNull();
});

it('contexto/identidade diferente descarta formulario sem vazar observacao', async () => {
  const view = mount(); await fillReview();
  queryClient.setQueryData(['opportunity-history', 1, 1, 1], { ...empty, contexto: 'b'.repeat(64) });
  await waitFor(() => expect(within(screen.getByRole('form', { name: 'Registrar decisão humana' })).getByLabelText('Observação obrigatória')).toHaveProperty('value', ''));
  savePending('admin', { request_id: uuid, opportunity_id: 1, tipo: 'revisoes' });
  queryClient.setQueryData(['sessao'], { usuario: 'outro' });
  await waitFor(() => expect(screen.queryByText(/Há uma ação pendente/)).toBeNull());
  view.unmount(); mount(); expect(screen.queryByText(/Há uma ação pendente/)).toBeNull();
});

it('storage bloqueado nao envia POST nem impede expiracao', async () => {
  const fetch = vi.fn(); vi.stubGlobal('fetch', fetch); mount();
  const form = await fillReview();
  vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('Denied'); });
  await userEvent.click(form.getByRole('button', { name: 'Registrar decisão humana' }));
  await screen.findByText('Armazenamento de pendência indisponível. Nenhuma ação enviada.');
  expect(fetch).not.toHaveBeenCalled();
});

it.each([403, 404, 409, 422])('mutacao recusada %s nao duplica ou altera estado persistido', async status => {
  const fetch = vi.fn().mockImplementation((_url: string, options: RequestInit) => Promise.resolve(options.method === 'POST' ? json({ detail: 'Ação recusada' }, status) : json(empty)));
  vi.stubGlobal('fetch', fetch); mount();
  const form = await fillReview(); await userEvent.click(form.getByRole('button', { name: 'Registrar decisão humana' }));
  await screen.findByText('Ação recusada');
  expect(readPending('admin', 1)).toBeNull();
  expect(fetch.mock.calls.filter(call => call[1].method === 'POST')).toHaveLength(1);
  expect(screen.getByText('Não avaliada humanamente')).toBeTruthy();
});

it('401 no POST remove pendencias e nao repovoa historico', async () => {
  const fetch = vi.fn().mockImplementation(() => Promise.resolve(json({ detail: 'Sessão expirada' }, 401)));
  vi.stubGlobal('fetch', fetch); mount();
  const form = await fillReview(); await userEvent.click(form.getByRole('button', { name: 'Registrar decisão humana' }));
  await waitFor(() => expect(queryClient.getQueryData(['sessao'])).toBeNull());
  expect(sessionStorage.length).toBe(0);
  expect(queryClient.getQueryData(['opportunity-history', 1, 1, 1])).toBeUndefined();
});
