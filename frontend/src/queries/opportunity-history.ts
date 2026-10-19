import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../api/client';
import type { components } from '../types/api';
import type { Session } from './index';

export type Tracking = components['schemas']['TrackingResponse'];
export type HistoryRecord = components['schemas']['HistoryRecord'];
export type ReviewRequest = components['schemas']['HumanReviewRequest'];
export type EventRequest = components['schemas']['CommercialEventRequest'];
export type HistoryKind = 'revisoes' | 'eventos';
export function useTracking(id: number, reviews: number, events: number) {
  const client = useQueryClient();
  return useQuery({ queryKey: ['opportunity-history', id, reviews, events], enabled: client.getQueryData<Session | null>(['sessao']) !== null,
    queryFn: ({ signal }) => api<Tracking>(`/oportunidades/${id}/acompanhamento?pagina_revisoes=${reviews}&pagina_eventos=${events}`, { signal }) });
}
export function useHistoricalOpportunities(id: string, page: number, enabled: boolean) {
  return useQuery({ queryKey: ['opportunity-archive', id, page], enabled,
    queryFn: ({ signal }) => api<components['schemas']['HistoricalOpportunities']>(`/leads/${encodeURIComponent(id)}/oportunidades/historico?pagina=${page}`, { signal }) });
}
export function useSaveHistory(id: number) {
  const client = useQueryClient();
  return useMutation({ mutationKey: ['opportunity-save-history', id], retry: false,
    mutationFn: async ({ kind, data }: { kind: HistoryKind; data: ReviewRequest | EventRequest }) => {
      const result = await api<HistoryRecord>(`/oportunidades/${id}/${kind}`, { method: 'POST', body: JSON.stringify(data) });
      if (!result?.id || result.request_id !== data.request_id || result.opportunity_id !== id) throw new Error('Recibo incompleto. Consulte a ação pendente.');
      return result;
    },
    onMutate: () => ({ session: client.getQueryData<Session>(['sessao']) }),
    onSuccess: async (_data, _vars, context) => {
      if (client.getQueryData<Session>(['sessao']) !== context?.session) return;
      await client.invalidateQueries({ queryKey: ['opportunity-history', id], refetchType: 'all' });
      await client.invalidateQueries({ queryKey: ['opportunity-discovery'], refetchType: 'all' });
    },
  });
}
