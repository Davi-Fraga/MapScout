import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes } from 'react-router';
import { queryClient, type ExportPreview } from '../../queries';
import { ExportControl } from './ExportControl';
import { AppLayout } from '../../layout/AppLayout';
vi.mock('../../queries/operations', () => ({ OperationsSync: () => null }));
import { LoginPage } from '../../pages/LoginPage';
import { downloadExport } from '../../api/download';

vi.mock('../../api/download', () => ({ downloadExport: vi.fn() }));
const filters = 'busca=Empresa&cidade=Campinas&pagina=2&limite=1&ordenacao=nome_asc';
const preview: ExportPreview = { filtros: { busca: 'Empresa', cidade: 'Campinas', nivel: null, status_lead: null, min_score: 0, pagina: 2, limite: 1, ordenacao: 'nome_asc' }, elegiveis: 3, bloqueados: 1, com_abordagem: 1, sem_abordagem: 2, escopo: 'todos_resultados_filtrados', ordenacao_arquivo: 'score_desc' };
const json = (value: unknown, status = 200) => new Response(JSON.stringify(value), { status });
const file = () => new Response('Nome;Cidade\r\nEmpresa;Campinas', { headers: { 'Content-Type': 'text/csv', 'Content-Disposition': 'attachment; filename="leads_mapscout.csv"', 'X-Export-Count': '3' } });
beforeEach(() => {
  queryClient.clear();
  Object.defineProperty(HTMLDialogElement.prototype, 'showModal', { configurable: true, value: function (this: HTMLDialogElement) { this.setAttribute('open', ''); } });
  Object.defineProperty(HTMLDialogElement.prototype, 'close', { configurable: true, value: function (this: HTMLDialogElement) { this.removeAttribute('open'); } });
});
afterEach(() => { cleanup(); queryClient.clear(); vi.unstubAllGlobals(); vi.clearAllMocks(); });
function mount() {
  queryClient.setQueryData(['sessao'], { usuario: 'admin' });
  render(<QueryClientProvider client={queryClient}><MemoryRouter initialEntries={[`/leads?${filters}`]}><Routes>
    <Route path="login" element={<LoginPage />} /><Route element={<AppLayout />}><Route path="leads" element={<ExportControl filters={filters} />} /></Route>
  </Routes></MemoryRouter></QueryClientProvider>);
}
async function open() { await userEvent.click(screen.getByRole('button', { name: 'Exportar resultados' })); }
async function allow() { await screen.findByText(/Existem 2 leads sem abordagem válida/); await userEvent.click(screen.getByRole('checkbox')); }

it('previa somente apos solicitar, comunica escopo, filtros e cancelamento', async () => {
  const fetch = vi.fn().mockResolvedValue(json(preview));
  vi.stubGlobal('fetch', fetch); mount();
  expect(fetch).not.toHaveBeenCalled();
  await open();
  await screen.findByText('Bloqueados, excluídos');
  expect(fetch.mock.calls[0][0]).toBe(`/api/v1/exportacoes/previa?${filters}`);
  expect(screen.getByText(/Todos os resultados filtrados/)).toBeTruthy();
  expect(screen.getByText('Campinas')).toBeTruthy();
  expect(screen.getByRole('button', { name: 'Baixar arquivo' }).hasAttribute('disabled')).toBe(true);
  await userEvent.click(screen.getByRole('button', { name: /^Cancelar$/ }));
  expect(screen.queryByRole('dialog')).toBeNull();
  expect(fetch.mock.calls.every((call) => call[1].method !== 'POST')).toBe(true);
});

it('consentimento explicito usa filtros autoritativos, pending e download', async () => {
  let resolve!: (response: Response) => void;
  const fetch = vi.fn().mockImplementation((_url: string, options: RequestInit) => options.method === 'POST'
    ? new Promise<Response>((done) => { resolve = done; }) : Promise.resolve(json(preview)));
  vi.stubGlobal('fetch', fetch); mount(); await open(); await allow();
  await userEvent.click(screen.getByRole('button', { name: 'Baixar arquivo' }));
  expect(screen.getByRole('button', { name: 'Preparando arquivo...' }).hasAttribute('disabled')).toBe(true);
  expect(downloadExport).not.toHaveBeenCalled();
  const post = fetch.mock.calls.find((call) => call[1].method === 'POST')![1];
  expect(JSON.parse(post.body)).toEqual({ filtros: preview.filtros, formato: 'csv', gerar_abordagens: true, max_geracoes: 2 });
  resolve(file());
  await screen.findByText('Arquivo preparado: 3 leads. Download iniciado.');
  expect(downloadExport).toHaveBeenCalledOnce();
  expect(downloadExport).toHaveBeenCalledWith(expect.objectContaining({ type: 'text/csv', size: 29 }), 'csv');
  expect(screen.getByRole('button', { name: 'Baixar arquivo' }).hasAttribute('disabled')).toBe(true);
});

it('cache completo permite exportar sem autorizar geracao e suporta JSON', async () => {
  const complete = { ...preview, sem_abordagem: 0, com_abordagem: 3 };
  const fetch = vi.fn().mockImplementation((_url: string, options: RequestInit) => options.method === 'POST'
    ? Promise.resolve(new Response('[]', { headers: { 'Content-Type': 'application/json', 'Content-Disposition': 'attachment;', 'X-Export-Count': '3' } })) : Promise.resolve(json(complete)));
  vi.stubGlobal('fetch', fetch); mount(); await open(); await screen.findByText('Precisam de geração');
  expect(screen.queryByRole('checkbox')).toBeNull();
  await userEvent.selectOptions(screen.getByLabelText('Formato'), 'json');
  await userEvent.click(screen.getByRole('button', { name: 'Baixar arquivo' }));
  await screen.findByText('Arquivo preparado: 3 leads. Download iniciado.');
  expect(JSON.parse(fetch.mock.calls.find((call) => call[1].method === 'POST')![1].body).gerar_abordagens).toBe(false);
  expect(downloadExport).toHaveBeenCalledWith(expect.objectContaining({ type: 'application/json', size: 2 }), 'json');
});

it('sem resultados e erro GET tem estados distintos', async () => {
  let fail = true;
  vi.stubGlobal('fetch', vi.fn().mockImplementation(() => Promise.resolve(fail ? json({ detail: 'Filtro invalido' }, 422) : json({ ...preview, elegiveis: 0, com_abordagem: 0, sem_abordagem: 0 }))));
  mount(); await open(); await screen.findByRole('alert');
  fail = false;
  await userEvent.click(screen.getByRole('button', { name: 'Tentar novamente' }));
  await screen.findByText('Nenhum lead elegível para estes filtros.');
  expect(screen.getByRole('button', { name: 'Baixar arquivo' }).hasAttribute('disabled')).toBe(true);
});

it.each([403, 404, 422])('falha %s nao baixa nem repete automaticamente', async (status) => {
  const fetch = vi.fn().mockImplementation((_url: string, options: RequestInit) => Promise.resolve(options.method === 'POST' ? json({ detail: 'Recusado' }, status) : json(preview)));
  vi.stubGlobal('fetch', fetch); mount(); await open(); await allow();
  await userEvent.click(screen.getByRole('button', { name: 'Baixar arquivo' }));
  await screen.findByRole('alert');
  expect(downloadExport).not.toHaveBeenCalled();
  expect(fetch.mock.calls.filter((call) => call[1].method === 'POST')).toHaveLength(1);
});

it.each(['rede', '5xx', '409', 'resposta'])('falha %s exige nova previa/consentimento sem retry automatico', async (kind) => {
  const fetch = vi.fn().mockImplementation((_url: string, options: RequestInit) => {
    if (options.method !== 'POST') return Promise.resolve(json(preview));
    if (kind === 'rede') return Promise.reject(new TypeError('Failed to fetch'));
    if (kind === 'resposta') return Promise.resolve(json({ arquivo: 'C:/interno' }));
    return Promise.resolve(json({ detail: 'Consultar previa' }, kind === '409' ? 409 : 503));
  });
  vi.stubGlobal('fetch', fetch); mount(); await open(); await allow();
  await userEvent.click(screen.getByRole('button', { name: 'Baixar arquivo' }));
  await screen.findByRole('button', { name: 'Verificar prévia antes de repetir' });
  expect(downloadExport).not.toHaveBeenCalled();
  expect(screen.getByRole('checkbox').hasAttribute('checked')).toBe(false);
  await userEvent.click(screen.getByRole('button', { name: 'Verificar prévia antes de repetir' }));
  await waitFor(() => expect(screen.queryByRole('alert')).toBeNull());
  expect(screen.getByRole('button', { name: 'Baixar arquivo' }).hasAttribute('disabled')).toBe(true);
  expect(fetch.mock.calls.filter((call) => call[1].method === 'POST')).toHaveLength(1);
});

it('401 no download expira sessao e nao baixa arquivo', async () => {
  vi.stubGlobal('fetch', vi.fn().mockImplementation((_url: string, options: RequestInit) => Promise.resolve(options.method === 'POST' ? json({ detail: 'Expirada' }, 401) : json(preview))));
  mount(); await open(); await allow();
  await userEvent.click(screen.getByRole('button', { name: 'Baixar arquivo' }));
  await screen.findByLabelText('Usuário');
  expect(downloadExport).not.toHaveBeenCalled();
  expect(queryClient.getQueryData(['sessao'])).toBeNull();
});
