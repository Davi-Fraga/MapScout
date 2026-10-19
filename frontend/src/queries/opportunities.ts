import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api, ApiError } from '../api/client';
import type { components } from '../types/api';
import type { Session } from './index';

export type Assessment = components['schemas']['AssessmentResponse'];
export type OpportunityApproach = components['schemas']['OpportunityApproachResponse'];

export function useAssessment(id: string) {
  const client = useQueryClient();
  return useQuery({ queryKey: ['opportunities', id], enabled: client.getQueryData<Session | null>(['sessao']) !== null, queryFn: ({ signal }) => api<Assessment>(`/leads/${encodeURIComponent(id)}/oportunidades`, { signal }) });
}
export function useOpportunityApproach(id: number) {
  const client = useQueryClient();
  return useQuery({ queryKey: ['opportunity-approach', id], enabled: client.getQueryData<Session | null>(['sessao']) !== null, queryFn: ({ signal }) => api<OpportunityApproach>(`/oportunidades/${id}/abordagem`, { signal }) });
}
export function useOpportunityAction(leadId: string, opportunityId?: number) {
  const client = useQueryClient();
  return useMutation({ retry: false,
    mutationFn: () => api<Assessment | OpportunityApproach>(opportunityId === undefined ? `/leads/${encodeURIComponent(leadId)}/oportunidades/avaliar` : `/oportunidades/${opportunityId}/abordagem`, { method: 'POST', body: JSON.stringify({ confirmar: true }) }),
    onMutate: () => ({ session: client.getQueryData<Session>(['sessao']) }),
    onSettled: async (_data, error, _vars, context) => {
      if (error instanceof ApiError && error.status === 401) return;
      if (client.getQueryData<Session>(['sessao'])?.usuario !== context?.session?.usuario) return;
      await client.invalidateQueries({ queryKey: ['opportunities', leadId], refetchType: 'all' });
      if (opportunityId === undefined) { await client.invalidateQueries({ queryKey: ['opportunity-discovery'], refetchType: 'all' }); await client.invalidateQueries({ queryKey: ['opportunity-coverage'], refetchType: 'all' }); }
      await client.invalidateQueries({ queryKey: ['opportunity-approach'], refetchType: 'all' });
      await client.invalidateQueries({ queryKey: ['opportunity-history'], refetchType: 'all' });
      await client.invalidateQueries({ queryKey: ['opportunity-archive', leadId], refetchType: 'all' });
    },
  });
}
