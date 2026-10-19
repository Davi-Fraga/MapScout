import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes } from 'react-router';
import { queryClient } from '../queries';
import { LoginPage } from './LoginPage';
import { AppLayout } from '../layout/AppLayout';
vi.mock('../queries/operations', () => ({ OperationsSync: () => null }));
import { LeadsPage } from './LeadsPage';
import { Loading, ErrorState } from '../components/Feedback';

beforeEach(() => queryClient.clear());
afterEach(() => { cleanup(); queryClient.clear(); vi.unstubAllGlobals(); });
function mount(path = '/login') {
  render(<QueryClientProvider client={queryClient}><MemoryRouter initialEntries={[path]}><Routes>
    <Route path="/login" element={<LoginPage />} />
    <Route element={<AppLayout />}><Route index element={<p>Painel autenticado</p>} /><Route path="leads" element={<LeadsPage />} /></Route>
  </Routes></MemoryRouter></QueryClientProvider>);
}
it('login rejeitado apresenta erro sem sessao no storage', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('{"detail":"Credenciais invalidas"}', { status: 401 })));
  mount();
  await screen.findByLabelText('Usuário');
  await userEvent.type(screen.getByLabelText('Usuário'), 'admin');
  await userEvent.type(screen.getByLabelText('Senha'), 'errada');
  await userEvent.click(screen.getByRole('button', { name: 'Entrar' }));
  expect(await screen.findByRole('alert')).toBeTruthy();
  expect(localStorage.length).toBe(0);
  expect(sessionStorage.length).toBe(0);
});
it('login valido entra no painel', async () => {
  vi.stubGlobal('fetch', vi.fn()
    .mockResolvedValueOnce(new Response('{"detail":"Ausente"}', { status: 401 }))
    .mockResolvedValue(new Response('{"usuario":"admin"}')));
  mount();
  await screen.findByLabelText('Usuário');
  await userEvent.type(screen.getByLabelText('Usuário'), 'admin');
  await userEvent.type(screen.getByLabelText('Senha'), 'senha');
  await userEvent.click(screen.getByRole('button', { name: 'Entrar' }));
  expect(await screen.findByText('Painel autenticado')).toBeTruthy();
});
it('401 em uma consulta limpa sessao e retorna ao login', async () => {
  queryClient.setQueryData(['sessao'], { usuario: 'admin' });
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('{"detail":"Expirada"}', { status: 401 })));
  mount('/leads?cidade=Campinas');
  expect(await screen.findByLabelText('Usuário')).toBeTruthy();
  expect(queryClient.getQueryData(['sessao'])).toBeNull();
});
it('loading e erro tem feedback e tentativa de recuperação', async () => {
  const retry = vi.fn();
  const view = render(<Loading />);
  expect(screen.getByRole('status')).toBeTruthy();
  view.rerender(<ErrorState error={new Error('Servidor indisponivel')} retry={retry} />);
  expect(screen.getByRole('alert').textContent).toContain('Servidor indisponivel');
  await userEvent.click(screen.getByRole('button', { name: 'Tentar novamente' }));
  expect(retry).toHaveBeenCalledOnce();
});
