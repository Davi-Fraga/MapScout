import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes } from 'react-router';
import { queryClient, type Note, type Notes } from '../../queries';
import { NotesSection } from './NotesSection';
import { AppLayout } from '../../layout/AppLayout';
vi.mock('../../queries/operations', () => ({ OperationsSync: () => null }));
import { LoginPage } from '../../pages/LoginPage';

const note: Note = { id: 1, place_id: 'notes-test', autor: 'admin', texto: 'Nota existente', criado_em: '2026-10-06T12:00:00' };
const json = (value: unknown, status = 200) => new Response(JSON.stringify(value), { status });
beforeEach(() => queryClient.clear());
afterEach(() => { cleanup(); queryClient.clear(); vi.unstubAllGlobals(); });
function mount(initial?: Notes) {
  queryClient.setQueryData(['sessao'], { usuario: 'admin' });
  if (initial) queryClient.setQueryData(['notas', note.place_id], initial);
  render(<QueryClientProvider client={queryClient}><MemoryRouter initialEntries={['/leads/notes-test?cidade=Campinas']}><Routes>
    <Route path="login" element={<LoginPage />} /><Route element={<AppLayout />}><Route path="leads/:id" element={<NotesSection id={note.place_id} />} /></Route>
  </Routes></MemoryRouter></QueryClientProvider>);
}
async function submit(text = 'Nova nota') {
  await userEvent.type(screen.getByLabelText('Nova nota'), text);
  await userEvent.click(screen.getByRole('button', { name: 'Adicionar nota' }));
}

it('historico exibe autor, data UTC e HTML malicioso como texto', async () => {
  const malicious = '<script>window.xss=1</script><img src=x onerror="window.xss=2">';
  mount({ items: [{ ...note, texto: malicious, autor: '<img onerror=alert(1)>' }] });
  expect(screen.getByText(malicious)).toBeTruthy();
  expect(screen.getByText('<img onerror=alert(1)>')).toBeTruthy();
  expect(screen.getByText('06/10/2026, 12:00 UTC')).toBeTruthy();
  expect(document.querySelectorAll('.note-history script, .note-history img')).toHaveLength(0);
});

it('loading e empty state sem dados inventados', async () => {
  let resolve!: (value: Response) => void;
  vi.stubGlobal('fetch', vi.fn().mockReturnValue(new Promise<Response>((done) => { resolve = done; })));
  mount();
  expect(screen.getByRole('status')).toBeTruthy();
  resolve(json({ items: [] }));
  expect(await screen.findByText('Nenhuma nota registrada.')).toBeTruthy();
});

it('adiciona apenas apos confirmacao, refaz historico e limpa formulario', async () => {
  let resolve!: (value: Response) => void;
  const created = { ...note, id: 2, texto: 'Nova nota', criado_em: '2026-10-06T12:01:00' };
  const fetch = vi.fn().mockImplementation((_url: string, options: RequestInit) => {
    if (options.method === 'POST') {
      expect(JSON.parse(String(options.body))).toEqual({ texto: 'Nova nota' });
      return new Promise<Response>((done) => { resolve = done; });
    }
    return Promise.resolve(json({ items: [created, note] }));
  });
  vi.stubGlobal('fetch', fetch);
  const unrelated = [['lead', note.place_id], ['leads', 'cidade=Campinas'], ['dashboard']];
  for (const key of unrelated) queryClient.setQueryData(key, { untouched: true });
  mount({ items: [note] });
  await submit();
  expect(screen.queryByText('Nova nota', { selector: '.note-text' })).toBeNull();
  expect((screen.getByRole('button', { name: 'Salvando nota...' }) as HTMLButtonElement).disabled).toBe(true);
  resolve(json(created, 201));
  await screen.findByText('Nota adicionada.');
  expect((screen.getByLabelText('Nova nota') as HTMLTextAreaElement).value).toBe('');
  expect(queryClient.getQueryData(['notas', note.place_id])).toEqual({ items: [created, note] });
  expect(fetch).toHaveBeenCalledTimes(2);
  for (const key of unrelated) {
    expect(queryClient.getQueryData(key)).toEqual({ untouched: true });
    expect(queryClient.getQueryState(key)?.isInvalidated).toBe(false);
  }
});

it.each([403, 404, 422])('falha %s nao cria nota local e permite corrigir/retry', async (code) => {
  let fail = true;
  const created = { ...note, id: 2, texto: 'Nova nota' };
  vi.stubGlobal('fetch', vi.fn().mockImplementation((_url: string, options: RequestInit) => {
    if (options.method !== 'POST') return Promise.resolve(json({ items: [created] }));
    return Promise.resolve(fail ? json({ detail: 'Recusado' }, code) : json(created, 201));
  }));
  mount({ items: [] });
  await submit();
  await screen.findByRole('alert');
  expect(queryClient.getQueryData(['notas', note.place_id])).toEqual({ items: [] });
  expect((screen.getByLabelText('Nova nota') as HTMLTextAreaElement).value).toBe('Nova nota');
  fail = false;
  await userEvent.click(screen.getByRole('button', { name: 'Tentar novamente' }));
  await screen.findByText('Nota adicionada.');
});

it('rede ambigua exige verificar historico e nunca reenvia automaticamente', async () => {
  let count = 0;
  const fetch = vi.fn().mockImplementation((_url: string, options: RequestInit) => {
    if (options.method === 'POST') { count++; return Promise.reject(new TypeError('offline')); }
    return Promise.resolve(json({ items: [] }));
  });
  vi.stubGlobal('fetch', fetch);
  mount({ items: [] });
  await submit();
  await screen.findByRole('alert');
  expect(count).toBe(1);
  expect((screen.getByRole('button', { name: 'Tentar novamente' }) as HTMLButtonElement).disabled).toBe(true);
  await userEvent.click(screen.getByRole('button', { name: 'Verificar histórico antes de reenviar' }));
  await waitFor(() => expect(screen.queryByRole('alert')).toBeNull());
  expect(count).toBe(1);
});

it('401 no POST expira sessao e limpa cache', async () => {
  vi.stubGlobal('fetch', vi.fn().mockImplementation(() => Promise.resolve(json({ detail: 'Expirada' }, 401))));
  mount({ items: [] });
  await submit();
  await screen.findByLabelText('Usuário');
  expect(queryClient.getQueryData(['sessao'])).toBeNull();
  expect(queryClient.getQueryData(['notas', note.place_id])).toBeUndefined();
});

it('erro de consulta oferece retry sem perder rascunho', async () => {
  let fail = true;
  vi.stubGlobal('fetch', vi.fn().mockImplementation(() => Promise.resolve(fail ? json({ detail: 'Indisponivel' }, 503) : json({ items: [] }))));
  mount();
  await userEvent.type(screen.getByLabelText('Nova nota'), 'Rascunho preservado');
  await screen.findByRole('alert', {}, { timeout: 5000 });
  fail = false;
  await userEvent.click(screen.getByRole('button', { name: 'Tentar novamente' }));
  await screen.findByText('Nenhuma nota registrada.');
  expect((screen.getByLabelText('Nova nota') as HTMLTextAreaElement).value).toBe('Rascunho preservado');
});

it('401 ao consultar notas tambem expira sessao', async () => {
  vi.stubGlobal('fetch', vi.fn().mockImplementation(() => Promise.resolve(json({ detail: 'Expirada' }, 401))));
  mount();
  await screen.findByLabelText('Usuário');
  expect(queryClient.getQueryData(['sessao'])).toBeNull();
});

it('POST tardio apos logout nao repovoa o historico', async () => {
  let resolve!: (value: Response) => void;
  vi.stubGlobal('fetch', vi.fn().mockReturnValue(new Promise<Response>((done) => { resolve = done; })));
  mount({ items: [] });
  await submit();
  const mutation = queryClient.getMutationCache().getAll()[0];
  queryClient.clear();
  queryClient.setQueryData(['sessao'], null);
  resolve(json({ ...note, texto: 'Nova nota' }, 201));
  await waitFor(() => expect(mutation.state.status).toBe('success'));
  expect(queryClient.getQueryData(['notas', note.place_id])).toBeUndefined();
});

it('leitura antiga em voo nao apaga a nota confirmada', async () => {
  let resolveOld!: (value: Response) => void;
  let signal: AbortSignal | null | undefined;
  let reads = 0;
  const created = { ...note, texto: 'Nova nota' };
  vi.stubGlobal('fetch', vi.fn().mockImplementation((_url: string, options: RequestInit) => {
    if (options.method === 'POST') return Promise.resolve(json(created, 201));
    if (++reads > 1) return Promise.resolve(json({ items: [created] }));
    signal = options.signal;
    return new Promise<Response>((done) => { resolveOld = done; });
  }));
  mount({ items: [] });
  const old = queryClient.refetchQueries({ queryKey: ['notas', note.place_id] });
  await submit();
  await screen.findByText('Nota adicionada.');
  expect(signal?.aborted).toBe(true);
  resolveOld(json({ items: [] }));
  await old;
  expect(queryClient.getQueryData(['notas', note.place_id])).toEqual({ items: [created] });
});
