import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api, ApiError } from '../api/client';
import type { components } from '../types/api';
import type { Session } from './index';

export type ProcessContent = components['schemas']['ProcessContent'];
export type ProcessRecord = components['schemas']['ProcessRecord'];
export type ProcessRequest = components['schemas']['ProcessRequest'];
export type ProcessAssessment = components['schemas']['AssessmentResponse'];
export type ProcessPending = { request_id: string; place_id: string; raiz_id: number | null; tipo: 'relato' };
const pendingKey = (user: string, lead: string) => `mapscout-opportunity-pending:process:${encodeURIComponent(user)}:${encodeURIComponent(lead)}`;
export function readProcessPending(user: string, lead: string): ProcessPending | null {
  try {
    const raw = sessionStorage.getItem(pendingKey(user, lead));
    if (!raw) return null;
    const value = JSON.parse(raw) as ProcessPending;
    if (value.place_id !== lead || value.tipo !== 'relato' || !/^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i.test(value.request_id) || (value.raiz_id !== null && (!Number.isSafeInteger(value.raiz_id) || value.raiz_id < 1))) throw new Error('Pendência inválida');
    return { request_id: value.request_id, place_id: lead, raiz_id: value.raiz_id, tipo: 'relato' };
  } catch { return null; }
}
export function saveProcessPending(user: string, pending: ProcessPending) {
  sessionStorage.setItem(pendingKey(user, pending.place_id), JSON.stringify({ request_id: pending.request_id, place_id: pending.place_id, raiz_id: pending.raiz_id, tipo: pending.tipo }));
}
export function clearProcessPending(user: string, lead: string) { sessionStorage.removeItem(pendingKey(user, lead)); }
export function useProcesses(lead: string, page: number) {
  return useQuery({ queryKey: ['process-evidence', lead, page], queryFn: ({ signal }) => api<components['schemas']['ProcessPage']>(`/leads/${encodeURIComponent(lead)}/relatos?pagina=${page}`, { signal }) });
}
export function useProcess(root: number) {
  return useQuery({ queryKey: ['process-evidence-root', root], enabled: root > 0, queryFn: ({ signal }) => api<ProcessRecord>(`/relatos/${root}`, { signal }) });
}
export function useProcessAssessment(root: number) {
  return useQuery({ queryKey: ['process-assessment', root], enabled: root > 0, queryFn: ({ signal }) => api<ProcessAssessment>(`/relatos/${root}/avaliacao`, { signal }) });
}
export function useProcessMutation(lead: string) {
  const client = useQueryClient();
  return useMutation({ retry: false, mutationFn: ({ path, data }: { path: string; data: ProcessRequest | components['schemas']['ProcessEvaluationRequest'] | { confirmar: true } }) => api<ProcessRecord | ProcessAssessment>(path, { method: 'POST', body: JSON.stringify(data) }),
    onMutate: () => ({ session: client.getQueryData<Session>(['sessao']) }),
    onSettled: async (_result, error, _vars, ctx) => {
      if (error instanceof ApiError && error.status === 401) return;
      if (client.getQueryData<Session>(['sessao']) !== ctx?.session) return;
      for (const key of ['process-evidence', 'process-evidence-root', 'process-evidence-history', 'process-assessment', 'opportunity-discovery', 'opportunity-history', 'opportunity-approach']) await client.invalidateQueries({ queryKey: [key], refetchType: 'all' });
      await client.invalidateQueries({ queryKey: ['opportunity-archive', lead], refetchType: 'all' });
    },
  });
}
