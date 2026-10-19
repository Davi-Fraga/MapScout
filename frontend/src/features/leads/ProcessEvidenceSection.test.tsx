import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClientProvider } from '@tanstack/react-query';
import { queryClient } from '../../queries';
import { ProcessEvidenceSection } from './ProcessEvidenceSection';
import type { ProcessContent, ProcessRecord } from '../../queries/process-evidence';
import { readProcessPending, saveProcessPending } from '../../queries/process-evidence';

vi.mock('./OpportunitiesSection', () => ({ OpportunityText: () => <p>Abordagem explícita existente</p> }));
vi.mock('./OpportunityQualification', () => ({ OpportunityQualification: () => <p>Qualificação manual existente</p> }));
const uuid = 'c89d1302-0e04-4a29-bb8d-ec7a04a9bba3';
const content: ProcessContent = { schema_version: 1, origem: 'relato_empresa', canal_fonte: 'telefone', processo: 'Processo artificial', necessidade_relatada: 'Necessidade artificial', servico_candidato: 'sistema_personalizado' };
const row: ProcessRecord = { id: 1, raiz_id: 1, alvo_id: null, place_id: 'a', request_id: uuid, operacao: 'registrar', conteudo: content, motivo: null, autor: 'admin', registrado_em: '2026-10-08T12:00:00', contexto: 'a'.repeat(64), vigente: true };
const empty = { items: [], total: 0, pagina: 1, paginas: 1 };
const json = (value: unknown, status = 200) => new Response(JSON.stringify(value), { status });
beforeEach(() => { queryClient.clear(); queryClient.setDefaultOptions({ queries: { retry: false, staleTime: 30_000 } }); queryClient.setQueryData(['sessao'], { usuario: 'admin' }); sessionStorage.clear(); });
afterEach(() => { cleanup(); queryClient.clear(); sessionStorage.clear(); vi.unstubAllGlobals(); });
function mount(lead = 'a') { return render(<QueryClientProvider client={queryClient}><ProcessEvidenceSection lead={lead} /></QueryClientProvider>); }
function mockGet(value: unknown = empty) {
  const fetch = vi.fn().mockImplementation((url: string) => Promise.resolve(json(url.includes('/avaliacao') ? { estado: 'nunca_avaliado', oportunidades: [] } : url.includes('/relatos?') ? value : row)));
  vi.stubGlobal('fetch', fetch); return fetch;
}
async function fill() {
  await userEvent.click(await screen.findByRole('button', { name: 'Novo relato' }));
  await userEvent.type(screen.getByLabelText('Processo ou atividade relatada'), 'Processo artificial');
  await userEvent.type(screen.getByLabelText('Necessidade relatada'), 'Necessidade artificial');
  await userEvent.selectOptions(screen.getByLabelText('Serviço candidato'), 'sistema_personalizado');
  await userEvent.click(screen.getByLabelText('Confirmo esta declaração manual, não inferida automaticamente'));
}
it('empty state e leitura nao avaliam nem enviam POST', async () => {
  const fetch = mockGet(); mount();
  expect(await screen.findByText('Nenhum relato registrado.')).toBeTruthy();
  expect(fetch.mock.calls.every(([, init]) => !init?.method)).toBe(true);
});
it('loading e erro de consulta com retry explicito', async () => {
  const fetch = vi.fn().mockResolvedValue(json({ detail: 'Falha artificial' }, 503)); vi.stubGlobal('fetch', fetch); mount();
  expect(screen.getByRole('status')).toBeTruthy();
  await screen.findByText('Falha artificial'); fetch.mockResolvedValue(json(empty));
  await userEvent.click(screen.getByRole('button', { name: 'Tentar novamente' }));
  expect(await screen.findByText('Nenhum relato registrado.')).toBeTruthy();
});
it('historico e HTML malicioso sao texto, sem execucao', async () => {
  const unsafe = { ...row, conteudo: { ...content, processo: '<img onerror=alert(1)>', necessidade_relatada: '<script>alert(2)</script>' } };
  const fetch = mockGet({ ...empty, items: [unsafe], total: 1 });
  fetch.mockImplementation((url: string) => Promise.resolve(json(url.includes('/avaliacao') ? { estado: 'nunca_avaliado', oportunidades: [] } : url.includes('/relatos?') || url.includes('/historico') ? { ...empty, items: [unsafe], total: 1 } : unsafe)));
  mount(); await userEvent.click(await screen.findByRole('button', { name: 'Examinar relato' }));
  await userEvent.click(await screen.findByRole('button', { name: 'Histórico do relato' }));
  expect((await screen.findAllByText('<script>alert(2)</script>')).length).toBeGreaterThan(0);
  expect(document.querySelector('img')).toBeNull(); expect(document.querySelector('script')).toBeNull();
});
it('salva relato, invalida consultas e nunca avalia automaticamente', async () => {
  const fetch = mockGet(); let saved: ProcessRecord | null = null;
  fetch.mockImplementation((url: string, init?: RequestInit) => {
    if (init?.method === 'POST') { const data = JSON.parse(String(init.body)); saved = { ...row, request_id: data.request_id, conteudo: data.conteudo }; return Promise.resolve(json(saved, 201)); }
    return Promise.resolve(json(url.includes('/avaliacao') ? { estado: 'nunca_avaliado', oportunidades: [] } : url.includes('/relatos?') ? saved ? { ...empty, items: [saved], total: 1 } : empty : saved));
  });
  const invalidate = vi.spyOn(queryClient, 'invalidateQueries'); mount(); await fill();
  await userEvent.click(screen.getByRole('button', { name: 'Salvar relato' }));
  expect(await screen.findByText('Relato salvo no servidor. Avaliação não executada automaticamente.')).toBeTruthy();
  await waitFor(() => expect(screen.getByText('Relato ainda não avaliado')).toBeTruthy());
  expect(fetch.mock.calls.filter(([, init]) => init?.method === 'POST')).toHaveLength(1);
  expect(readProcessPending('admin', 'a')).toBeNull();
  expect(invalidate.mock.calls.some(([args]) => args?.queryKey?.[0] === 'opportunity-discovery')).toBe(true);
  expect(invalidate.mock.calls.some(([args]) => args?.queryKey?.[0] === 'dashboard')).toBe(false); invalidate.mockRestore();
});
it('pending guarda somente IDs, bloqueia segundo envio e storage negado impede POST', async () => {
  const fetch = mockGet(); fetch.mockImplementation((_url: string, init?: RequestInit) => init?.method === 'POST' ? new Promise(() => {}) : Promise.resolve(json(empty)));
  mount(); await fill(); await userEvent.click(screen.getByRole('button', { name: 'Salvar relato' }));
  expect(screen.getByText('Ação pendente de confirmação. Nenhum reenvio automático.')).toBeTruthy();
  const pending = readProcessPending('admin', 'a'); expect(pending?.tipo).toBe('relato');
  expect(JSON.stringify(pending)).not.toContain('Processo artificial'); expect(Object.keys(pending!)).toEqual(['request_id', 'place_id', 'raiz_id', 'tipo']);
  expect((screen.getByRole('button', { name: 'Novo relato' }) as HTMLButtonElement).disabled).toBe(true);
});
it('storage indisponivel nao envia o relato', async () => {
  const fetch = mockGet(); mount(); await fill();
  const spy = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('Negado'); });
  await userEvent.click(screen.getByRole('button', { name: 'Salvar relato' }));
  expect(screen.getByText('Armazenamento de pendência indisponível. Nenhuma ação enviada.')).toBeTruthy();
  expect(fetch.mock.calls.filter(([, init]) => init?.method === 'POST')).toHaveLength(0); spy.mockRestore();
});
it.each([403, 404, 409, 422, 503])('erro %s nao faz retry ou cria estado otimista', async status => {
  const fetch = mockGet(); fetch.mockImplementation((_url: string, init?: RequestInit) => Promise.resolve(init?.method === 'POST' ? json({ detail: 'Falha de mutação artificial' }, status) : json(empty)));
  mount(); await fill(); await userEvent.click(screen.getByRole('button', { name: 'Salvar relato' }));
  await screen.findByText('Falha de mutação artificial'); expect(fetch.mock.calls.filter(([, init]) => init?.method === 'POST')).toHaveLength(1);
  expect(screen.queryByText('Relato salvo no servidor. Avaliação não executada automaticamente.')).toBeNull();
});
it('refresh reconcilia resposta perdida sem texto armazenado ou POST automatico', async () => {
  saveProcessPending('admin', { request_id: uuid, place_id: 'a', raiz_id: null, tipo: 'relato' });
  const fetch = mockGet(); mount();
  await userEvent.click(await screen.findByRole('button', { name: 'Consultar recibo do relato' }));
  await screen.findByText('Registro confirmado no servidor.');
  expect(readProcessPending('admin', 'a')).toBeNull(); expect(fetch.mock.calls.filter(([, init]) => init?.method === 'POST')).toHaveLength(0);
});
it('404 mantem pendencia ate barreira confirmada, sem cancelar salvo', async () => {
  saveProcessPending('admin', { request_id: uuid, place_id: 'a', raiz_id: null, tipo: 'relato' });
  const fetch = mockGet(); fetch.mockImplementation((url: string) => Promise.resolve(url.endsWith('/resolver-pendencia') ? json({ ...row, operacao: 'nao_admitido', conteudo: null, raiz_id: null, vigente: false }) : url.includes('/recibos/') ? json({ detail: 'Ausente' }, 404) : json(empty)));
  vi.stubGlobal('confirm', vi.fn().mockReturnValue(true)); mount();
  await userEvent.click(await screen.findByRole('button', { name: 'Consultar recibo do relato' }));
  await screen.findByText(/Isso não cancela o POST/); expect(readProcessPending('admin', 'a')).not.toBeNull();
  await userEvent.click(screen.getByRole('button', { name: 'Encerrar UUID não admitida' }));
  await screen.findByText('UUID encerrada antes da admissão. Nenhum relato criado.');
  expect(readProcessPending('admin', 'a')).toBeNull(); expect(fetch.mock.calls.filter(([, init]) => init?.method === 'POST')).toHaveLength(1);
});
it('avaliacao exige confirmacao explicita e usa revisao/contexto do servidor', async () => {
  const fetch = mockGet({ ...empty, items: [row], total: 1 }); mount();
  await userEvent.click(await screen.findByRole('button', { name: 'Examinar relato' }));
  vi.stubGlobal('confirm', vi.fn().mockReturnValue(false)); await userEvent.click(await screen.findByRole('button', { name: 'Avaliar relato explicitamente' }));
  expect(fetch.mock.calls.filter(([, init]) => init?.method === 'POST')).toHaveLength(0);
  vi.stubGlobal('confirm', vi.fn().mockReturnValue(true)); await userEvent.click(screen.getByRole('button', { name: 'Avaliar relato explicitamente' }));
  await waitFor(() => expect(fetch.mock.calls.filter(([, init]) => init?.method === 'POST')).toHaveLength(1));
  const call = fetch.mock.calls.find(([, init]) => init?.method === 'POST'); expect(JSON.parse(call?.[1].body)).toEqual({ revisao_id: 1, contexto: row.contexto, confirmar: true });
});
it('campos condicionais, true false unknown e correcoes preservam ponta', async () => {
  mockGet(); mount(); await fill();
  await userEvent.selectOptions(screen.getByLabelText('Serviço candidato'), 'automacao_processo');
  await userEvent.selectOptions(screen.getByLabelText('Tarefa repetitiva relatada'), 'false');
  expect((screen.getByLabelText('Tarefa repetitiva relatada') as HTMLSelectElement).value).toBe('false');
  await userEvent.selectOptions(screen.getByLabelText('Serviço candidato'), 'integracao_sistemas');
  expect(screen.queryByLabelText('Tarefa repetitiva relatada')).toBeNull(); expect(screen.getByLabelText('Ferramenta/instância de origem')).toBeTruthy();
  await userEvent.selectOptions(screen.getByLabelText('Serviço candidato'), 'manutencao_evolucao'); expect(screen.getByLabelText('Recorrência declarada')).toBeTruthy();
});
it('troca de empresa/identidade nao reutiliza formulario ou pendencia', async () => {
  mockGet(); const view = mount(); await fill();
  view.rerender(<QueryClientProvider client={queryClient}><ProcessEvidenceSection lead="b" /></QueryClientProvider>);
  await screen.findByRole('button', { name: 'Novo relato' }); expect(screen.queryByDisplayValue('Processo artificial')).toBeNull();
  saveProcessPending('outro', { request_id: uuid, place_id: 'b', raiz_id: null, tipo: 'relato' }); expect(readProcessPending('admin', 'b')).toBeNull();
});
it('401 encerra sessao e limpa identificadores pendentes', async () => {
  saveProcessPending('admin', { request_id: uuid, place_id: 'a', raiz_id: null, tipo: 'relato' });
  const fetch = mockGet(); fetch.mockResolvedValue(json({ detail: 'Sessao expirada' }, 401)); mount();
  await waitFor(() => expect(queryClient.getQueryData(['sessao'])).toBeNull()); expect(readProcessPending('admin', 'a')).toBeNull();
});
it('corrigir exige motivo e anular explica preservacao do texto', async () => {
  mockGet({ ...empty, items: [row], total: 1 }); mount(); await userEvent.click(await screen.findByRole('button', { name: 'Examinar relato' }));
  await userEvent.click(await screen.findByRole('button', { name: 'Corrigir relato' }));
  expect(within(screen.getByRole('form', { name: 'Corrigir relato' })).getByLabelText('Motivo obrigatório')).toBeTruthy();
  await userEvent.click(screen.getByRole('button', { name: 'Anular relato' }));
  expect(screen.getByText('A anulação preserva o texto histórico e não apaga dados sensíveis.')).toBeTruthy();
});
