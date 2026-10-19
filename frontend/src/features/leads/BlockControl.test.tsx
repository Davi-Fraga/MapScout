import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes } from 'react-router';
import { queryClient, type BlockState } from '../../queries';
import { BlockControl } from './BlockControl';
import { AppLayout } from '../../layout/AppLayout';
vi.mock('../../queries/operations', () => ({ OperationsSync: () => null }));
import { LoginPage } from '../../pages/LoginPage';

const state: BlockState = { bloqueado: false, registro: null, identificadores: {
  place_id: 'block-test', telefone_e164: '+5511999998888', dominio: 'empresa.com.br', dominio_aplicavel: true,
} };
const blocked: BlockState = { ...state, bloqueado: true, registro: {
  id: 1, place_id: 'block-test', telefone_e164: '+5511999998888', dominio: 'empresa.com.br', motivo: 'Opt-out pelo painel web', data: '2026-10-06T12:00:00',
} };
const json = (value: unknown, status = 200) => new Response(JSON.stringify(value), { status });
beforeEach(() => {
  queryClient.clear();
  Object.defineProperty(HTMLDialogElement.prototype, 'showModal', { configurable: true, value: vi.fn(function (this: HTMLDialogElement) { this.setAttribute('open', ''); }) });
  Object.defineProperty(HTMLDialogElement.prototype, 'close', { configurable: true, value: vi.fn(function (this: HTMLDialogElement) { this.removeAttribute('open'); }) });
});
afterEach(() => { cleanup(); queryClient.clear(); vi.unstubAllGlobals(); vi.restoreAllMocks(); });
function mount(initial?: BlockState) {
  queryClient.setQueryData(['sessao'], { usuario: 'admin' });
  if (initial) queryClient.setQueryData(['block', 'block-test'], initial);
  render(<QueryClientProvider client={queryClient}><MemoryRouter initialEntries={['/leads/block-test?cidade=Campinas&pagina=2']}><Routes>
    <Route path="login" element={<LoginPage />} /><Route element={<AppLayout />}><Route path="leads/:id" element={<BlockControl id="block-test" />} /></Route>
  </Routes></MemoryRouter></QueryClientProvider>);
}
async function confirm() {
  await userEvent.click(screen.getByRole('button', { name: 'Bloquear / opt-out' }));
  await userEvent.click(screen.getByRole('button', { name: 'Confirmar bloqueio' }));
}

it('confirma efeitos reais e cancelar nao envia POST', async () => {
  const fetch = vi.fn(); vi.stubGlobal('fetch', fetch);
  mount(state);
  await userEvent.click(screen.getByRole('button', { name: 'Bloquear / opt-out' }));
  expect(screen.getByRole('dialog', { name: 'Confirmar opt-out' })).toBeTruthy();
  expect(screen.getByText('+5511999998888')).toBeTruthy();
  expect(screen.getByText(/Outras empresas com o mesmo telefone/)).toBeTruthy();
  expect(screen.getByText(/Os dados não serão apagados/)).toBeTruthy();
  await userEvent.click(screen.getByRole('button', { name: /^Cancelar$/ }));
  expect(screen.queryByRole('dialog')).toBeNull();
  expect(fetch).not.toHaveBeenCalled();
});

it('plataforma compartilhada e identificadores ausentes nao prometem bloqueio por dominio', async () => {
  mount({ ...state, identificadores: { place_id: 'block-test', telefone_e164: null, dominio: 'doctoralia.com.br', dominio_aplicavel: false } });
  await userEvent.click(screen.getByRole('button', { name: 'Bloquear / opt-out' }));
  expect(screen.getByText(/Domínio de plataforma compartilhada/)).toBeTruthy();
  expect(screen.getByText('Não disponível')).toBeTruthy();
  expect(screen.queryByText(/Outras empresas com o mesmo telefone/)).toBeNull();
});

it('pending sem optimistic e sucesso invalida familias afetadas, nao notas/dashboard', async () => {
  let resolve!: (response: Response) => void;
  const fetch = vi.fn().mockImplementation((_url: string, options: RequestInit) => options.method === 'POST'
    ? new Promise<Response>((done) => { resolve = done; }) : Promise.resolve(json(blocked)));
  vi.stubGlobal('fetch', fetch);
  const affected = [['lead', 'outro'], ['lead', 'block-test'], ['leads', 'cidade=Campinas'], ['leads', 'pagina=2'], ['kanban', 'pagina_novo=2'], ['block', 'outro']];
  const untouched = [['dashboard'], ['notas', 'block-test']];
  for (const key of [...affected, ...untouched]) queryClient.setQueryData(key, { original: true });
  mount(state); await confirm();
  expect((screen.getByRole('button', { name: 'Registrando...' }) as HTMLButtonElement).disabled).toBe(true);
  expect(screen.queryByText('Bloqueado para exportação')).toBeNull();
  const post = fetch.mock.calls[0][1] as RequestInit;
  expect(JSON.parse(String(post.body))).toEqual({ confirmar: true });
  resolve(json(blocked, 201));
  await screen.findByText('Bloqueio registrado.', {}, { timeout: 5000 });
  expect(screen.getByText('Bloqueado para exportação')).toBeTruthy();
  expect((screen.getByRole('button', { name: 'Bloquear / opt-out' }) as HTMLButtonElement).disabled).toBe(true);
  expect(queryClient.getQueryData(['block', 'block-test'])).toEqual(blocked);
  for (const key of affected) expect(queryClient.getQueryState(key)?.isInvalidated).toBe(true);
  for (const key of untouched) expect(queryClient.getQueryState(key)?.isInvalidated).toBe(false);
  expect(fetch.mock.calls.filter((call) => call[1].method === 'POST')).toHaveLength(1);
});

it.each([403, 404, 422])('erro %s nao altera estado nem repete POST automaticamente', async (code) => {
  const fetch = vi.fn().mockResolvedValue(json({ detail: 'Recusado' }, code));
  vi.stubGlobal('fetch', fetch); mount(state); await confirm();
  await screen.findByRole('alert');
  expect(screen.queryByRole('dialog')).toBeNull();
  expect(screen.queryByText('Bloqueado para exportação')).toBeNull();
  expect(queryClient.getQueryData(['block', 'block-test'])).toEqual(state);
  expect(fetch).toHaveBeenCalledTimes(1);
  expect((screen.getByRole('button', { name: 'Bloquear / opt-out' }) as HTMLButtonElement).disabled).toBe(false);
});

it.each(['rede', '5xx', 'json', 'contrato'])('falha ambigua %s reconcilia sem retry automatico', async (kind) => {
  const fetch = vi.fn().mockImplementation((_url: string, options: RequestInit) => {
    if (options.method !== 'POST') return Promise.resolve(json(blocked));
    if (kind === 'rede') return Promise.reject(new TypeError('Failed to fetch'));
    if (kind === 'json') return Promise.resolve(new Response('resposta incompleta', { status: 201 }));
    if (kind === 'contrato') return Promise.resolve(json({ ...blocked, registro: null }, 201));
    return Promise.resolve(json({ detail: 'Indisponivel' }, 503));
  });
  vi.stubGlobal('fetch', fetch); mount(state); await confirm();
  await screen.findByRole('button', { name: 'Verificar estado antes de reenviar' });
  expect(screen.getByText('Bloqueado para exportação')).toBeTruthy();
  expect((screen.getByRole('button', { name: 'Bloquear / opt-out' }) as HTMLButtonElement).disabled).toBe(true);
  await userEvent.click(screen.getByRole('button', { name: 'Verificar estado antes de reenviar' }));
  await waitFor(() => expect(screen.queryByRole('alert')).toBeNull());
  expect((screen.getByRole('button', { name: 'Bloquear / opt-out' }) as HTMLButtonElement).disabled).toBe(true);
  expect(fetch.mock.calls.filter((call) => call[1].method === 'POST')).toHaveLength(1);
});

it('401 na mutacao expira sessao sem manter dados protegidos', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(json({ detail: 'Expirada' }, 401)));
  mount(state); await confirm();
  await screen.findByLabelText('Usuário');
  expect(queryClient.getQueryData(['sessao'])).toBeNull();
  expect(queryClient.getQueryData(['block', 'block-test'])).toBeUndefined();
});

it('loading e erro GET permitem consulta novamente sem POST', async () => {
  let resolve!: (response: Response) => void;
  const fetch = vi.fn().mockReturnValue(new Promise<Response>((done) => { resolve = done; }));
  vi.stubGlobal('fetch', fetch); mount();
  expect(screen.getByRole('status')).toBeTruthy();
  resolve(json({ detail: 'Lead inexistente' }, 404));
  await screen.findByRole('alert');
  fetch.mockResolvedValue(json(state));
  await userEvent.click(screen.getByRole('button', { name: 'Tentar novamente' }));
  expect(await screen.findByText('Sem correspondência na blocklist.')).toBeTruthy();
  expect(fetch.mock.calls.every((call) => call[1].method !== 'POST')).toBe(true);
});

it('motivo armazenado renderiza HTML como texto', () => {
  const html = '<script>window.xss=1</script><img onerror=alert(1)>';
  mount({ ...blocked, registro: { ...blocked.registro!, motivo: html } });
  expect(screen.getByText(html)).toBeTruthy();
  expect(document.querySelectorAll('.block-section script, .block-section img')).toHaveLength(0);
});

it('falha ambigua sem persistencia exige verificacao explicita antes de nova confirmacao', async () => {
  const fetch = vi.fn().mockImplementation((_url: string, options: RequestInit) => options.method === 'POST'
    ? Promise.reject(new TypeError('Failed to fetch')) : Promise.resolve(json(state)));
  vi.stubGlobal('fetch', fetch); mount(state); await confirm();
  await screen.findByRole('button', { name: 'Verificar estado antes de reenviar' });
  expect((screen.getByRole('button', { name: 'Bloquear / opt-out' }) as HTMLButtonElement).disabled).toBe(true);
  await userEvent.click(screen.getByRole('button', { name: 'Verificar estado antes de reenviar' }));
  await waitFor(() => expect((screen.getByRole('button', { name: 'Bloquear / opt-out' }) as HTMLButtonElement).disabled).toBe(false));
  expect(fetch.mock.calls.filter((call) => call[1].method === 'POST')).toHaveLength(1);
});

it('sucesso tardio apos logout nao recria caches protegidos', async () => {
  let resolve!: (response: Response) => void;
  vi.stubGlobal('fetch', vi.fn().mockReturnValue(new Promise<Response>((done) => { resolve = done; })));
  mount(state); await confirm();
  queryClient.setQueryData(['sessao'], null);
  queryClient.removeQueries({ queryKey: ['block'] });
  resolve(json(blocked, 201));
  await screen.findByLabelText('Usuário');
  await waitFor(() => expect(queryClient.isMutating()).toBe(0));
  expect(queryClient.getQueryData(['block', 'block-test'])).toBeUndefined();
});
