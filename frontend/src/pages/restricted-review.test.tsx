import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClientProvider } from '@tanstack/react-query';
import { Link, MemoryRouter, Route, Routes, useLocation } from 'react-router';
import { queryClient, type LeadDetail } from '../queries';
import type { Tracking, HistoryRecord } from '../queries/opportunity-history';
import { readPending, savePending } from '../queries/opportunity-pending';
import { saveProcessPending, type ProcessRecord } from '../queries/process-evidence';
import { qualityFixture } from '../test/quality-fixture';
import { LeadDetailPage } from './LeadDetailPage';
import { OpportunitiesPage } from './OpportunitiesPage';
import { LoginPage } from './LoginPage';
import { AppLayout } from '../layout/AppLayout';
import { ReviewRouteGuard } from '../layout/ReviewRouteGuard';
import { OpportunityQualification } from '../features/leads/OpportunityQualification';

const uuid = 'fb39a810-fb6d-448d-a511-34a3f13e03d4';
const lead: LeadDetail = {
  place_id: 'artificial', display_name: 'Empresa artificial', cidade: 'Teste', bloqueado: true,
  formatted_address: null, website_uri: 'https://site.example', national_phone_number: null,
  rating: null, user_rating_count: null, presence_level: null, presence_level_registrado: null,
  presence_evidence: null, status_lead: 'novo', score: 0, score_registrado: 0,
  coletado_em: '2026-10-13T12:00:00', checado_em: '2026-10-13T12:00:00', website_status_code: 404, has_ssl: false,
  has_mobile_viewport: null, copyright_year: null, emails: 'artificial@example.test',
  instagram_url: 'https://social.example', facebook_url: null, whatsapp_url: 'https://wa.me/000000',
  tech_detected: null, enriquecido_em: null, business_status: null,
  google_maps_uri: 'https://maps.example', primary_type_display_name: null,
};
const tracking: Tracking = {
  opportunity_id: 1, assessment_id: 1, place_id: lead.place_id, contexto: 'a'.repeat(64), atual: true,
  qualificacao: null, snapshot: { schema_version: 1, resultado: 'avaliado', motivo: 'Evidencia artificial', evidencias: [{ campo: 'website_uri', valor: 'https://site.example', origem: 'cadastro_local', estado: 'registrado' }], limitacoes: [] },
  qualidade: qualityFixture, incompatibilidade: false, revisoes: { items: [], total: 0, pagina: 1, paginas: 1 },
  eventos: { items: [], total: 0, pagina: 1, paginas: 1 }, reconciliado: null,
};
const review: HistoryRecord = { id: 1, opportunity_id: 1, assessment_id: 1, place_id: lead.place_id,
  request_id: uuid, operacao: 'registrar', raiz_id: 1, alvo_id: null, decisao: 'confirmada', tipo: null,
  canal: null, observacao: 'Decisao artificial', motivo: null, autor: 'artificial', registrado_em: '2026-10-13T12:00:00', contexto: tracking.contexto, vigente: true, historico: false };
const process: ProcessRecord = { id: 1, raiz_id: 1, alvo_id: null, place_id: lead.place_id, request_id: uuid,
  operacao: 'registrar', conteudo: { schema_version: 1, origem: 'relato_empresa', canal_fonte: 'telefone', processo: 'Processo artificial', necessidade_relatada: 'Necessidade artificial' },
  motivo: null, autor: 'artificial', registrado_em: '2026-10-13T12:00:00', contexto: tracking.contexto, vigente: true };
const opportunity = { id: 1, servico: 'Revisao artificial', fato: 'Fato artificial', inferencia: 'Inferencia artificial', confianca: 'baixa', motivo_confianca: 'Fixture' };
const assessment = { id: 1, estado: 'atual', snapshot: tracking.snapshot, oportunidades: [opportunity], criado_em: '2026-10-13T12:00:00', autor: 'artificial', rules_version: 'fixture' };
const json = (value: unknown) => new Response(JSON.stringify(value));
function mode(value: string) { const meta = document.createElement('meta'); meta.name = 'mapscout-modo-revisao'; meta.content = value; document.head.append(meta); }
beforeEach(() => { queryClient.clear(); queryClient.setDefaultOptions({ queries: { retry: false, staleTime: 30_000 } }); queryClient.setQueryData(['sessao'], { usuario: 'artificial' }); sessionStorage.clear(); });
afterEach(() => { cleanup(); queryClient.clear(); sessionStorage.clear(); document.head.querySelectorAll('meta[name="mapscout-modo-revisao"]').forEach(tag => tag.remove()); vi.unstubAllGlobals(); });
function Catalog() { const location = useLocation(); return <><p>Catalogo artificial{location.search}</p><Link to="/operacoes">Navegacao antiga artificial</Link></>; }
function mount(path: string, from?: string) {
  return render(<QueryClientProvider client={queryClient}><MemoryRouter initialEntries={[{ pathname: path.split('?')[0], search: path.includes('?') ? `?${path.split('?')[1]}` : '', state: { from } }]}><ReviewRouteGuard><Routes>
    <Route path="login" element={<LoginPage />} /><Route element={<AppLayout />}>
      <Route path="oportunidades" element={<Catalog />} /><Route path="leads/:id" element={<LeadDetailPage />} />
      <Route path="*" element={<p>Operacional proibido</p>} />
    </Route>
  </Routes></ReviewRouteGuard></MemoryRouter></QueryClientProvider>);
}
function mockReads() {
  const fetch = vi.fn().mockImplementation((url: string, options: RequestInit) => {
    if (options?.method === 'POST' && url.endsWith('/logout')) return Promise.resolve(new Response(null, { status: 204 }));
    if (url === '/api/v1/leads/artificial') return Promise.resolve(json(lead));
    if (url.includes('/acompanhamento')) return Promise.resolve(json(tracking));
    if (url.endsWith('/oportunidades')) return Promise.resolve(json(assessment));
    if (url.includes('/oportunidades/historico')) return Promise.resolve(json({ items: [], pagina: 1, paginas: 1, total: 0 }));
    if (url.includes('/leads/artificial/relatos?')) return Promise.resolve(json({ items: [process], pagina: 1, paginas: 1, total: 1 }));
    if (url.endsWith('/relatos/1/avaliacao')) return Promise.resolve(json(assessment));
    if (url.includes('/relatos/1/historico')) return Promise.resolve(json({ items: [process], pagina: 1, paginas: 1, total: 1 }));
    if (url.endsWith('/relatos/1')) return Promise.resolve(json(process));
    throw new Error(`Unexpected request: ${url}`);
  });
  vi.stubGlobal('fetch', fetch); return fetch;
}

it.each(['consulta', 'qualificacao'])('keeps technical/human snapshots and history without contact or forbidden reads in %s', async value => {
  mode(value); const fetch = mockReads();
  savePending('artificial', { request_id: uuid, opportunity_id: 1, tipo: 'eventos' });
  saveProcessPending('artificial', { request_id: uuid, place_id: lead.place_id, raiz_id: 1, tipo: 'relato' });
  queryClient.setQueryData(['opportunity-approach', 1], { estado: 'cache_valido', abordagem: { mensagem_whatsapp: 'Cache comercial proibido' } });
  mount('/leads/artificial?origem=oportunidades&pagina=2&cidade=Teste&oportunidade=1');
  await screen.findByRole('heading', { name: lead.display_name });
  await screen.findByText('Fato artificial');
  expect(screen.getByRole('link', { name: 'Voltar às oportunidades' }).getAttribute('href')).toContain('pagina=2');
  await userEvent.click(await screen.findByRole('button', { name: 'Examinar relato' }));
  await screen.findByRole('heading', { name: 'Necessidade #1' });
  await userEvent.click(screen.getByRole('button', { name: 'Histórico do relato' }));
  await screen.findByText('Conteúdo original e proveniência');
  for (const name of [/Novo relato/, /Corrigir relato/, /Anular relato/, /Avaliar/, /Reavaliar/, /abordagem/i, /Copiar/, /Consultar recibo do relato/, /Consultar ação pendente/]) expect(screen.queryByRole('button', { name })).toBeNull();
  expect(screen.queryByText('Cache comercial proibido')).toBeNull();
  expect(screen.queryByRole('form', { name: 'Registrar evento comercial' })).toBeNull();
  expect(screen.queryAllByRole('form', { name: 'Registrar decisão humana' }).length).toBe(value === 'consulta' ? 0 : 2);
  expect(document.querySelector('a[href^="http"],a[href^="mailto:"],a[href^="tel:"],a[href*="legado"]')).toBeNull();
  expect(fetch.mock.calls.every(([url, options]) => !options.method && !/abordagem|notas|block|operacoes|recibos/.test(String(url)))).toBe(true);
});

it.each(['/', '/operacoes', '/configuracoes', '/leads', '/kanban'])('redirects client entry %s and stale client navigation without operational calls', async path => {
  mode('consulta'); const fetch = mockReads(); mount(path);
  await screen.findByText('Catalogo artificial');
  await userEvent.click(screen.getByRole('link', { name: 'Navegacao antiga artificial' }));
  expect(await screen.findByText('Catalogo artificial')).toBeTruthy();
  expect(screen.queryByText('Operacional proibido')).toBeNull(); expect(fetch).not.toHaveBeenCalled();
});

it('restricted login defaults to catalog and logout clears caches and pending state', async () => {
  mode('consulta'); const fetch = mockReads(); mount('/login', '/operacoes');
  await screen.findByText('Catalogo artificial');
  savePending('artificial', { request_id: uuid, opportunity_id: 1, tipo: 'eventos' });
  await userEvent.click(screen.getByRole('button', { name: 'Sair' }));
  await screen.findByLabelText('Usuário');
  expect(queryClient.getQueryData(['sessao'])).toBeNull(); expect(sessionStorage.length).toBe(0);
  expect(fetch.mock.calls).toHaveLength(1); expect(fetch.mock.calls[0][0]).toBe('/api/v1/logout');
  expect(screen.queryByRole('link', { name: 'Painel anterior' })).toBeNull();
});

it('direct lead returns to catalog and catalog suppresses batch invitation', async () => {
  mode('consulta'); mockReads(); const view = mount('/leads/artificial');
  await screen.findByRole('heading', { name: lead.display_name });
  expect(screen.getByRole('link', { name: 'Voltar às oportunidades' }).getAttribute('href')).toBe('/oportunidades');
  view.unmount();
  queryClient.setQueryData(['opportunity-discovery', ''], { opcoes: [], items: [], total: 0, leads_distintos: 0, pagina: 1, paginas: 1 });
  render(<QueryClientProvider client={queryClient}><MemoryRouter><OpportunitiesPage /></MemoryRouter></QueryClientProvider>);
  expect(screen.queryByRole('link', { name: /Selecionar empresas/ })).toBeNull();
});

it.each(['consulta', 'qualificacao'])('gates review corrections and commercial event actions in %s', async value => {
  mode(value); const fetch = vi.fn().mockResolvedValue(json(tracking)); vi.stubGlobal('fetch', fetch);
  queryClient.setQueryData(['opportunity-history', 1, 1, 1], { ...tracking, atual: false,
    revisoes: { ...tracking.revisoes, items: [{ ...review, historico: true }], total: 1 },
    eventos: { ...tracking.eventos, items: [{ ...review, id: 2, decisao: null, tipo: 'contato_realizado' }], total: 1 } });
  render(<QueryClientProvider client={queryClient}><OpportunityQualification id={1} leadId={lead.place_id} /></QueryClientProvider>);
  expect(screen.queryByRole('button', { name: 'Corrigir #2' })).toBeNull(); expect(screen.queryByRole('button', { name: 'Anular #2' })).toBeNull();
  if (value === 'consulta') { expect(screen.queryByRole('button', { name: 'Corrigir #1' })).toBeNull(); return; }
  await userEvent.click(screen.getByRole('button', { name: 'Anular #1' }));
  const form = within(screen.getByRole('form', { name: 'Confirmar anulação' }));
  await userEvent.type(form.getByLabelText('Motivo da anulação'), 'Correcao artificial');
  await userEvent.click(form.getByLabelText('Confirmo esta declaração manual e sua anulação auditável'));
  expect((form.getByRole('button', { name: 'Confirmar anulação' }) as HTMLButtonElement).disabled).toBe(true);
  await userEvent.click(form.getByLabelText('Confirmo atribuição ao assessment histórico #1'));
  fetch.mockImplementation((_url: string, options: RequestInit) => options.method === 'POST' ? Promise.resolve(json({ ...review, request_id: JSON.parse(String(options.body)).request_id })) : Promise.resolve(json(tracking)));
  await userEvent.click(form.getByRole('button', { name: 'Confirmar anulação' }));
  await waitFor(() => expect(readPending('artificial', 1)).toBeNull());
  const posts = fetch.mock.calls.filter(([, options]) => options.method === 'POST');
  expect(posts).toHaveLength(1); expect(posts[0][0]).toBe('/api/v1/oportunidades/1/revisoes');
  expect(JSON.parse(String(posts[0][1].body))).toMatchObject({ operacao: 'anular', alvo_id: 1, confirmar_historico: true, contexto: tracking.contexto });
});
