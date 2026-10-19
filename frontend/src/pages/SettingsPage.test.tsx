import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes } from 'react-router';
import { queryClient } from '../queries';
import type { Automations, RoutineExecution, Settings } from '../queries/settings';
import { SettingsPage } from './SettingsPage';
import { AppLayout } from '../layout/AppLayout';
import { LoginPage } from './LoginPage';
vi.mock('../queries/operations', () => ({ OperationsSync: () => null }));

const settings: Settings = { items: [{ nome: 'Quota diaria', valor: 500, unidade: 'chamadas', origem: 'padrao' }], editavel: false, refresh_google: 'nao_implementado' };
const execution: RoutineExecution = { execucao_id: 'execucao-confirmada', processo_id: 'processo-1', rotina_id: 'conformidade_google', origem: 'manual', estado: 'concluido', iniciado_em: '2026-10-07T12:00:00', encerrado_em: '2026-10-07T12:01:00', itens_avaliados: 1, itens_processados: 0, falhas: 0, pendencias: 1, observacao: 'refresh_pendente' };
function snapshot(): Automations {
  return { processo_id: 'processo-1', scheduler_estado: 'executando', operacao_incompativel: false, historico_persistido: false, rotinas: [
    { id: 'conformidade_google', nome: 'Conformidade Google', registrada: true, pendente_registro: false, pausada: false, intervalo_segundos: 86400, proxima_execucao: '2026-10-08T12:00:00Z', limite: 10, execucao: null, ultimo_resultado: null },
    { id: 'rechecar_sites_caidos', nome: 'Monitor de sites', registrada: true, pendente_registro: false, pausada: false, intervalo_segundos: 43200, proxima_execucao: '2026-10-08T00:00:00Z', limite: 10, execucao: null, ultimo_resultado: null },
  ] };
}
const json = (data: unknown, status = 200) => new Response(JSON.stringify(data), { status });
beforeEach(() => {
  queryClient.clear(); queryClient.setQueryData(['sessao'], { usuario: 'admin' });
  Object.defineProperty(HTMLDialogElement.prototype, 'showModal', { configurable: true, value: vi.fn(function (this: HTMLDialogElement) { this.setAttribute('open', ''); }) });
  Object.defineProperty(HTMLDialogElement.prototype, 'close', { configurable: true, value: vi.fn(function (this: HTMLDialogElement) { this.removeAttribute('open'); }) });
});
afterEach(() => { cleanup(); queryClient.clear(); vi.unstubAllGlobals(); vi.restoreAllMocks(); });
function mount() {
  return render(<QueryClientProvider client={queryClient}><MemoryRouter initialEntries={['/configuracoes']}><Routes><Route path="login" element={<LoginPage />} /><Route element={<AppLayout />}><Route path="configuracoes" element={<SettingsPage />} /></Route></Routes></MemoryRouter></QueryClientProvider>);
}
async function open() {
  const button = (await screen.findAllByRole('button', { name: 'Executar agora' }))[0];
  await waitFor(() => expect((button as HTMLButtonElement).disabled).toBe(false));
  await userEvent.click(button);
}
async function confirm() {
  await open();
  await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Confirmar execução' }));
}
function posts() { return vi.mocked(fetch).mock.calls.filter(([, init]) => init?.method === 'POST'); }

it('configuracoes read-only, duas rotinas reais e resultado desconhecido nao e ausencia historica', async () => {
  vi.stubGlobal('fetch', vi.fn(async (path: string) => json(path.endsWith('/configuracoes') ? settings : snapshot())));
  mount(); await screen.findByText('Quota diaria');
  expect(await screen.findByText('24 horas')).toBeTruthy();
  expect(screen.getByText('12 horas')).toBeTruthy();
  expect(screen.getAllByText('Desconhecido neste processo.')).toHaveLength(2);
  expect(screen.getAllByText('Até 10 leads por execução')).toHaveLength(2);
  expect(screen.queryByRole('textbox')).toBeNull();
  expect(screen.queryByRole('switch')).toBeNull();
  expect(posts()).toHaveLength(0);
  await open();
  expect(screen.getByText(/Não acessa Google Places nem renova/)).toBeTruthy();
  await userEvent.click(screen.getByRole('button', { name: 'Cancelar execução' }));
  expect(screen.queryByRole('dialog')).toBeNull(); expect(posts()).toHaveLength(0);
});

it('estado parado, nao registrado e ausencia de intervalo nao inventam agendamento', async () => {
  const data = snapshot(); data.scheduler_estado = 'parado';
  data.rotinas = data.rotinas.map((routine) => ({ ...routine, registrada: false, intervalo_segundos: null, proxima_execucao: null }));
  vi.stubGlobal('fetch', vi.fn(async (path: string) => json(path.endsWith('/configuracoes') ? settings : data)));
  mount(); await screen.findByText('Parado');
  expect(screen.getAllByText('Não registrado')).toHaveLength(2);
  expect(screen.getAllByRole('button', { name: 'Executar agora' }).every((button) => (button as HTMLButtonElement).disabled)).toBe(true);
});

it('pending sem sucesso antecipado; confirmacao autoritativa e invalidacao apenas operacional', async () => {
  let data = snapshot(); let resolve!: (response: Response) => void;
  vi.stubGlobal('fetch', vi.fn(async (path: string, init?: RequestInit) => path.endsWith('/configuracoes') ? json(settings) : init?.method === 'POST' ? new Promise<Response>((done) => { resolve = done; }) : json(data)));
  const spy = vi.spyOn(queryClient, 'invalidateQueries');
  mount(); await confirm();
  expect(screen.getByText(/Aguardando conclusão no servidor/)).toBeTruthy();
  expect(screen.queryByText('Concluído', { exact: true })).toBeNull();
  expect(JSON.parse(posts()[0][1]!.body as string)).toEqual({ confirmar: true, processo_id: 'processo-1' });
  data = snapshot(); data.rotinas[0].ultimo_resultado = execution; resolve(json(execution));
  expect(await screen.findByText('Concluído', { exact: true })).toBeTruthy();
  await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
  expect(spy.mock.calls.map(([args]) => args?.queryKey)).toEqual([['automations'], ['operations']]);
  expect(posts()).toHaveLength(1);
});

it('parcial, conflito e falha sao resultados distintos e memoria e recuperada por GET', async () => {
  const data = snapshot(); data.rotinas[1].ultimo_resultado = { ...execution, rotina_id: 'rechecar_sites_caidos', estado: 'parcialmente_concluido', itens_avaliados: 2, itens_processados: 1, falhas: 1, observacao: 'reanalise' };
  data.rotinas[0].ultimo_resultado = { ...execution, estado: 'ignorado_conflito', observacao: null };
  vi.stubGlobal('fetch', vi.fn(async (path: string) => json(path.endsWith('/configuracoes') ? settings : data)));
  const view = mount(); await screen.findByText('Parcialmente concluído');
  expect(screen.getByText('Ignorado por conflito')).toBeTruthy();
  expect(screen.getByText('Reanálise não comprova recuperação do site.')).toBeTruthy();
  view.unmount(); data.rotinas[0].ultimo_resultado.estado = 'falhou';
  mount(); expect(await screen.findByText('Falhou')).toBeTruthy(); expect(posts()).toHaveLength(0);
});

it.each([403, 404, 409, 422, 503])('erro POST %s nao repete automaticamente', async (status) => {
  vi.stubGlobal('fetch', vi.fn(async (path: string, init?: RequestInit) => path.endsWith('/configuracoes') ? json(settings) : init?.method === 'POST' ? json({ detail: `Recusado ${status}` }, status) : json(snapshot())));
  mount(); await confirm(); expect(await screen.findByText(`Recusado ${status}`)).toBeTruthy();
  expect(posts()).toHaveLength(1); expect(screen.queryByText('Concluído', { exact: true })).toBeNull();
  if (status === 503) expect(screen.getByRole('button', { name: 'Verificar estado antes de repetir' })).toBeTruthy();
});

it.each(['rede', 'contrato', 'json'])('resposta perdida/invalida %s reconcilia execucao sem repetir POST', async (kind) => {
  const data = snapshot();
  vi.stubGlobal('fetch', vi.fn(async (path: string, init?: RequestInit) => {
    if (path.endsWith('/configuracoes')) return json(settings);
    if (init?.method === 'POST') {
      data.rotinas[0].ultimo_resultado = execution;
      if (kind === 'rede') throw new TypeError('Failed to fetch');
      return kind === 'json' ? new Response('incompleta') : json({ ...execution, processo_id: 'outro-processo' });
    }
    return json(data);
  }));
  mount(); await confirm(); await screen.findByText('Resposta não confirmada. A rotina pode ter concluído no servidor.');
  expect(await screen.findByText('Concluído', { exact: true })).toBeTruthy();
  expect(screen.getAllByRole('button', { name: 'Executar agora' }).every((button) => (button as HTMLButtonElement).disabled)).toBe(true);
  await userEvent.click(screen.getByRole('button', { name: 'Verificar estado antes de repetir' }));
  await waitFor(() => expect(screen.queryByText('Resposta não confirmada. A rotina pode ter concluído no servidor.')).toBeNull());
  expect(posts()).toHaveLength(1);
});

it('loading e erro GET permitem consultar novamente sem executar', async () => {
  let resolve!: (response: Response) => void;
  const fetch = vi.fn(async (path: string) => path.endsWith('/configuracoes') ? json(settings) : new Promise<Response>((done) => { resolve = done; }));
  vi.stubGlobal('fetch', fetch); mount(); expect(screen.getAllByRole('status').length).toBeGreaterThan(0);
  resolve(json({ detail: 'Consulta recusada' }, 403)); await screen.findByText('Consulta recusada');
  fetch.mockImplementation(async (path: string) => json(path.endsWith('/configuracoes') ? settings : snapshot()));
  await userEvent.click(screen.getByRole('button', { name: 'Tentar novamente' }));
  expect(await screen.findByText('24 horas')).toBeTruthy(); expect(posts()).toHaveLength(0);
});

it.each(['GET', 'POST'])('401 em %s leva ao login com contexto sem recriar dados privados', async (method) => {
  vi.stubGlobal('fetch', vi.fn(async (path: string, init?: RequestInit) => method === 'GET' || init?.method === 'POST' ? json({ detail: 'Expirada' }, 401) : json(path.endsWith('/configuracoes') ? settings : snapshot())));
  mount(); if (method === 'POST') await confirm();
  expect(await screen.findByLabelText('Usuário')).toBeTruthy();
  expect(queryClient.getQueryData(['sessao'])).toBeNull();
  expect(queryClient.getQueryData(['automations'])).toBeUndefined();
});

it('verificacao falha ou rotina ativa nao libera nova confirmacao', async () => {
  let failed = false;
  const data = snapshot();
  vi.stubGlobal('fetch', vi.fn(async (path: string, init?: RequestInit) => {
    if (path.endsWith('/configuracoes')) return json(settings);
    if (init?.method === 'POST') { failed = true; throw new TypeError('Failed to fetch'); }
    return failed ? json({ detail: 'Estado indisponivel' }, 403) : json(data);
  }));
  mount(); await confirm(); await screen.findByRole('button', { name: 'Verificar estado antes de repetir' });
  await userEvent.click(screen.getByRole('button', { name: 'Verificar estado antes de repetir' }));
  expect(await screen.findByText('Estado indisponivel')).toBeTruthy();
  expect(screen.getByText('Resposta não confirmada. A rotina pode ter concluído no servidor.')).toBeTruthy();
  failed = false; data.operacao_incompativel = true;
  data.rotinas[0].execucao = { ...execution, estado: 'executando', encerrado_em: null };
  await userEvent.click(screen.getByRole('button', { name: 'Verificar estado antes de repetir' }));
  expect(await screen.findByText('Executando', { exact: true })).toBeTruthy();
  expect(screen.getByText('Resposta não confirmada. A rotina pode ter concluído no servidor.')).toBeTruthy();
  expect(posts()).toHaveLength(1);
});

it('resposta tardia apos logout nao recria cache nem refaz consultas protegidas', async () => {
  let resolve!: (response: Response) => void;
  vi.stubGlobal('fetch', vi.fn(async (path: string, init?: RequestInit) => path.endsWith('/configuracoes') ? json(settings) : init?.method === 'POST' ? new Promise<Response>((done) => { resolve = done; }) : json(snapshot())));
  mount(); await confirm();
  const spy = vi.spyOn(queryClient, 'invalidateQueries');
  queryClient.setQueryData(['sessao'], null); queryClient.removeQueries({ queryKey: ['automations'] });
  resolve(json(execution));
  await screen.findByLabelText('Usuário');
  await waitFor(() => expect(queryClient.isMutating()).toBe(0));
  expect(queryClient.getQueryData(['automations'])).toBeUndefined();
  expect(spy).not.toHaveBeenCalled();
});
