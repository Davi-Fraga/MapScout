import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useRef } from 'react';
import { api, ApiError } from '../api/client';
import type { components } from '../types/api';
import type { Session } from './index';

export type Operations = components['schemas']['OperacoesResponse'];
export type Operation = components['schemas']['OperacaoResponse'];
export type ScanRequest = components['schemas']['VarreduraRequest'];
export type EnrichmentRequest = components['schemas']['EnriquecimentoRequest'];
export type OperationConfig = components['schemas']['ConfiguracaoOperacionalResponse'];
export type Scan = components['schemas']['VarreduraResponse'];

export function operationPolling(data?: Operations) {
  return data?.operacao?.ativa || data?.operacao?.monitor_ativo ? 1000 : 5000;
}

export function useOperations() {
  const client = useQueryClient();
  return useQuery({ queryKey: ['operations'], staleTime: 0, enabled: client.getQueryData<Session | null>(['sessao']) !== null,
    queryFn: ({ signal }) => {
      const previous = client.getQueryData<Operations>(['operations'])?.operacao;
      const params = previous?.processo_id ? `?processo_id=${encodeURIComponent(previous.processo_id)}&desde_revisao=${previous.revisao_dados}&desde_assessments=${previous.revisao_assessments ?? 0}` : '';
      return api<Operations>(`/operacoes${params}`, { signal });
    },
    refetchInterval: (query) => operationPolling(query.state.data),
  });
}

export function useOperationConfig() {
  const client = useQueryClient();
  return useQuery({ queryKey: ['operation-config'], enabled: client.getQueryData<Session | null>(['sessao']) !== null, queryFn: ({ signal }) => api<OperationConfig>('/operacoes/configuracao', { signal }) });
}

export function useScan(id: number | null) {
  const client = useQueryClient();
  return useQuery({ queryKey: ['scan', id], enabled: id !== null && client.getQueryData<Session | null>(['sessao']) !== null,
    queryFn: ({ signal }) => api<Scan>(`/varreduras/${id}`, { signal }),
  });
}

export function useOperationAction() {
  const client = useQueryClient();
  return useMutation({ retry: false,
    mutationFn: async (action: { path: string; body: ScanRequest | EnrichmentRequest | { confirmar: true } }) => {
      const data = await api<Operation>(action.path, { method: 'POST', body: JSON.stringify(action.body) });
      if (!data?.execucao_id || !data.status) throw new Error('Resposta incompleta. Verifique o estado antes de repetir.');
      return data;
    },
    onMutate: () => ({ session: client.getQueryData<Session>(['sessao']) }),
    onSettled: async (_data, error, _variables, context) => {
      if (error instanceof ApiError && error.status === 401) return;
      if (client.getQueryData<Session>(['sessao'])?.usuario !== context?.session?.usuario) return;
      await client.invalidateQueries({ queryKey: ['operations'], refetchType: 'all' });
    },
  });
}

export function OperationsSync() {
  const { data } = useOperations();
  const client = useQueryClient();
  const seen = useRef('');
  const seenAssessments = useRef('');
  useEffect(() => {
    const op = data?.operacao;
    if (!op?.revisao_assessments || client.getQueryData<Session | null>(['sessao']) === null) return;
    const token = `${op.processo_id}:${op.revisao_assessments}`;
    if (seenAssessments.current === token) return;
    seenAssessments.current = token;
    for (const key of ['opportunity-coverage', 'opportunity-discovery']) void client.invalidateQueries({ queryKey: [key] });
    for (const id of op.assessments_alterados || []) for (const key of ['opportunities', 'opportunity-archive']) void client.invalidateQueries({ queryKey: [key, id] });
    for (const id of op.oportunidades_assessments || []) for (const key of ['opportunity-history', 'opportunity-approach']) void client.invalidateQueries({ queryKey: [key, id] });
  }, [data, client]);
  useEffect(() => {
    const operation = data?.operacao;
    if (client.getQueryData<Session | null>(['sessao']) === null) return;
    if (!operation || !operation.revisao_dados) return;
    const revision = `${operation.processo_id}:${operation.revisao_dados}`;
    if (seen.current === revision) return;
    seen.current = revision;
    const keys: unknown[][] = [['leads'], ['kanban'], ['dashboard'], ['export-preview'], ['operation-config'], ['scan'], ['opportunity-coverage']];
    for (const id of operation.leads_alterados) keys.push(['lead', id], ['approach', id], ['opportunities', id]);
    if (operation.leads_alterados.length) keys.push(['opportunity-approach'], ['opportunity-history'], ['opportunity-archive'], ['opportunity-discovery']);
    for (const id of operation.contatos_alterados) keys.push(['block', id]);
    for (const key of keys) void client.invalidateQueries({ queryKey: key, refetchType: 'all' });
  }, [data, client]);
  return null;
}
