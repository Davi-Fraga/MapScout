import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../api/client';
import type { components } from '../types/api';
import type { Session } from './index';
export type Coverage = components['schemas']['CoverageResponse'];
export type Batch = components['schemas']['BatchResponse'];
export type BatchRequest = components['schemas']['BatchRequest'];
export const batchPath = '/oportunidades/avaliacoes/lotes';
export function useCoverage(params: string, enabled = true) {
  const client = useQueryClient();
  return useQuery({ queryKey: ['opportunity-coverage', params], enabled: enabled && client.getQueryData<Session | null>(['sessao']) !== null, queryFn: ({ signal }) => api<Coverage>(`/oportunidades/cobertura?${params}`, { signal }), staleTime: 0 });
}
export function useBatch(id: string | null, pagina = 1) {
  const client = useQueryClient();
  return useQuery({ queryKey: ['opportunity-batch', id, pagina], enabled: !!id && client.getQueryData<Session | null>(['sessao']) !== null, queryFn: ({ signal }) => api<Batch>(`${batchPath}/${encodeURIComponent(id!)}?pagina=${pagina}`, { signal }), retry: false, refetchInterval: (query) => query.state.data?.estado === 'em_execucao' ? 1000 : false });
}
export function useBatchAction() {
  return useMutation({ retry: false, mutationFn: async (body: BatchRequest) => {
    const data = await api<Batch>(batchPath, { method: 'POST', body: JSON.stringify(body) });
    if (data?.request_id !== body.request_id || !Array.isArray(data.items) || !data.estado) throw new Error('Recibo incompleto. Consulte a UUID antes de repetir.');
    return data;
  } });
}
export function useResolveBatch() {
  const client = useQueryClient();
  return useMutation({ retry: false, mutationFn: (id: string) => api<Batch>(`${batchPath}/${encodeURIComponent(id)}/resolver-pendencia`, { method: 'POST', body: JSON.stringify({ confirmar: true }) }), onSuccess: async () => { await client.invalidateQueries({ queryKey: ['opportunity-batch'] }); } });
}
const key = (user: string) => `mapscout-opportunity-pending:batch:${encodeURIComponent(user)}`;
export function pendingBatch(user: string): string | null {
  try { const data: unknown = JSON.parse(sessionStorage.getItem(key(user)) || 'null');
    if (data && typeof data === 'object' && 'request_id' in data && typeof data.request_id === 'string' && /^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i.test(data.request_id)) return data.request_id;
  } catch { /* Storage indisponivel nao comprova resultado. */ }
  return null;
}
export function storeBatch(user: string, id: string | null) {
  if (id) sessionStorage.setItem(key(user), JSON.stringify({ request_id: id, tipo: 'avaliacao_local' }));
  else { try { sessionStorage.removeItem(key(user)); } catch { /* Limpeza best-effort. */ } }
}
