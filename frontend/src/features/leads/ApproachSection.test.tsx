import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { act, cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes } from 'react-router';
import { queryClient, type Approach } from '../../queries';
import { ApproachSection } from './ApproachSection';
import { AppLayout } from '../../layout/AppLayout';
import { LoginPage } from '../../pages/LoginPage';
vi.mock('../../queries/operations', () => ({ OperationsSync: () => null }));

const absent: Approach = { estado: 'ausente', abordagem: null, whatsapp_url: null };
const generated: Approach = { estado: 'gerada', whatsapp_url: 'https://wa.me/5511999998888?text=Texto', abordagem: {
  gancho_comercial: 'Gancho existente', justificativa: 'Evidência existente', mensagem_whatsapp: '<script>alert(1)</script> Texto WhatsApp', mensagem_email: 'Texto e-mail',
} };
const json = (value: unknown, status = 200) => new Response(JSON.stringify(value), { status });
beforeEach(() => {
  queryClient.clear();
  Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: vi.fn().mockResolvedValue(undefined) } });
});
afterEach(() => { cleanup(); queryClient.clear(); vi.unstubAllGlobals(); vi.restoreAllMocks(); });
function mount(initial?: Approach) {
  queryClient.setQueryData(['sessao'], { usuario: 'admin' });
  if (initial) queryClient.setQueryData(['approach', 'a'], initial);
  render(<QueryClientProvider client={queryClient}><MemoryRouter initialEntries={['/leads/a?cidade=Campinas&pagina=2']}><Routes>
    <Route path="login" element={<LoginPage />} /><Route element={<AppLayout />}><Route path="leads/:id" element={<ApproachSection id="a" />} /></Route>
  </Routes></MemoryRouter></QueryClientProvider>);
}

it('loading, ausencia e GET nao disparam geracao', async () => {
  let resolve!: (response: Response) => void;
  const fetch = vi.fn().mockReturnValue(new Promise<Response>((done) => { resolve = done; }));
  vi.stubGlobal('fetch', fetch); mount();
  expect(screen.getByRole('status')).toBeTruthy();
  resolve(json(absent));
  await screen.findByText('Nenhuma abordagem válida disponível.');
  expect(fetch).toHaveBeenCalledTimes(1);
  expect(fetch.mock.calls[0][1].method).toBeUndefined();
});

it('geracao explicita, pending e cache seletivo sem enviar mensagem', async () => {
  let resolve!: (response: Response) => void;
  const fetch = vi.fn().mockReturnValue(new Promise<Response>((done) => { resolve = done; }));
  vi.stubGlobal('fetch', fetch);
  queryClient.setQueryData(['export-preview', ''], { original: true });
  queryClient.setQueryData(['notas', 'a'], { items: [] });
  mount(absent);
  expect(fetch).not.toHaveBeenCalled();
  await userEvent.click(screen.getByRole('button', { name: 'Gerar / obter abordagem' }));
  expect(screen.getByRole('button', { name: 'Gerando abordagem...' }).hasAttribute('disabled')).toBe(true);
  expect(JSON.parse(fetch.mock.calls[0][1].body)).toEqual({ confirmar: true });
  resolve(json(generated));
  await screen.findByText('Abordagem recém-gerada.', {}, { timeout: 5000 });
  expect(queryClient.getQueryData(['approach', 'a'])).toEqual(generated);
  expect(queryClient.getQueryState(['export-preview', ''])?.isInvalidated).toBe(true);
  expect(queryClient.getQueryState(['notas', 'a'])?.isInvalidated).toBe(false);
  expect(fetch.mock.calls.filter((call) => call[1].method === 'POST')).toHaveLength(1);
  expect(screen.getByRole('link', { name: 'Abrir WhatsApp' }).getAttribute('rel')).toBe('noopener noreferrer');
});

it('texto comum, copiar WhatsApp/e-mail e falha de clipboard', async () => {
  mount(generated);
  expect(screen.getByLabelText('Rascunho WhatsApp')).toHaveProperty('value', generated.abordagem!.mensagem_whatsapp);
  expect(document.querySelectorAll('.approach-section script')).toHaveLength(0);
  await userEvent.click(screen.getByRole('button', { name: 'Copiar WhatsApp' }));
  expect(navigator.clipboard.writeText).toHaveBeenCalledWith(generated.abordagem!.mensagem_whatsapp);
  await screen.findByText('Texto copiado.');
  await userEvent.click(screen.getByRole('button', { name: 'Copiar e-mail' }));
  expect(navigator.clipboard.writeText).toHaveBeenCalledWith('Texto e-mail');
  vi.mocked(navigator.clipboard.writeText).mockRejectedValueOnce(new Error('Negado'));
  await userEvent.click(screen.getByRole('button', { name: 'Copiar WhatsApp' }));
  await screen.findByText(/Não foi possível copiar/);
});

it.each([null, 'javascript:alert(1)', 'https://externo.example/5511999998888', 'https://wa.me@externo.example/123'])('WhatsApp inseguro/ausente %s nao cria link', (url) => {
  mount({ ...generated, whatsapp_url: url });
  expect(screen.queryByRole('link', { name: 'Abrir WhatsApp' })).toBeNull();
  expect(screen.getByText('Telefone válido não disponível.')).toBeTruthy();
});

it('cache incompatível não é apresentado como abordagem válida', () => {
  mount({ ...absent, estado: 'cache_invalido' });
  expect(screen.getByText(/O cache existente está incompatível/)).toBeTruthy();
  expect(screen.queryByRole('button', { name: 'Copiar WhatsApp' })).toBeNull();
});

it.each([403, 404, 409, 422])('falha %s permite tentativa consciente sem retry automático', async (status) => {
  const fetch = vi.fn().mockResolvedValue(json({ detail: 'Operação recusada', codigo: 'falha_ancoragem' }, status));
  vi.stubGlobal('fetch', fetch); mount(absent);
  await userEvent.click(screen.getByRole('button', { name: 'Gerar / obter abordagem' }));
  await screen.findByRole('alert');
  expect(fetch).toHaveBeenCalledTimes(1);
  expect(queryClient.getQueryData(['approach', 'a'])).toEqual(absent);
});

it.each([0, 503])('falha ambigua %s reconcilia e nao repete POST', async (status) => {
  const fetch = vi.fn().mockImplementation((_url: string, options: RequestInit) => options.method === 'POST'
    ? status ? Promise.resolve(json({ detail: 'Falha de geração' }, status)) : Promise.reject(new TypeError('Failed to fetch'))
    : Promise.resolve(json({ ...generated, estado: 'cache_valido' })));
  vi.stubGlobal('fetch', fetch); mount(absent);
  await userEvent.click(screen.getByRole('button', { name: 'Gerar / obter abordagem' }));
  await screen.findByRole('button', { name: 'Verificar abordagem antes de repetir' });
  expect(fetch.mock.calls.filter((call) => call[1].method === 'POST')).toHaveLength(1);
  await userEvent.click(screen.getByRole('button', { name: 'Verificar abordagem antes de repetir' }));
  await waitFor(() => expect(screen.queryByRole('alert')).toBeNull());
  expect(screen.getByText('Abordagem recuperada de cache válido.')).toBeTruthy();
});

it('401 expira sessao e limpa cache', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(json({ detail: 'Expirada' }, 401)));
  mount(absent);
  await userEvent.click(screen.getByRole('button', { name: 'Gerar / obter abordagem' }));
  await screen.findByLabelText('Usuário');
  expect(queryClient.getQueryData(['sessao'])).toBeNull();
  expect(queryClient.getQueryData(['approach', 'a'])).toBeUndefined();
});

it('edicao local copia e monta WhatsApp sem alterar DTO ou enviar request', async () => {
  const fetch = vi.fn(); vi.stubGlobal('fetch', fetch); mount(generated);
  const edited = '<img onerror=alert(1)> Ajuste humano & texto\nOutra linha';
  await userEvent.clear(screen.getByLabelText('Rascunho WhatsApp'));
  await userEvent.type(screen.getByLabelText('Rascunho WhatsApp'), edited);
  expect(screen.getByText(/Alterações humanas não são verificadas/)).toBeTruthy();
  await userEvent.click(screen.getByRole('button', { name: 'Copiar WhatsApp' }));
  expect(navigator.clipboard.writeText).toHaveBeenCalledWith(edited);
  const url = new URL(screen.getByRole('link', { name: 'Abrir WhatsApp' }).getAttribute('href')!);
  expect(url.hostname).toBe('wa.me'); expect(url.pathname).toBe('/5511999998888');
  expect(url.searchParams.get('text')).toBe(edited);
  expect(queryClient.getQueryData(['approach', 'a'])).toEqual(generated);
  expect(document.querySelector('.approach-section img')).toBeNull();
  expect(fetch).not.toHaveBeenCalled();
  await userEvent.click(screen.getByRole('button', { name: 'Restaurar texto original' }));
  expect(screen.getByLabelText('Rascunho WhatsApp')).toHaveProperty('value', generated.abordagem!.mensagem_whatsapp);
});

it('abordagem substituida descarta rascunho mas refetch identico conserva edicao', async () => {
  mount(generated);
  await userEvent.clear(screen.getByLabelText('Rascunho WhatsApp'));
  await userEvent.type(screen.getByLabelText('Rascunho WhatsApp'), 'Local');
  await act(() => { queryClient.setQueryData(['approach', 'a'], structuredClone(generated)); });
  expect(screen.getByLabelText('Rascunho WhatsApp')).toHaveProperty('value', 'Local');
  await act(() => { queryClient.setQueryData(['approach', 'a'], { ...generated, abordagem: { ...generated.abordagem!, mensagem_whatsapp: 'Outra abordagem' } }); });
  await waitFor(() => expect(screen.getByLabelText('Rascunho WhatsApp')).toHaveProperty('value', 'Outra abordagem'));
});

it('troca de lead e retorno nao recuperam rascunho anterior', async () => {
  queryClient.setQueryData(['approach', 'a'], generated);
  queryClient.setQueryData(['approach', 'b'], { ...generated, abordagem: { ...generated.abordagem!, mensagem_whatsapp: 'Lead B' } });
  const view = render(<QueryClientProvider client={queryClient}><ApproachSection id="a" /></QueryClientProvider>);
  await userEvent.clear(screen.getByLabelText('Rascunho WhatsApp'));
  await userEvent.type(screen.getByLabelText('Rascunho WhatsApp'), 'Somente A');
  view.rerender(<QueryClientProvider client={queryClient}><ApproachSection id="b" /></QueryClientProvider>);
  expect(screen.getByLabelText('Rascunho WhatsApp')).toHaveProperty('value', 'Lead B');
  view.rerender(<QueryClientProvider client={queryClient}><ApproachSection id="a" /></QueryClientProvider>);
  expect(screen.getByLabelText('Rascunho WhatsApp')).toHaveProperty('value', generated.abordagem!.mensagem_whatsapp);
});

it('rascunho vazio bloqueia copia e link, sem persistir o vazio', async () => {
  mount(generated); await userEvent.clear(screen.getByLabelText('Rascunho WhatsApp'));
  expect(screen.getByRole('button', { name: 'Copiar WhatsApp' }).hasAttribute('disabled')).toBe(true);
  expect(screen.queryByRole('link', { name: 'Abrir WhatsApp' })).toBeNull();
  expect(screen.getByRole('alert')).toBeTruthy();
  expect(queryClient.getQueryData(['approach', 'a'])).toEqual(generated);
});
