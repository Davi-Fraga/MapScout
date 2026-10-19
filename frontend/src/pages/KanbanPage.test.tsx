import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClientProvider } from '@tanstack/react-query';
import { Link, MemoryRouter, Route, Routes, useLocation } from 'react-router';
import { queryClient, type Lead } from '../queries';
import { leadReturn, normalizeKanbanParams, type Kanban } from '../queries/kanban';
import { statusOptions } from '../types/status-options';
import { KanbanPage } from './KanbanPage';
import { AppLayout } from '../layout/AppLayout';
import { LoginPage } from './LoginPage';
vi.mock('../queries/operations', () => ({ OperationsSync: () => null }));

const lead: Lead = { place_id: 'lead', display_name: 'Empresa <script>teste</script>', cidade: null, formatted_address: null, website_uri: 'javascript:alert(1)', national_phone_number: null, rating: 0, user_rating_count: 0, presence_level: null, presence_evidence: null, status_lead: 'novo', score: 0, bloqueado: false, coletado_em: '2026-10-07T12:00:00', checado_em: '2026-10-07T12:00:00' };
const json = (value: unknown, status = 200) => new Response(JSON.stringify(value), { status });
let records: Lead[];
const dashboard = { cidades: ['Campinas'], total_leads: 1, em_prospeccao: 0 };
function snapshot(search: string): Kanban {
  const params = new URLSearchParams(search);
  const selected = records.filter((item) => !params.get('status_lead') || item.status_lead === params.get('status_lead'));
  const page = (items: Lead[], key: string) => {
    const limit = Number(params.get('limite') || 25);
    const pages = Math.max(1, Math.ceil(items.length / limit));
    const current = Math.min(Number(params.get(key) || 1), pages);
    return { items: items.slice((current - 1) * limit, current * limit), total: items.length, pagina: current, total_paginas: pages };
  };
  return { colunas: statusOptions.map((status) => ({ status, ...page(selected.filter((item) => item.status_lead === status), `pagina_${status}`) })), inconsistencias: page(selected.filter((item) => !statusOptions.some((status) => status === item.status_lead)), 'pagina_inconsistentes'), total: selected.length, limite: Number(params.get('limite') || 25), ordenacao: 'score_desc' };
}
function Context() { const location = useLocation(); return <output data-testid="url">{location.pathname}{location.search}</output>; }
function Detail() { const destination = leadReturn(useLocation().search); return <Link to={destination.to}>{destination.label}</Link>; }
function mount(path = '/kanban') {
  queryClient.setQueryData(['sessao'], { usuario: 'admin' });
  render(<QueryClientProvider client={queryClient}><MemoryRouter initialEntries={[path]}><Context /><Routes><Route path="login" element={<LoginPage />} /><Route element={<AppLayout />}><Route path="kanban" element={<KanbanPage />} /><Route path="leads/:id" element={<Detail />} /></Route></Routes></MemoryRouter></QueryClientProvider>);
}
function mock() {
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    if (url.includes('/dashboard')) return json(dashboard);
    if (url.includes('/kanban')) return json(snapshot(url.split('?')[1] || ''));
    if (init?.method === 'PATCH') { const status = JSON.parse(String(init.body)).status_lead; records = records.map((item) => item.place_id === 'lead' ? { ...item, status_lead: status } : item); return json({ ...lead, status_lead: status }); }
    return json({ usuario: 'admin' });
  }));
}
beforeEach(() => { queryClient.clear(); records = [{ ...lead }]; });
afterEach(() => { cleanup(); queryClient.clear(); vi.unstubAllGlobals(); vi.restoreAllMocks(); });

it('mostra seis colunas, zero, ausencia de diagnostico e HTML como texto, sem links inseguros', async () => {
  mock(); mount();
  expect(await screen.findByRole('article', { name: lead.display_name })).toBeTruthy();
  expect(document.querySelectorAll('.kanban-column')).toHaveLength(6);
  expect(screen.getByText('Não classificado')).toBeTruthy();
  expect(screen.getByText('Cidade não informada')).toBeTruthy();
  expect(document.querySelector('.kanban-card .score')?.textContent).toBe('0');
  expect(document.querySelector('.kanban-card script')).toBeNull();
  expect(document.querySelector('a[href^="javascript:"]')).toBeNull();
  expect(document.querySelector('.kanban-card .rating')?.textContent).toContain('0 (0)');
});

it('historicos inconsistentes sao visiveis e nao criam setima coluna', async () => {
  records.push({ ...lead, place_id: 'antigo', display_name: 'Antigo', status_lead: 'historico' });
  mock(); mount();
  expect(await screen.findByRole('region', { name: 'Status históricos inconsistentes' })).toBeTruthy();
  expect(screen.getByText('Status registrado: historico')).toBeTruthy();
  expect(document.querySelectorAll('.kanban-column')).toHaveLength(6);
});

it('pagina independentemente, preserva contexto no detalhe e no retorno', async () => {
  records = Array.from({ length: 26 }, (_, index) => ({ ...lead, place_id: `id-${index}`, display_name: `Empresa ${index}` }));
  mock(); mount('/kanban?cidade=Campinas&ordenacao=nome_asc&pagina_contatado=1');
  await screen.findByRole('article', { name: 'Empresa 0' });
  expect(screen.getByRole('region', { name: 'Novo' }).textContent).toContain('26');
  await userEvent.click(screen.getByRole('button', { name: 'Próxima página: Novo' }));
  await screen.findByRole('article', { name: 'Empresa 25' });
  const url = screen.getByTestId('url').textContent;
  expect(url).toContain('pagina_novo=2'); expect(url).toContain('pagina_contatado=1');
  await userEvent.click(screen.getByRole('link', { name: 'Empresa 25' }));
  expect(screen.getByTestId('url').textContent).toContain('origem=kanban');
  await userEvent.click(screen.getByRole('link', { name: 'Voltar ao Kanban' }));
  expect(screen.getByTestId('url').textContent).toBe(url);
  await screen.findByRole('article', { name: 'Empresa 25' });
});

it('confirma status, atualiza totais e reconcilia pagina vazia pela API', async () => {
  records = [{ ...lead, place_id: 'outro', display_name: 'Outro' }, lead];
  mock(); mount('/kanban?limite=1&pagina_novo=2&pagina_contatado=1');
  const article = await screen.findByRole('article', { name: lead.display_name });
  await userEvent.selectOptions(within(article).getByLabelText('Status desejado'), 'contatado');
  await userEvent.click(within(article).getByRole('button', { name: 'Salvar status' }));
  await waitFor(() => expect(screen.getByTestId('url').textContent).toContain('pagina_novo=1'));
  expect(within(await screen.findByRole('region', { name: 'Contatado' })).getByRole('article', { name: lead.display_name })).toBeTruthy();
  expect(document.querySelectorAll('.kanban-count')[0].textContent).toBe('1');
  expect(document.querySelectorAll('.kanban-count')[1].textContent).toBe('1');
  expect(queryClient.getQueryData<{ status_lead: string }>(['lead', 'lead'])?.status_lead).toBe('contatado');
  expect(document.querySelectorAll('.kanban-card')).toHaveLength(2);
});

it('pending nao move o lead antes de persistir', async () => {
  let resolve!: (value: Response) => void;
  mock(); const original = vi.mocked(fetch).getMockImplementation()!;
  vi.mocked(fetch).mockImplementation((url, init) => init?.method === 'PATCH' ? new Promise<Response>((done) => { resolve = done; }) : original(url, init));
  mount(); const article = await screen.findByRole('article');
  await userEvent.selectOptions(within(article).getByLabelText('Status desejado'), 'contatado');
  await userEvent.click(within(article).getByRole('button', { name: 'Salvar status' }));
  expect(screen.getByRole('region', { name: 'Novo' }).contains(article)).toBe(true);
  expect((within(article).getByRole('button', { name: 'Salvando...' }) as HTMLButtonElement).disabled).toBe(true);
  records = [{ ...lead, status_lead: 'contatado' }]; resolve(json(records[0]));
  await waitFor(() => expect(within(screen.getByRole('region', { name: 'Contatado' })).getByRole('article')).toBeTruthy());
});

it.each([403, 404, 422, 503, 0])('falha de mutacao %s nao move o lead e permite nova tentativa', async (code) => {
  mock(); const original = vi.mocked(fetch).getMockImplementation()!;
  let failed = true;
  vi.mocked(fetch).mockImplementation((url, init) => init?.method === 'PATCH' && failed ? code === 0 ? Promise.reject(new TypeError('offline')) : Promise.resolve(json({ detail: 'Falhou' }, code)) : original(url, init));
  mount(); const article = await screen.findByRole('article');
  await userEvent.selectOptions(within(article).getByLabelText('Status desejado'), 'contatado');
  await userEvent.click(within(article).getByRole('button', { name: 'Salvar status' }));
  await screen.findByRole('alert');
  expect(screen.getByRole('region', { name: 'Novo' }).contains(article)).toBe(true);
  expect(document.querySelectorAll('.kanban-count')[1].textContent).toBe('0');
  failed = false; await userEvent.click(screen.getByRole('button', { name: 'Tentar novamente' }));
  await waitFor(() => expect(document.querySelectorAll('.kanban-count')[1].textContent).toBe('1'));
});

it('loading, erro GET e retry sem mutacao', async () => {
  let resolve!: (value: Response) => void;
  mock(); const original = vi.mocked(fetch).getMockImplementation()!;
  vi.mocked(fetch).mockImplementation((url, init) => String(url).includes('/kanban') ? new Promise<Response>((done) => { resolve = done; }) : original(url, init));
  mount(); expect(await screen.findByText('Carregando dados...')).toBeTruthy();
  resolve(json({ detail: 'Inválido' }, 422)); await screen.findByRole('alert');
  mock(); await userEvent.click(screen.getByRole('button', { name: 'Tentar novamente' }));
  await screen.findByRole('article');
  expect(vi.mocked(fetch).mock.calls.every(([, init]) => !init?.method)).toBe(true);
});

it('401 encerra sessao; login conserva URL do Kanban', async () => {
  mock(); const original = vi.mocked(fetch).getMockImplementation()!;
  vi.mocked(fetch).mockImplementation((url, init) => String(url).includes('/kanban') ? Promise.resolve(json({ detail: 'Expirada' }, 401)) : original(url, init));
  mount('/kanban?cidade=Campinas&pagina_novo=2');
  await screen.findByLabelText('Usuário');
  expect(queryClient.getQueryData(['sessao'])).toBeNull();
  mock(); await userEvent.type(screen.getByLabelText('Usuário'), 'admin'); await userEvent.type(screen.getByLabelText('Senha'), 'senha');
  await userEvent.click(screen.getByRole('button', { name: 'Entrar' }));
  await screen.findByRole('article');
  expect(screen.getByTestId('url').textContent).toContain('/kanban?cidade=Campinas');
});

it('empty state e status filtrado mantem seis colunas', async () => {
  mock(); mount('/kanban?status_lead=fechado');
  await screen.findByText('0 resultados');
  expect(document.querySelectorAll('.kanban-column')).toHaveLength(6);
  expect(screen.getAllByText('Nenhum lead nesta coluna.')).toHaveLength(6);
});

it('mudanca sai do filtro anterior sem destruir URL e aplicar filtros redefine apenas paginas', async () => {
  mock(); mount('/kanban?cidade=Campinas&status_lead=novo&ordenacao=recentes&limite=1&pagina_novo=1');
  const article = await screen.findByRole('article');
  await userEvent.selectOptions(within(article).getByLabelText('Status desejado'), 'contatado');
  await userEvent.click(within(article).getByRole('button', { name: 'Salvar status' }));
  await screen.findByText('0 resultados');
  expect(screen.getByTestId('url').textContent).toContain('status_lead=novo');
  expect(screen.getByTestId('url').textContent).toContain('pagina_novo=1');
  await userEvent.selectOptions(screen.getByLabelText('Status'), 'contatado');
  await screen.findByRole('article');
  expect(screen.getByTestId('url').textContent).toContain('ordenacao=recentes');
  expect(screen.getByTestId('url').textContent).toContain('limite=1');
  expect(screen.getByTestId('url').textContent).not.toContain('pagina_novo');
});

it('normaliza parametros invalidos, remove origens arbitrarias e preserva contexto da lista', () => {
  expect(normalizeKanbanParams(new URLSearchParams('nivel=10&limite=101&pagina_novo=-1&pagina_contatado=NaN&min_score=Infinity&status_lead=x&ordenacao=x&origem=https://evil.example&busca=%20Teste%20')).toString()).toBe('busca=Teste');
  expect(leadReturn('?busca=Teste&pagina=2')).toEqual({ to: '/leads?busca=Teste&pagina=2', label: 'Voltar à lista' });
  expect(leadReturn('?origem=kanban&cidade=Campinas&pagina_novo=2')).toEqual({ to: '/kanban?cidade=Campinas&pagina_novo=2', label: 'Voltar ao Kanban' });
});
