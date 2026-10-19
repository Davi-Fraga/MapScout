import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClientProvider } from '@tanstack/react-query';
import { queryClient } from '../../queries';
import { type Assessment, type OpportunityApproach } from '../../queries/opportunities';
import { OpportunitiesSection } from './OpportunitiesSection';

vi.mock('./OpportunityQualification', () => ({ OpportunityQualification: () => null }));

const never: Assessment = { estado: 'nunca_avaliado', oportunidades: [] };
const assessed: Assessment = { estado: 'atual', id: 1, autor: 'admin', criado_em: '2026-10-08T12:00:00', rules_version: 'http404-v1', snapshot: {
  schema_version: 1, resultado: 'avaliado', motivo: 'HTTP 404 histórico coerente.', evidencias: [{ campo: 'website_uri', valor: 'https://example.com', origem: 'cadastro_local', estado: 'registrado' }], limitacoes: ['Situação atual desconhecida.'],
}, oportunidades: [{ id: 1, tipo: 'revisao_link_http404', familia: 'revisao_tecnica', servico_id: 'revisao_link', fato: 'HTTP 404 registrado.', inferencia: 'Revisão possível.', confianca: 'limitada', motivo_confianca: 'URL final desconhecida.', servico: 'Revisão de link ou página' }] };
const absent: OpportunityApproach = { estado: 'ausente', abordagem: null, whatsapp_url: null };
const generated: OpportunityApproach = { estado: 'cache_valido', whatsapp_url: 'https://wa.me/5511999998888?text=Original', abordagem: {
  gancho_comercial: 'Possível revisão', justificativa: 'Fato histórico.', mensagem_whatsapp: '<script>alert(1)</script> Registro histórico, endereço a confirmar.', mensagem_email: 'Mensagem fundamentada.',
} };
const json = (value: unknown, status = 200) => new Response(JSON.stringify(value), { status });
beforeEach(() => {
  queryClient.clear();
  queryClient.setQueryData(['sessao'], { usuario: 'admin' });
  Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: vi.fn().mockResolvedValue(undefined) } });
});
afterEach(() => { cleanup(); queryClient.clear(); vi.unstubAllGlobals(); vi.restoreAllMocks(); });
function mount(data?: Assessment, approach?: OpportunityApproach) {
  if (data) queryClient.setQueryData(['opportunities', 'a'], data);
  if (approach) queryClient.setQueryData(['opportunity-approach', 1], approach);
  return render(<QueryClientProvider client={queryClient}><OpportunitiesSection id="a" /></QueryClientProvider>);
}

it('loading e nunca avaliado: nenhum POST automatico', async () => {
  let resolve!: (response: Response) => void;
  const fetch = vi.fn().mockReturnValue(new Promise<Response>((done) => { resolve = done; }));
  vi.stubGlobal('fetch', fetch); mount();
  expect(screen.getByRole('status')).toBeTruthy();
  resolve(json(never));
  await screen.findByText('Nunca avaliado');
  expect(fetch).toHaveBeenCalledTimes(1);
  expect(fetch.mock.calls[0][1].method).toBeUndefined();
});

it.each(['insuficiente', 'inconclusivo'] as const)('estado %s sem fabricar oportunidade', (resultado) => {
  mount({ ...assessed, snapshot: { ...assessed.snapshot!, resultado }, oportunidades: [] });
  expect(screen.getByText(/Evidência insuficiente|Evidência inconclusiva/)).toBeTruthy();
  expect(screen.queryByText('Abordagem desta oportunidade')).toBeNull();
});

it('avalia explicitamente, pending e sincronizacao seletiva sem alterar score/cache antigo', async () => {
  let resolve!: (response: Response) => void;
  const fetch = vi.fn().mockImplementation((_url: string, options: RequestInit) => options.method === 'POST' ? new Promise<Response>((done) => { resolve = done; }) : Promise.resolve(json(assessed)));
  vi.stubGlobal('fetch', fetch); queryClient.setQueryData(['approach', 'a'], { original: true });
  mount(never);
  await userEvent.click(screen.getByRole('button', { name: 'Avaliar dados registrados' }));
  expect(screen.getByRole('button', { name: 'Avaliando...' }).hasAttribute('disabled')).toBe(true);
  expect(JSON.parse(fetch.mock.calls[0][1].body)).toEqual({ confirmar: true });
  queryClient.setQueryData(['opportunity-approach', 1], absent);
  resolve(json(assessed));
  await screen.findByText('Avaliação atual');
  expect(queryClient.getQueryData(['approach', 'a'])).toEqual({ original: true });
  expect(fetch.mock.calls.filter((call) => call[1].method === 'POST')).toHaveLength(1);
});

it('obsoleta exibe limitacoes sem reutilizar abordagem', () => {
  mount({ ...assessed, estado: 'obsoleta' }, generated);
  expect(screen.getByText('Avaliação obsoleta')).toBeTruthy();
  expect(screen.getByText('Reavalie antes de obter uma abordagem.')).toBeTruthy();
  expect(screen.queryByLabelText('Rascunho WhatsApp')).toBeNull();
});

it.each([true, false, null])('viewport %s permanece distinto sem afirmar responsividade', (flag) => {
  const fetch = vi.fn(); vi.stubGlobal('fetch', fetch);
  mount({ ...assessed, rules_version: 'opportunities-v3', oportunidades: [], snapshot: {
    ...assessed.snapshot!, schema_version: 3,
    evidencias: [{ campo: 'has_mobile_viewport', valor: flag, estado: flag === null ? 'desconhecido' : 'registrado', origem: 'cadastro_local' }],
    familias: { manutencao_tecnica_web: 'inconclusivo' },
    limitacoes: ['HTTP 200 pode corresponder a challenge/WAF.'],
  } });
  expect(screen.getByText(flag === null ? 'Desconhecido' : flag ? 'Sim (true)' : 'Não (false)')).toBeTruthy();
  expect(screen.getByText('Sinal de viewport identificado pelo parser · cadastro local')).toBeTruthy();
  expect(screen.getByText('Manutenção técnica web')).toBeTruthy();
  expect(screen.getByText(/challenge\/WAF/)).toBeTruthy();
  expect(fetch).not.toHaveBeenCalled();
});

it('texto malicioso e URL insegura nao executam; draft copia e WhatsApp manuais', async () => {
  mount({ ...assessed, snapshot: { ...assessed.snapshot!, evidencias: [{ campo: 'website_uri', valor: 'javascript:alert(1)', estado: 'registrado', origem: 'cadastro_local' }] } }, generated);
  expect(screen.getByText('javascript:alert(1)')).toBeTruthy();
  expect(document.querySelector('a[href^="javascript:"]')).toBeNull();
  expect(document.querySelector('.opportunities-section script')).toBeNull();
  const original = queryClient.getQueryData(['opportunity-approach', 1]);
  await userEvent.clear(screen.getByLabelText('Rascunho WhatsApp'));
  await userEvent.type(screen.getByLabelText('Rascunho WhatsApp'), 'Ajuste humano');
  await userEvent.click(screen.getByRole('button', { name: 'Copiar WhatsApp' }));
  expect(navigator.clipboard.writeText).toHaveBeenCalledWith('Ajuste humano');
  expect(new URL(screen.getByRole('link', { name: 'Abrir WhatsApp' }).getAttribute('href')!).searchParams.get('text')).toBe('Ajuste humano');
  expect(queryClient.getQueryData(['opportunity-approach', 1])).toEqual(original);
});

it('troca de lead descarta draft do contexto anterior', async () => {
  const view = mount(assessed, generated);
  await userEvent.clear(screen.getByLabelText('Rascunho WhatsApp'));
  await userEvent.type(screen.getByLabelText('Rascunho WhatsApp'), 'Nao reutilizar');
  queryClient.setQueryData(['opportunities', 'b'], never);
  view.rerender(<QueryClientProvider client={queryClient}><OpportunitiesSection id="b" /></QueryClientProvider>);
  expect(screen.queryByLabelText('Rascunho WhatsApp')).toBeNull();
});

it('blocklist impede obter contato e URL WhatsApp insegura nao vira link', () => {
  mount(assessed, { ...generated, whatsapp_url: 'javascript:alert(1)' });
  expect(screen.queryByRole('link', { name: 'Abrir WhatsApp' })).toBeNull();
  cleanup();
  mount(assessed, { estado: 'bloqueada', abordagem: null, whatsapp_url: null });
  expect(screen.getByText('Contato bloqueado por opt-out.')).toBeTruthy();
  expect(screen.queryByRole('button', { name: 'Obter abordagem da oportunidade' })).toBeNull();
});

it.each([401, 403, 404, 422])('erro %s nao gera dados locais', async (status) => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(json({ detail: 'Consulta negada' }, status)));
  mount();
  if (status === 401) await waitFor(() => expect(queryClient.getQueryData(['sessao'])).toBeNull());
  else await screen.findByRole('alert');
  expect(queryClient.getQueryData(['opportunities', 'a'])).toBeUndefined();
  if (status === 401) expect(queryClient.getQueryData(['sessao'])).toBeNull();
});

it('falha de POST nao faz retry; consultar estado reconcilia resposta perdida', async () => {
  let posted = false;
  const fetch = vi.fn().mockImplementation((_url: string, options: RequestInit) => {
    if (options.method === 'POST') { posted = true; return Promise.reject(new Error('Resposta perdida')); }
    return Promise.resolve(json(posted ? assessed : never));
  });
  vi.stubGlobal('fetch', fetch);
  // An inactive cache entry must retain its query function for invalidation.
  await queryClient.prefetchQuery({ queryKey: ['opportunity-approach', 1], queryFn: async () => absent });
  mount(never);
  await userEvent.click(screen.getByRole('button', { name: 'Avaliar dados registrados' }));
  await screen.findByRole('button', { name: 'Verificar avaliação antes de repetir' });
  await screen.findByText('Avaliação atual');
  expect(fetch.mock.calls.filter((call) => call[1].method === 'POST')).toHaveLength(1);
  await userEvent.click(screen.getByRole('button', { name: 'Verificar avaliação antes de repetir' }));
  await waitFor(() => expect(screen.queryByRole('button', { name: 'Verificar avaliação antes de repetir' })).toBeNull());
});

it('abordagem explicita: pending, sucesso e sincronizacao por GET autoritativo', async () => {
  let resolve!: (response: Response) => void;
  const fetch = vi.fn().mockImplementation((url: string, options: RequestInit) => {
    if (options.method === 'POST') return new Promise<Response>((done) => { resolve = done; });
    return Promise.resolve(json(url.includes('/oportunidades/1/abordagem') ? generated : assessed));
  });
  vi.stubGlobal('fetch', fetch); mount(assessed, absent);
  await userEvent.click(screen.getByRole('button', { name: 'Obter abordagem da oportunidade' }));
  expect(screen.getByRole('button', { name: 'Obtendo abordagem...' }).hasAttribute('disabled')).toBe(true);
  expect(screen.queryByLabelText('Rascunho WhatsApp')).toBeNull();
  resolve(json({ ...generated, estado: 'gerada' }));
  await screen.findByLabelText('Rascunho WhatsApp');
  expect(queryClient.getQueryData(['opportunity-approach', 1])).toEqual(generated);
  expect(fetch.mock.calls.filter((call) => call[1].method === 'POST')).toHaveLength(1);
});

it('erro de abordagem permanece visivel e exige verificar antes de repetir', async () => {
  const fetch = vi.fn().mockImplementation((url: string, options: RequestInit) => {
    if (options.method === 'POST') return Promise.reject(new Error('Resposta perdida'));
    return Promise.resolve(json(url.includes('/oportunidades/1/abordagem') ? generated : assessed));
  });
  vi.stubGlobal('fetch', fetch); mount(assessed, absent);
  await userEvent.click(screen.getByRole('button', { name: 'Obter abordagem da oportunidade' }));
  await screen.findByRole('button', { name: 'Verificar abordagem da oportunidade' });
  await screen.findByRole('alert');
  expect(fetch.mock.calls.filter((call) => call[1].method === 'POST')).toHaveLength(1);
});

it('nova avaliacao e abordagem reiniciam o rascunho sem vazar contexto', async () => {
  mount(assessed, generated);
  await userEvent.clear(screen.getByLabelText('Rascunho WhatsApp'));
  await userEvent.type(screen.getByLabelText('Rascunho WhatsApp'), 'Descartar ao mudar snapshot');
  queryClient.setQueryData(['opportunity-approach', 2], { ...generated, abordagem: { ...generated.abordagem!, mensagem_whatsapp: 'Novo contexto histórico' } });
  queryClient.setQueryData(['opportunities', 'a'], { ...assessed, id: 2, oportunidades: [{ ...assessed.oportunidades![0], id: 2 }] });
  await waitFor(() => expect(screen.getByLabelText('Rascunho WhatsApp')).toHaveProperty('value', 'Novo contexto histórico'));
});
