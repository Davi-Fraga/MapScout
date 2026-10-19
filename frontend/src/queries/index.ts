import { keepPreviousData, MutationCache, QueryCache, QueryClient, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api, apiResponse, ApiError } from '../api/client';
import type { components } from '../types/api';
import { clearOpportunityPending } from './opportunity-pending';

export type Session = components['schemas']['SessaoResponse'];
export type Dashboard = components['schemas']['DashboardResponse'];
export type Lead = components['schemas']['LeadResponse'];
export type LeadDetail = components['schemas']['LeadDetalheResponse'];
export type Leads = components['schemas']['LeadsResponse'];
export type Login = components['schemas']['LoginRequest'];
export type Status = components['schemas']['StatusLead'];
export type StatusRequest = components['schemas']['StatusLeadRequest'];
export type Note = components['schemas']['NotaResponse'];
export type Notes = components['schemas']['NotasResponse'];
export type NoteRequest = components['schemas']['NotaRequest'];
export type BlockState = components['schemas']['BloqueioResponse'];
export type Approach = components['schemas']['AbordagemResponse'];
export type ExportPreview = components['schemas']['ExportacaoPreviaResponse'];
export type ExportRequest = components['schemas']['ExportacaoRequest'];

export function useApproach(id: string) {
  return useQuery({ queryKey: ['approach', id], queryFn: ({ signal }) => api<Approach>(`/leads/${encodeURIComponent(id)}/abordagem`, { signal }) });
}

export function useGenerateApproach(id: string) {
  const client = useQueryClient();
  const queryKey = ['approach', id];
  return useMutation({ retry: false,
    mutationFn: async () => {
      const data = await api<Approach>(`/leads/${encodeURIComponent(id)}/abordagem`, { method: 'POST', body: JSON.stringify({ confirmar: true } satisfies components['schemas']['AbordagemRequest']) });
      if (!data?.abordagem || typeof data.abordagem.mensagem_whatsapp !== 'string' || !['cache_valido', 'gerada'].includes(data.estado)) throw new Error('Resposta de geração incompleta. Consulte o estado antes de repetir.');
      return data;
    },
    onMutate: async () => {
      const session = client.getQueryData<Session>(['sessao']);
      await client.cancelQueries({ queryKey });
      return { session };
    },
    onSuccess: async (data, _variables, context) => {
      await client.cancelQueries({ queryKey });
      if (client.getQueryData<Session>(['sessao'])?.usuario !== context?.session?.usuario) return;
      client.setQueryData(queryKey, data);
      await client.invalidateQueries({ queryKey: ['export-preview'], refetchType: 'all' });
    },
    onError: async (error) => {
      if (!(error instanceof ApiError) || error.status === 0 || error.status >= 500) {
        await client.invalidateQueries({ queryKey });
        await client.invalidateQueries({ queryKey: ['export-preview'], refetchType: 'all' });
      }
    },
  });
}

export function useExportPreview(filters: string, enabled: boolean) {
  return useQuery({ queryKey: ['export-preview', filters], enabled, staleTime: 0,
    queryFn: ({ signal }) => api<ExportPreview>(`/exportacoes/previa?${filters}`, { signal }),
  });
}

export function useExport() {
  const client = useQueryClient();
  return useMutation({ retry: false,
    mutationFn: async (data: ExportRequest) => {
      const response = await apiResponse('/exportacoes', { method: 'POST', body: JSON.stringify(data) });
      const expected = data.formato === 'csv' ? 'text/csv' : 'application/json';
      if (!response.headers.get('content-type')?.startsWith(expected) || !response.headers.get('content-disposition')?.startsWith('attachment;')) {
        throw new Error('Resposta de download inesperada. Consulte a prévia antes de repetir.');
      }
      const blob = await response.blob();
      return { blob, count: response.headers.get('x-export-count') };
    },
    onMutate: async () => {
      const session = client.getQueryData<Session>(['sessao']);
      await Promise.all([['approach'], ['export-preview']].map((queryKey) => client.cancelQueries({ queryKey })));
      return { session };
    },
    onSettled: async (_data, _error, _variables, context) => {
      if (_error instanceof ApiError && [401, 403, 404, 422].includes(_error.status)) return;
      await Promise.all([['approach'], ['export-preview']].map((queryKey) => client.cancelQueries({ queryKey })));
      if (client.getQueryData<Session>(['sessao'])?.usuario !== context?.session?.usuario) return;
      await Promise.all([['approach'], ['export-preview']].map((queryKey) => client.invalidateQueries({ queryKey, refetchType: 'all' })));
    },
  });
}

export function useBlockState(id: string) {
  return useQuery({ queryKey: ['block', id], queryFn: ({ signal }) => api<BlockState>(`/leads/${encodeURIComponent(id)}/block`, { signal }) });
}

export function useBlockLead(id: string) {
  const client = useQueryClient();
  // A phone/domain match can affect any lead, including inactive list variants.
  const affected = [['block'], ['lead'], ['leads'], ['kanban'], ['export-preview'], ['opportunity-approach'], ['opportunity-coverage'], ['opportunity-discovery'], ['opportunity-history']];
  return useMutation({
    mutationKey: ['bloquear', id], retry: false,
    mutationFn: async () => {
      const data = await api<BlockState>(`/leads/${encodeURIComponent(id)}/block`, { method: 'POST', body: JSON.stringify({ confirmar: true } satisfies components['schemas']['BloqueioRequest']) });
      if (data?.bloqueado !== true || data.registro?.place_id !== id || data.identificadores?.place_id !== id) {
        throw new Error('Resposta de bloqueio incompleta ou incompatível.');
      }
      return data;
    },
    onMutate: async () => {
      const session = client.getQueryData<Session>(['sessao']);
      await Promise.all(affected.map((queryKey) => client.cancelQueries({ queryKey })));
      return { session };
    },
    onSuccess: async (data, _variables, context) => {
      await Promise.all(affected.map((queryKey) => client.cancelQueries({ queryKey })));
      if (client.getQueryData<Session>(['sessao'])?.usuario !== context?.session?.usuario) return;
      client.setQueryData(['block', id], data);
      await Promise.all(affected.map((queryKey) => client.invalidateQueries({ queryKey, refetchType: 'all' })));
    },
    onError: async (error) => {
      if (!(error instanceof ApiError) || error.status === 0 || error.status >= 500) {
        await Promise.all(affected.map((queryKey) => client.invalidateQueries({ queryKey, refetchType: 'all' })));
      }
    },
  });
}

function expireSession(error: Error) {
  if (error instanceof ApiError && error.status === 401) {
    clearOpportunityPending();
    queryClient.setQueryData(['sessao'], null);
    queryClient.removeQueries({ predicate: (query) => query.queryKey[0] !== 'sessao' });
  }
}

export const queryClient = new QueryClient({
  queryCache: new QueryCache({ onError: expireSession }),
  mutationCache: new MutationCache({ onError: expireSession }),
  defaultOptions: { queries: {
    staleTime: 30_000,
    retry: (count, error) => count < 1 && !(error instanceof ApiError && [401, 403, 404, 422].includes(error.status)),
  } },
});

export function useSession() {
  return useQuery({ queryKey: ['sessao'], queryFn: async ({ signal }): Promise<Session | null> => {
    try { return await api<Session>('/sessao', { signal }); }
    catch (error) { if (error instanceof ApiError && error.status === 401) { clearOpportunityPending(); return null; } throw error; }
  } });
}

export function useDashboard() {
  return useQuery({ queryKey: ['dashboard'], queryFn: ({ signal }) => api<Dashboard>('/dashboard', { signal }) });
}

export function useLeads(filters: string) {
  return useQuery({ queryKey: ['leads', filters], placeholderData: keepPreviousData, queryFn: ({ signal }) => api<Leads>(`/leads?${filters}`, { signal }) });
}

export function useLead(id: string) {
  return useQuery({ queryKey: ['lead', id], queryFn: ({ signal }) => api<LeadDetail>(`/leads/${encodeURIComponent(id)}`, { signal }) });
}

export function useChangeStatus(id: string) {
  const client = useQueryClient();
  const affected = [['lead', id], ['leads'], ['kanban'], ['dashboard'], ['export-preview']];
  return useMutation({
    mutationKey: ['status', id], retry: false,
    mutationFn: (data: StatusRequest) => api<LeadDetail>(`/leads/${encodeURIComponent(id)}/status`, { method: 'PATCH', body: JSON.stringify(data) }),
    onMutate: async () => {
      const session = client.getQueryData<Session>(['sessao']);
      await Promise.all(affected.map((queryKey) => client.cancelQueries({ queryKey })));
      return { session };
    },
    onSuccess: async (data, _variables, context) => {
      await Promise.all(affected.map((queryKey) => client.cancelQueries({ queryKey })));
      if (client.getQueryData<Session>(['sessao'])?.usuario !== context?.session?.usuario) return;
      client.setQueryData(['lead', id], data);
      await Promise.all([['leads'], ['kanban'], ['dashboard'], ['export-preview'], ['opportunity-coverage']].map((queryKey) => client.invalidateQueries({ queryKey, refetchType: 'all' })));
    },
    onError: async (error) => {
      if (!(error instanceof ApiError) || error.status === 0 || error.status >= 500) {
        await Promise.all(affected.map((queryKey) => client.invalidateQueries({ queryKey, refetchType: 'all' })));
      }
    },
  });
}

export function useNotes(id: string) {
  return useQuery({ queryKey: ['notas', id], queryFn: ({ signal }) => api<Notes>(`/leads/${encodeURIComponent(id)}/notas`, { signal }) });
}

export function useAddNote(id: string) {
  const client = useQueryClient();
  const queryKey = ['notas', id];
  return useMutation({
    mutationKey: ['adicionar-nota', id], retry: false,
    mutationFn: (data: NoteRequest) => api<Note>(`/leads/${encodeURIComponent(id)}/notas`, { method: 'POST', body: JSON.stringify(data) }),
    onMutate: async () => {
      const session = client.getQueryData<Session>(['sessao']);
      await client.cancelQueries({ queryKey });
      return { session };
    },
    onSuccess: async (note, _variables, context) => {
      await client.cancelQueries({ queryKey });
      if (client.getQueryData<Session>(['sessao'])?.usuario !== context?.session?.usuario) return;
      // Merge only the server-confirmed note; ID reconciliation prevents duplication.
      client.setQueryData<Notes>(queryKey, (previous) => previous ? {
        items: [note, ...previous.items.filter((item) => item.id !== note.id)].sort((a, b) => b.criado_em.localeCompare(a.criado_em) || b.id - a.id),
      } : undefined);
      await client.invalidateQueries({ queryKey, refetchType: 'all' });
    },
    onError: async (error) => {
      if (!(error instanceof ApiError) || error.status === 0 || error.status >= 500) {
        await client.invalidateQueries({ queryKey, refetchType: 'all' });
      }
    },
  });
}
