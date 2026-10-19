import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Routes, Route, useLocation, Link } from 'react-router';
import { QueryClientProvider } from '@tanstack/react-query';
import { queryClient } from '../queries';
import { ApiError } from '../api/client';
import { OpportunitiesPage } from './OpportunitiesPage';
import { normalizeDiscoveryParams, type Discovery } from '../queries/opportunity-discovery';
import { leadReturn } from '../queries/kanban';
import { qualityFixture } from '../test/quality-fixture';

const opportunity = { id: 1, tipo: 'revisao_destino_social', familia: 'destino_digital', servico_id: 'revisao_destino', fato: 'A URL registrada aponta para plataforma social.', inferencia: 'Site próprio em outro endereço desconhecido.', confianca: 'limitada' as const, motivo_confianca: 'Somente cadastro local.', servico: 'Revisão do destino' };
const data: Discovery = { filtros: { familia: null, tipo: null, servico: null, qualificacao: null, estado: 'atual', busca: null, cidade: null, pagina: 1, limite: 25, ordenacao: 'recentes' },
  opcoes: [opportunity], items: [{ qualidade: qualityFixture, origem: 'tecnica', oportunidade: opportunity, place_id: 'a', nome: '<script>alert(1)</script> Empresa', cidade: 'Campinas', assessment_id: 2, criado_em: '2026-10-08T12:00:00', rules_version: 'opportunities-v2', estado: 'atual', qualificacao: 'nao_avaliada', motivo: 'Registro local.', limitacoes: ['Não comprova ausência de site.'] }],
  total: 31, leads_distintos: 31, pagina: 1, paginas: 2, limite: 25 };
beforeEach(() => { queryClient.clear(); queryClient.setDefaultOptions({ queries: { retry: false, staleTime: 30_000 } }); queryClient.setQueryData(['sessao'], { usuario: 'admin' }); });
afterEach(() => { cleanup(); queryClient.clear(); vi.unstubAllGlobals(); });
const json = (value: unknown, status = 200) => new Response(JSON.stringify(value), { status });
function Detail() { const location = useLocation(); const back = leadReturn(location.search); return <Link to={back.to}>{back.label}</Link>; }
function Location() { return <span data-testid="location">{useLocation().pathname}{useLocation().search}</span>; }
function mount(url = '/oportunidades', value: Discovery | null = data) {
  if (value) queryClient.setQueryData(['opportunity-discovery', normalizeDiscoveryParams(new URLSearchParams(url.split('?')[1])).toString()], value);
  return render(<QueryClientProvider client={queryClient}><MemoryRouter initialEntries={[url]}><Location /><Routes><Route path="/oportunidades" element={<OpportunitiesPage />} /><Route path="/leads/:id" element={<Detail />} /></Routes></MemoryRouter></QueryClientProvider>);
}
it('renderiza fatos e totais sem HTML ou POST automatico', () => {
  const fetch = vi.fn(); vi.stubGlobal('fetch', fetch); mount();
  expect(screen.getByText(/31 oportunidades · 31 empresas/)).toBeTruthy();
  expect(screen.getByText(data.items[0].nome)).toBeTruthy();
  expect(document.querySelector('script')).toBeNull(); expect(fetch).not.toHaveBeenCalled();
});
it('empty state nao afirma ausencia de potencial', () => { mount('/oportunidades', { ...data, items: [], total: 0, leads_distintos: 0 }); expect(screen.getByText('Nenhuma oportunidade persistida neste recorte.')).toBeTruthy(); expect(screen.getByText(/Empresas não avaliadas/)).toBeTruthy(); });
it('loading sem avaliacao automatica', async () => {
  let done!: (r: Response) => void; const fetch = vi.fn(() => new Promise<Response>(resolve => { done = resolve; })); vi.stubGlobal('fetch', fetch); mount('/oportunidades', null);
  expect(screen.getByRole('status')).toBeTruthy(); done(json(data)); await screen.findByText(data.items[0].nome); expect(fetch.mock.calls).toHaveLength(1);
});
it('refresh direto restaura servico depois das opcoes assincronas', async () => {
  let done!: (r: Response) => void; vi.stubGlobal('fetch', vi.fn(() => new Promise<Response>(resolve => { done = resolve; })));
  mount('/oportunidades?servico=revisao_destino', null);
  done(json(data)); await screen.findByText(data.items[0].nome);
  expect((screen.getByLabelText('Serviço') as HTMLSelectElement).value).toBe('revisao_destino');
});
it.each([401, 403, 404, 422, 503])('erro %s e retry de consulta', async status => {
  const fetch = vi.fn().mockResolvedValueOnce(json({ detail: 'Erro controlado' }, status)).mockResolvedValue(json(data)); vi.stubGlobal('fetch', fetch); mount('/oportunidades', null);
  if (status === 401) await waitFor(() => expect(queryClient.getQueryData(['sessao'])).toBeNull());
  else { await screen.findByRole('alert'); await userEvent.click(screen.getByRole('button', { name: /Tentar novamente/ })); await screen.findByText(data.items[0].nome); }
});
it('filtros, pagina, detalhe e retorno preservam contexto', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(json({ ...data, pagina: 2 })));
  mount('/oportunidades?servico=revisao_destino&cidade=Campinas&ordenacao=nome_asc&pagina=2', { ...data, pagina: 2 });
  await userEvent.click(screen.getByRole('link', { name: 'Examinar evidências' }));
  expect(screen.getByTestId('location').textContent).toContain('origem=oportunidades');
  await userEvent.click(screen.getByRole('link', { name: 'Voltar às oportunidades' }));
  expect(screen.getByTestId('location').textContent).toBe('/oportunidades?servico=revisao_destino&ordenacao=nome_asc&cidade=Campinas&pagina=2');
});
it('submit aplica filtros e reinicia pagina sem POST', async () => {
  const fetch = vi.fn().mockResolvedValue(json(data)); vi.stubGlobal('fetch', fetch); mount('/oportunidades?pagina=2');
  await userEvent.selectOptions(screen.getByLabelText('Serviço'), 'revisao_destino'); await userEvent.type(screen.getByLabelText('Cidade'), 'Campinas'); await userEvent.click(screen.getByRole('button', { name: 'Aplicar' }));
  await waitFor(() => expect(screen.getByTestId('location').textContent).toContain('servico=revisao_destino'));
  expect(screen.getByTestId('location').textContent).not.toContain('pagina=2');
  expect(fetch.mock.calls.every(call => call[1]?.method !== 'POST')).toBe(true);
});
it('normaliza entradas e nunca cria retorno externo', () => {
  expect(normalizeDiscoveryParams(new URLSearchParams('pagina=-2&limite=101&familia=erp&estado=evil&busca= A &next=https://evil.example')).toString()).toBe('busca=A');
  expect(leadReturn('?origem=oportunidades&pagina=2&next=//evil.example').to).toBe('/oportunidades?pagina=2');
  expect(new ApiError(503, 'erro').status).toBe(503);
});

it('familia, servico e tipo mobile sobrevivem refresh e retorno contextual', async () => {
  const mobile = { ...opportunity, tipo: 'revisao_viewport_mobile', familia: 'manutencao_tecnica_web', servico_id: 'revisao_mobile', servico: 'Revisao do sinal mobile', fato: 'O parser local nao identificou o sinal.', inferencia: 'Experiencia atual desconhecida.' };
  const result: Discovery = { ...data, pagina: 2, opcoes: [mobile], items: [{ ...data.items[0], oportunidade: mobile, rules_version: 'opportunities-v3' }] };
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(json(result)));
  const params = 'familia=manutencao_tecnica_web&servico=revisao_mobile&tipo=revisao_viewport_mobile&cidade=MobileTeste&pagina=2';
  mount(`/oportunidades?${params}`, result);
  expect((screen.getByLabelText('Família') as HTMLSelectElement).value).toBe('manutencao_tecnica_web');
  expect((screen.getByLabelText('Serviço') as HTMLSelectElement).value).toBe('revisao_mobile');
  expect((screen.getByLabelText('Tipo') as HTMLSelectElement).value).toBe('revisao_viewport_mobile');
  await userEvent.click(screen.getByRole('link', { name: 'Examinar evidências' }));
  await userEvent.click(screen.getByRole('link', { name: 'Voltar às oportunidades' }));
  expect(screen.getByTestId('location').textContent).toContain(params);
});
