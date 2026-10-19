import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { act, cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes } from 'react-router';
import { queryClient } from '../queries';
import { operationPolling, OperationsSync, type Operations } from '../queries/operations';
import { OperationsPage } from './OperationsPage';
import { AppLayout } from '../layout/AppLayout';
import { LoginPage } from './LoginPage';

function snapshot(overrides: Partial<Operations['operacao']> = {}): Operations {
  return { operacao: { execucao_id: null, processo_id: 'processo-1', job_id: null, tipo: null, status: 'idle', ativa: false, mensagem: 'Nenhuma tarefa em execucao', progresso_atual: 0, total: 0, porcentagem: 0, detalhes: {}, iniciado_em: null, encerrado_em: null, cancelamento_solicitado: false, pode_cancelar: false, monitor_ativo: false, revisao_dados: 0, revisao_assessments: 0, assessments_alterados: [], leads_alterados: [], contatos_alterados: [], ...overrides }, quota: { chamadas_hoje: 2, teto_diario: 500, restantes: 498, rate_limit_rps: 2, dia_utc: '2026-10-07' }, varreduras: [] };
}
const active = { execucao_id: 'execucao-1', tipo: 'varredura' as const, status: 'running' as const, ativa: true, pode_cancelar: true, total: 4, progresso_atual: 1, porcentagem: 25, iniciado_em: '2026-10-07T12:00:00' };
const json = (data: unknown, status = 200) => new Response(JSON.stringify(data), { status });
function config() { return json({ cidades: [{ nome: 'Campinas', uf: 'SP', lat: -22.9, lng: -47.0 }], zonas: [] }); }
beforeEach(() => {
  queryClient.clear(); queryClient.setQueryData(['sessao'], { usuario: 'admin' });
  Object.defineProperty(HTMLDialogElement.prototype, 'showModal', { configurable: true, value: vi.fn(function (this: HTMLDialogElement) { this.setAttribute('open', ''); }) });
  Object.defineProperty(HTMLDialogElement.prototype, 'close', { configurable: true, value: vi.fn(function (this: HTMLDialogElement) { this.removeAttribute('open'); }) });
});
afterEach(() => { cleanup(); queryClient.clear(); vi.useRealTimers(); vi.unstubAllGlobals(); vi.restoreAllMocks(); });
function mount() {
  return render(<QueryClientProvider client={queryClient}><MemoryRouter initialEntries={['/operacoes']}><Routes><Route path="/login" element={<LoginPage />} /><Route element={<AppLayout />}><Route path="operacoes" element={<OperationsPage />} /></Route></Routes></MemoryRouter></QueryClientProvider>);
}
function mock(data: Operations) {
  vi.stubGlobal('fetch', vi.fn(async (path: string) => path.endsWith('/configuracao') ? config() : json(data)));
}

it('consulta estado e quota sem iniciar, com historico vazio e HTML seguro', async () => {
  const data = snapshot({ mensagem: '<img src=x onerror=alert(1)>' });
  mock(data); mount();
  expect(await screen.findByText('Nenhuma varredura registrada.')).toBeTruthy();
  expect(screen.getByText('<img src=x onerror=alert(1)>')).toBeTruthy();
  expect(document.querySelector('img')).toBeNull();
  expect(screen.getByText(/498 restantes/)).toBeTruthy();
  expect(vi.mocked(fetch).mock.calls.every(([, init]) => !init?.method)).toBe(true);
});

it('loading e progresso indeterminado nao sao porcentagem ficticia', async () => {
  let resolve!: (value: Response) => void;
  vi.stubGlobal('fetch', vi.fn((path: string) => path.endsWith('/configuracao') ? Promise.resolve(config()) : new Promise<Response>((done) => { resolve = done; })));
  mount();
  expect(screen.getByRole('status').textContent).toContain('Carregando');
  resolve(json(snapshot({ ...active, total: 0 })));
  expect(await screen.findByLabelText('Progresso indeterminado')).toBeTruthy();
  expect(screen.getByLabelText('Progresso indeterminado').hasAttribute('value')).toBe(false);
});

it.each(['completed', 'failed', 'cancelled', 'paused_quota'] as const)('estado terminal %s vem do backend', async (status) => {
  mock(snapshot({ execucao_id: 'encerrada', tipo: 'varredura', status, mensagem: `Estado ${status}`, encerrado_em: '2026-10-07T12:01:00' }));
  mount();
  expect(await screen.findByText(`Estado ${status}`)).toBeTruthy();
  expect(screen.queryByRole('button', { name: 'Solicitar cancelamento' })).toBeNull();
  expect(screen.queryByRole('progressbar')).toBeNull();
});

it('inicio explicito e pending, sem retry automatico e com estado autoritativo', async () => {
  let current = snapshot();
  let resolve!: (value: Response) => void;
  vi.stubGlobal('fetch', vi.fn(async (path: string, init?: RequestInit) => {
    if (path.endsWith('/configuracao')) return config();
    if (init?.method === 'POST') return new Promise<Response>((done) => { resolve = done; });
    return json(current);
  }));
  mount(); await screen.findByRole('button', { name: 'Iniciar varredura' });
  await userEvent.click(screen.getByRole('button', { name: 'Iniciar varredura' }));
  expect(screen.getByText('Solicitando operacao...')).toBeTruthy();
  const post = vi.mocked(fetch).mock.calls.find(([, init]) => init?.method === 'POST')!;
  expect(JSON.parse(post[1]!.body as string)).toMatchObject({ categoria: 'dentista', cidade: 'Campinas', raio_km: 5, passo_m: 1000, lat: null, lng: null });
  current = snapshot(active);
  resolve(json(current.operacao, 202));
  expect(await screen.findByText('Executando', { exact: true })).toBeTruthy();
  expect(screen.getByLabelText('Progresso da operacao').getAttribute('value')).toBe('25');
  expect(vi.mocked(fetch).mock.calls.filter(([, init]) => init?.method === 'POST')).toHaveLength(1);
});

it('cancelamento solicitado continua executando ate confirmacao', async () => {
  let current = snapshot(active);
  vi.stubGlobal('fetch', vi.fn(async (path: string, init?: RequestInit) => {
    if (path.endsWith('/configuracao')) return config();
    if (init?.method === 'POST') { current = snapshot({ ...active, cancelamento_solicitado: true, pode_cancelar: false }); return json(current.operacao, 202); }
    return json(current);
  }));
  mount(); await screen.findByText('Executando', { exact: true });
  await userEvent.click(screen.getByRole('button', { name: 'Solicitar cancelamento' }));
  await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Solicitar cancelamento' }));
  expect(await screen.findByText('Cancelando', { exact: true })).toBeTruthy();
  expect(screen.queryByText('Cancelado', { exact: true })).toBeNull();
  current = snapshot({ ...active, status: 'cancelled', ativa: false, pode_cancelar: false, cancelamento_solicitado: true });
  await act(() => queryClient.invalidateQueries({ queryKey: ['operations'] }));
  expect(await screen.findByText('Cancelado', { exact: true })).toBeTruthy();
});

it('enriquecimento e monitor nao oferecem falso cancelamento nem inicio concorrente', async () => {
  mock(snapshot({ ...active, tipo: 'enriquecimento', pode_cancelar: false })); mount();
  await screen.findByText('Enriquecimento', { exact: true });
  expect(screen.queryByRole('button', { name: 'Solicitar cancelamento' })).toBeNull();
  expect((screen.getByRole('button', { name: 'Iniciar varredura' }) as HTMLButtonElement).disabled).toBe(true);
});

it('historico running sem execucao nao simula progresso, detalhe permite 404', async () => {
  const data = snapshot();
  data.varreduras = [{ id: 7, query: 'Registro antigo', cidade: 'Campinas', estado: 'running', execucao_ativa: false, total_encontrado: 2, total_processado: 1, iniciado_em: '2026-10-06T12:00:00', concluido_em: null, erro: null }];
  vi.stubGlobal('fetch', vi.fn(async (path: string) => path.endsWith('/configuracao') ? config() : path.endsWith('/varreduras/7') ? json({ detail: 'Varredura nao encontrada.' }, 404) : json(data)));
  mount(); await screen.findByText('Sem execucao ativa neste processo');
  expect(screen.queryByRole('progressbar')).toBeNull();
  await userEvent.click(screen.getByRole('button', { name: 'Registro antigo' }));
  expect(await screen.findByText('Varredura nao encontrada.')).toBeTruthy();
});

it.each([403, 409, 422, 503])('erro %s de inicio nao dispara repeticao automatica', async (status) => {
  vi.stubGlobal('fetch', vi.fn(async (path: string, init?: RequestInit) => path.endsWith('/configuracao') ? config() : init?.method === 'POST' ? json({ detail: `Erro ${status}` }, status) : json(snapshot())));
  mount(); await screen.findByRole('button', { name: 'Iniciar enriquecimento' });
  await userEvent.click(screen.getByRole('button', { name: 'Iniciar enriquecimento' }));
  expect(await screen.findByText(`Erro ${status}`)).toBeTruthy();
  expect(vi.mocked(fetch).mock.calls.filter(([, init]) => init?.method === 'POST')).toHaveLength(1);
  if (status === 503) expect(screen.getByRole('button', { name: 'Verificar estado antes de repetir' })).toBeTruthy();
});

it('401 limpa sessao e leva ao login', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => json({ detail: 'Expirada' }, 401)));
  mount(); expect(await screen.findByLabelText('Usuário')).toBeTruthy();
  expect(queryClient.getQueryData(['sessao'])).toBeNull();
});

it('remontar a tela reconstrói operacao ativa por GET', async () => {
  mock(snapshot(active)); const view = mount();
  await screen.findByText('Executando', { exact: true }); view.unmount();
  mount(); expect(await screen.findByText('Executando', { exact: true })).toBeTruthy();
  expect(vi.mocked(fetch).mock.calls.every(([, init]) => !init?.method)).toBe(true);
});

it('polling 1s ativo e 5s ocioso; consulta periodica reflete progresso', async () => {
  expect(operationPolling(snapshot())).toBe(5000);
  expect(operationPolling(snapshot(active))).toBe(1000);
  expect(operationPolling(snapshot({ monitor_ativo: true }))).toBe(1000);
  mock(snapshot(active)); mount(); await screen.findByText('Executando', { exact: true });
  const previous = vi.mocked(fetch).mock.calls.length;
  await waitFor(() => expect(vi.mocked(fetch).mock.calls.length).toBeGreaterThan(previous), { timeout: 2000 });
});

it('sincroniza familias afetadas por revisao, sem notas e sem repeticao na mesma revisao', async () => {
  const spy = vi.spyOn(queryClient, 'invalidateQueries');
  const data = snapshot({ execucao_id: 'fim', status: 'completed', revisao_dados: 1, leads_alterados: ['alterado'], contatos_alterados: ['alterado'] });
  mock(data); mount();
  await waitFor(() => expect(spy.mock.calls.some(([arg]) => JSON.stringify(arg?.queryKey) === '["approach","alterado"]')).toBe(true));
  const keys = spy.mock.calls.map(([arg]) => JSON.stringify(arg?.queryKey));
  expect(keys).toContain('["leads"]'); expect(keys).toContain('["kanban"]'); expect(keys).toContain('["dashboard"]'); expect(keys).toContain('["export-preview"]'); expect(keys).toContain('["block","alterado"]');
  expect(keys).toContain('["opportunities","alterado"]');
  expect(keys).toContain('["opportunity-approach"]');
  expect(keys.some((key) => key.includes('notas'))).toBe(false);
  const previous = spy.mock.calls.length;
  await act(() => queryClient.refetchQueries({ queryKey: ['operations'] }));
  expect(spy.mock.calls.length).toBe(previous);
});

it('observador reconhece revisao de outro processo mesmo com contador igual', async () => {
  let data = snapshot({ status: 'completed', revisao_dados: 1, leads_alterados: ['a'] });
  vi.stubGlobal('fetch', vi.fn(async () => json(data)));
  const spy = vi.spyOn(queryClient, 'invalidateQueries');
  render(<QueryClientProvider client={queryClient}><OperationsSync /></QueryClientProvider>);
  await waitFor(() => expect(spy).toHaveBeenCalled());
  spy.mockClear(); data = snapshot({ processo_id: 'novo-processo', status: 'completed', revisao_dados: 1, leads_alterados: ['b'] });
  await act(() => queryClient.refetchQueries({ queryKey: ['operations'] }));
  await waitFor(() => expect(spy.mock.calls.some(([arg]) => JSON.stringify(arg?.queryKey) === '["lead","b"]')).toBe(true));
});

it('erro GET permite retry explicito sem iniciar operacao', async () => {
  let failed = true;
  vi.stubGlobal('fetch', vi.fn(async (path: string) => path.endsWith('/configuracao') ? config() : failed ? json({ detail: 'Consulta indisponivel' }, 503) : json(snapshot())));
  mount(); await screen.findByRole('alert', {}, { timeout: 2500 });
  failed = false;
  await userEvent.click(screen.getByRole('button', { name: 'Tentar novamente' }));
  expect(await screen.findByText('Nenhuma varredura registrada.')).toBeTruthy();
  expect(vi.mocked(fetch).mock.calls.every(([, init]) => !init?.method)).toBe(true);
});

it('401 ao iniciar encerra sessao e nao reinsere estado privado', async () => {
  vi.stubGlobal('fetch', vi.fn(async (path: string, init?: RequestInit) => path.endsWith('/configuracao') ? config() : init?.method === 'POST' ? json({ detail: 'Expirada' }, 401) : json(snapshot())));
  mount(); await screen.findByRole('button', { name: 'Iniciar enriquecimento' });
  await userEvent.click(screen.getByRole('button', { name: 'Iniciar enriquecimento' }));
  expect(await screen.findByLabelText('Usuário')).toBeTruthy();
  expect(queryClient.getQueryData(['sessao'])).toBeNull();
  expect(queryClient.getQueryData(['operations'])).toBeUndefined();
});

it('presets antigos preenchem campos e centro sem iniciar, permitindo entrada livre', async () => {
  const cities = ['Campinas', 'São Paulo', 'Rio de Janeiro', 'Belo Horizonte', 'Curitiba', 'Santos', 'Goiânia'];
  const ufs = ['SP', 'SP', 'RJ', 'MG', 'PR', 'SP', 'GO'];
  vi.stubGlobal('fetch', vi.fn(async (path: string) => path.endsWith('/configuracao') ? json({ cidades: cities.map((nome, index) => ({ nome, uf: ufs[index], lat: -20 - index, lng: -40 - index })), zonas: [] }) : json(snapshot())));
  mount(); await screen.findByRole('group', { name: 'Presets de categoria' });
  for (const [label, value] of [['Dentista', 'dentista'], ['Estética', 'clinica de estetica'], ['Advogado', 'advogado'], ['Contabilidade', 'contabilidade'], ['Pet Shop', 'pet shop'], ['Imobiliária', 'imobiliaria']]) {
    await userEvent.click(screen.getByRole('button', { name: label }));
    expect(screen.getByLabelText('Categoria', { exact: true })).toHaveProperty('value', value);
  }
  for (const [index, name] of cities.entries()) {
    await userEvent.click(screen.getByRole('button', { name: `${name}/${ufs[index]}` }));
    expect(screen.getByLabelText('Cidade', { exact: true })).toHaveProperty('value', name);
    expect(screen.getByLabelText('Latitude')).toHaveProperty('value', String(-20 - index));
    expect(screen.getByLabelText('Longitude')).toHaveProperty('value', String(-40 - index));
  }
  await userEvent.clear(screen.getByLabelText('Categoria', { exact: true }));
  await userEvent.type(screen.getByLabelText('Categoria', { exact: true }), 'Categoria livre');
  await userEvent.click(screen.getByText('Centro manual'));
  await userEvent.clear(screen.getByLabelText('Latitude')); await userEvent.type(screen.getByLabelText('Latitude'), '-10');
  expect(screen.getByLabelText('Latitude')).toHaveProperty('value', '-10');
  expect(screen.getByLabelText('Categoria', { exact: true })).toHaveProperty('value', 'Categoria livre');
  expect(vi.mocked(fetch).mock.calls.every(([, init]) => !init?.method)).toBe(true);
  await userEvent.clear(screen.getByLabelText('Categoria', { exact: true }));
  await userEvent.click(screen.getByRole('button', { name: 'Iniciar varredura' }));
  expect(vi.mocked(fetch).mock.calls.every(([, init]) => !init?.method)).toBe(true);
});

it('presets respeitam reserva ativa, sem bypass dos campos desabilitados', async () => {
  mock(snapshot(active)); mount(); await screen.findByText('Executando', { exact: true });
  const groups = [screen.getByRole('group', { name: 'Presets de categoria' }), screen.getByRole('group', { name: 'Presets de cidade' })];
  expect(groups.flatMap((group) => within(group).getAllByRole('button')).every((button) => (button as HTMLButtonElement).disabled)).toBe(true);
});
