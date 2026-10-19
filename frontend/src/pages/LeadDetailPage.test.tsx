import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router';
import { queryClient, type LeadDetail } from '../queries';
import { LeadDetailPage } from './LeadDetailPage';
import { LeadTable } from '../components/LeadTable';
import { LoginPage } from './LoginPage';
import { AppLayout } from '../layout/AppLayout';
vi.mock('../queries/operations', () => ({ OperationsSync: () => null }));

const detail: LeadDetail = {
  bloqueado: false,
  place_id: 'audit', display_name: 'Empresa auditada', cidade: 'Campinas',
  formatted_address: 'Rua A, 10', website_uri: 'https://empresa.example',
  national_phone_number: null, rating: 0, user_rating_count: 0,
  presence_level: null, presence_level_registrado: null, presence_evidence: 'Texto observado, sem recomendação',
  status_lead: 'novo', score: 0, score_registrado: 0, coletado_em: '2026-10-06T12:00:00',
  checado_em: '2026-10-06T12:00:00', website_status_code: null, has_ssl: false,
  has_mobile_viewport: null, copyright_year: null, emails: null,
  instagram_url: 'javascript:alert(1)', facebook_url: 'data:text/html,unsafe',
  whatsapp_url: 'https://wa.me/5511999999999', tech_detected: null,
  enriquecido_em: null, business_status: null, google_maps_uri: null, primary_type_display_name: null,
};
beforeEach(() => queryClient.clear());
afterEach(() => { cleanup(); queryClient.clear(); vi.unstubAllGlobals(); });
function List() {
  const location = useLocation();
  return <><p data-testid="context">{location.search}</p><LeadTable leads={[detail]} /></>;
}
function mount(path = '/leads/audit') {
  queryClient.setQueryData(['sessao'], { usuario: 'admin' });
  queryClient.setQueryData(['process-evidence', 'audit', 1], { items: [], total: 0, pagina: 1, paginas: 1 });
  queryClient.setQueryData(['approach', 'audit'], { estado: 'ausente', abordagem: null, whatsapp_url: null });
  queryClient.setQueryData(['block', 'audit'], { bloqueado: false, registro: null, identificadores: { place_id: 'audit', telefone_e164: null, dominio: null, dominio_aplicavel: false } });
  return render(<QueryClientProvider client={queryClient}><MemoryRouter initialEntries={[path]}><Routes>
    <Route path="login" element={<LoginPage />} />
    <Route element={<AppLayout />}><Route path="leads/:id" element={<LeadDetailPage />} /><Route path="leads" element={<List />} /></Route>
  </Routes></MemoryRouter></QueryClientProvider>);
}
function json(value: unknown, status = 200) { return new Response(JSON.stringify(value), { status }); }
it('renderiza dados reais, zero, false e null e protege links externos', async () => {
  vi.stubGlobal('fetch', vi.fn().mockImplementation((url: string) => Promise.resolve(json(url.endsWith('/notas') ? { items: [] } : detail))));
  mount();
  expect(await screen.findByRole('heading', { name: detail.display_name })).toBeTruthy();
  expect(screen.getByText('Não classificado')).toBeTruthy();
  expect(screen.getByText('Não analisado')).toBeTruthy();
  expect(screen.getByText('Não')).toBeTruthy();
  expect(screen.getByText(detail.presence_evidence!)).toBeTruthy();
  expect(screen.getAllByText('0').length).toBeGreaterThan(1);
  const external = screen.getAllByRole('link').filter((link) => link.getAttribute('target') === '_blank');
  expect(external).toHaveLength(2);
  for (const link of external) expect(link.getAttribute('rel')).toBe('noopener noreferrer');
  expect(screen.getByText(detail.instagram_url!).closest('a')).toBeNull();
  expect(screen.getByText(detail.facebook_url!).closest('a')).toBeNull();
  expect(screen.getAllByText('Não registrado').length).toBeGreaterThan(0);
});
it('exibe loading enquanto consulta esta pendente', () => {
  vi.stubGlobal('fetch', vi.fn().mockReturnValue(new Promise(() => {})));
  mount();
  expect(screen.getByRole('status')).toBeTruthy();
});
it('404 nao tenta novamente automaticamente', async () => {
  const fetch = vi.fn().mockResolvedValue(json({ detail: 'Lead nao encontrado.' }, 404));
  vi.stubGlobal('fetch', fetch);
  mount();
  expect(await screen.findByRole('heading', { name: 'Lead não encontrado' })).toBeTruthy();
  expect(fetch).toHaveBeenCalledTimes(1);
});
it('erro permite retry e recupera os dados', async () => {
  const fetch = vi.fn().mockImplementation(() => Promise.resolve(json({ detail: 'Indisponivel' }, 503)));
  vi.stubGlobal('fetch', fetch);
  mount();
  await screen.findByRole('alert', {}, { timeout: 5000 });
  fetch.mockImplementation((url: string) => Promise.resolve(json(url.endsWith('/notas') ? { items: [] } : detail)));
  await userEvent.click(screen.getByRole('button', { name: 'Tentar novamente' }));
  expect(await screen.findByRole('heading', { name: detail.display_name })).toBeTruthy();
});
it('401 no detalhe limpa sessao e leva ao login', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(json({ detail: 'Expirada' }, 401)));
  mount();
  expect(await screen.findByLabelText('Usuário')).toBeTruthy();
  expect(queryClient.getQueryData(['sessao'])).toBeNull();
});
it('lista, detalhe e retorno preservam todos os parametros', async () => {
  vi.stubGlobal('fetch', vi.fn().mockImplementation((url: string) => Promise.resolve(json(url.endsWith('/notas') ? { items: [] } : detail))));
  const params = '?busca=Empresa&cidade=Campinas&nivel=8&status_lead=novo&min_score=0&ordenacao=recentes&pagina=2&limite=10';
  mount(`/leads${params}`);
  await userEvent.click(screen.getByRole('link', { name: detail.display_name }));
  await screen.findByRole('heading', { name: detail.display_name });
  expect(screen.getByRole('link', { name: 'Voltar à lista' }).getAttribute('href')).toBe(`/leads${params}`);
  await userEvent.click(screen.getByRole('link', { name: 'Voltar à lista' }));
  await waitFor(() => expect(screen.getByTestId('context').textContent).toBe(params));
});
