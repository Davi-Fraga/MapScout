import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes } from 'react-router';
import { queryClient, useLead, type LeadDetail } from '../../queries';
import { StatusControl } from './StatusControl';
import { AppLayout } from '../../layout/AppLayout';
vi.mock('../../queries/operations', () => ({ OperationsSync: () => null }));
import { LoginPage } from '../../pages/LoginPage';

const lead: LeadDetail = {
  bloqueado: false,
  place_id: 'status-test', display_name: 'Empresa', cidade: null, formatted_address: null,
  website_uri: null, national_phone_number: null, rating: null, user_rating_count: null,
  presence_level: 0, presence_level_registrado: 0, presence_evidence: null, status_lead: 'novo',
  score: 100, score_registrado: null, coletado_em: '2026-10-06T12:00:00', checado_em: '2026-10-06T12:00:00',
  website_status_code: null, has_ssl: null, has_mobile_viewport: null, copyright_year: null,
  emails: null, instagram_url: null, facebook_url: null, whatsapp_url: null, tech_detected: null,
  enriquecido_em: null, business_status: null, google_maps_uri: null, primary_type_display_name: null,
};
function Harness() {
  const detail = useLead(lead.place_id);
  return detail.data ? <><p data-testid="confirmed">{detail.data.status_lead}</p><StatusControl id={lead.place_id} current={detail.data.status_lead} /></> : null;
}
function mount() {
  queryClient.setQueryData(['sessao'], { usuario: 'admin' });
  queryClient.setQueryData(['lead', lead.place_id], lead);
  render(<QueryClientProvider client={queryClient}><MemoryRouter initialEntries={['/leads/status-test']}><Routes>
    <Route path="login" element={<LoginPage />} /><Route element={<AppLayout />}><Route path="leads/:id" element={<Harness />} /></Route>
  </Routes></MemoryRouter></QueryClientProvider>);
}
const json = (value: unknown, status = 200) => new Response(JSON.stringify(value), { status });
beforeEach(() => queryClient.clear());
afterEach(() => { cleanup(); queryClient.clear(); vi.unstubAllGlobals(); });
async function submit() {
  await userEvent.selectOptions(screen.getByLabelText('Status desejado'), 'contatado');
  await userEvent.click(screen.getByRole('button', { name: 'Salvar status' }));
}

it('aguarda backend, mostra pending e atualiza detalhe apenas com confirmacao', async () => {
  let resolve!: (value: Response) => void;
  vi.stubGlobal('fetch', vi.fn().mockReturnValue(new Promise<Response>((done) => { resolve = done; })));
  mount();
  expect((screen.getByLabelText('Status desejado') as HTMLSelectElement).value).toBe('novo');
  await submit();
  expect(screen.getByTestId('confirmed').textContent).toBe('novo');
  expect((screen.getByRole('button', { name: 'Salvando...' }) as HTMLButtonElement).disabled).toBe(true);
  resolve(json({ ...lead, status_lead: 'contatado' }));
  expect(await screen.findByText('Status atualizado.')).toBeTruthy();
  expect(screen.getByTestId('confirmed').textContent).toBe('contatado');
});

it('sincroniza todas as listas inativas e dashboard sem reload nem perder filtros', async () => {
  let status = 'novo';
  const list = (filter: string) => ({ items: filter === status ? [{ ...lead, status_lead: status }] : [], total: filter === status ? 1 : 0 });
  const refreshList = vi.fn(({ queryKey }: { queryKey: readonly unknown[] }) => Promise.resolve(list(String(queryKey[1]))));
  const refreshDashboard = vi.fn(() => Promise.resolve({ em_prospeccao: status === 'contatado' ? 1 : 0 }));
  const refreshKanban = vi.fn(() => Promise.resolve({ status }));
  queryClient.setQueryDefaults(['leads'], { queryFn: refreshList });
  queryClient.setQueryDefaults(['dashboard'], { queryFn: refreshDashboard });
  queryClient.setQueryDefaults(['kanban'], { queryFn: refreshKanban });
  queryClient.setQueryData(['kanban', 'pagina_novo=2'], { status });
  queryClient.setQueryData(['leads', 'novo'], list('novo'));
  queryClient.setQueryData(['leads', 'contatado'], list('contatado'));
  queryClient.setQueryData(['dashboard'], { em_prospeccao: 0 });
  const fetch = vi.fn().mockImplementation((_url: string, options: RequestInit) => {
    expect(options.method).toBe('PATCH');
    expect(JSON.parse(String(options.body))).toEqual({ status_lead: 'contatado' });
    status = 'contatado';
    return Promise.resolve(json({ ...lead, status_lead: status }));
  });
  vi.stubGlobal('fetch', fetch);
  mount();
  await submit();
  await screen.findByText('Status atualizado.');
  expect(queryClient.getQueryData(['leads', 'novo'])).toEqual({ items: [], total: 0 });
  expect(queryClient.getQueryData(['leads', 'contatado'])).toEqual(list('contatado'));
  expect(queryClient.getQueryData(['dashboard'])).toEqual({ em_prospeccao: 1 });
  expect(refreshList).toHaveBeenCalledTimes(2);
  expect(refreshDashboard).toHaveBeenCalledTimes(1);
  expect(refreshKanban).toHaveBeenCalledTimes(1);
  expect(queryClient.getQueryData(['kanban', 'pagina_novo=2'])).toEqual({ status: 'contatado' });
  expect(fetch).toHaveBeenCalledTimes(1);
});

it.each([403, 404, 422, 503, 0])('falha %s mantem status confirmado e permite retry explicito', async (code) => {
  let failing = true;
  vi.stubGlobal('fetch', vi.fn().mockImplementation((_url: string, options: RequestInit) => {
    if (options.method !== 'PATCH') return Promise.resolve(json(lead));
    if (!failing) return Promise.resolve(json({ ...lead, status_lead: 'contatado' }));
    return code === 0 ? Promise.reject(new TypeError('offline')) : Promise.resolve(json({ detail: 'Falha no servidor' }, code));
  }));
  mount();
  await submit();
  expect(await screen.findByRole('alert')).toBeTruthy();
  expect(screen.getByTestId('confirmed').textContent).toBe('novo');
  failing = false;
  await userEvent.click(screen.getByRole('button', { name: 'Tentar novamente' }));
  await screen.findByText('Status atualizado.');
  expect(screen.getByTestId('confirmed').textContent).toBe('contatado');
});

it('401 na mutacao expira sessao e remove dados do cache', async () => {
  vi.stubGlobal('fetch', vi.fn().mockImplementation(() => Promise.resolve(json({ detail: 'Expirada' }, 401))));
  mount();
  await submit();
  expect(await screen.findByLabelText('Usuário')).toBeTruthy();
  expect(queryClient.getQueryData(['sessao'])).toBeNull();
  expect(queryClient.getQueryData(['lead', lead.place_id])).toBeUndefined();
});

it('nao repovoa cache com resposta tardia depois do logout', async () => {
  let resolve!: (value: Response) => void;
  vi.stubGlobal('fetch', vi.fn().mockReturnValue(new Promise<Response>((done) => { resolve = done; })));
  mount();
  await submit();
  const mutation = queryClient.getMutationCache().getAll()[0];
  queryClient.clear();
  queryClient.setQueryData(['sessao'], null);
  resolve(json({ ...lead, status_lead: 'contatado' }));
  await waitFor(() => expect(mutation.state.status).toBe('success'));
  expect(queryClient.getQueryData(['lead', lead.place_id])).toBeUndefined();
});

it('cancela leitura antiga em voo para nao sobrescrever status confirmado', async () => {
  let resolveOld!: (value: Response) => void;
  let signal: AbortSignal | null | undefined;
  vi.stubGlobal('fetch', vi.fn().mockImplementation((_url: string, options: RequestInit) => {
    if (options.method === 'PATCH') return Promise.resolve(json({ ...lead, status_lead: 'contatado' }));
    signal = options.signal;
    return new Promise<Response>((done) => { resolveOld = done; });
  }));
  mount();
  const old = queryClient.refetchQueries({ queryKey: ['lead', lead.place_id] });
  await submit();
  await screen.findByText('Status atualizado.');
  expect(signal?.aborted).toBe(true);
  resolveOld(json(lead));
  await old;
  expect(queryClient.getQueryData<LeadDetail>(['lead', lead.place_id])?.status_lead).toBe('contatado');
});

it('resposta inesperada nao inventa status confirmado', async () => {
  vi.stubGlobal('fetch', vi.fn().mockImplementation((_url: string, options: RequestInit) =>
    Promise.resolve(options.method === 'PATCH' ? new Response('JSON invalido') : json(lead))));
  mount();
  await submit();
  expect((await screen.findByRole('alert')).textContent).toContain('Não foi possível confirmar');
  expect(screen.getByTestId('confirmed').textContent).toBe('novo');
});
