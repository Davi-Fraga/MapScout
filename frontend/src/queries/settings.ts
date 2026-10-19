import { useIsMutating, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api, ApiError } from '../api/client';
import type { components } from '../types/api';
import type { Session } from './index';

export type Settings = components['schemas']['ConfiguracoesResponse'];
export type Automations = components['schemas']['AutomacoesResponse'];
export type Routine = components['schemas']['RotinaResponse'];
export type RoutineExecution = components['schemas']['ExecucaoRotinaResponse'];
type Run = { id: Routine['id']; processo_id: string };

export function useSettings() {
  const client = useQueryClient();
  return useQuery({ queryKey: ['settings'], enabled: client.getQueryData<Session | null>(['sessao']) !== null, queryFn: ({ signal }) => api<Settings>('/configuracoes', { signal }) });
}

export function useAutomations() {
  const client = useQueryClient();
  const pending = useIsMutating({ mutationKey: ['automation'] }) > 0;
  return useQuery({ queryKey: ['automations'], staleTime: 0, enabled: client.getQueryData<Session | null>(['sessao']) !== null,
    queryFn: ({ signal }) => api<Automations>('/automacoes', { signal }),
    refetchInterval: (query) => pending || query.state.data?.rotinas.some((routine) => routine.execucao !== null) ? 1000 : 5000,
  });
}

export function useRunAutomation() {
  const client = useQueryClient();
  return useMutation({ mutationKey: ['automation'], retry: false,
    mutationFn: async (run: Run) => {
      const data = await api<RoutineExecution>(`/automacoes/${encodeURIComponent(run.id)}/executar`, { method: 'POST', body: JSON.stringify({ confirmar: true, processo_id: run.processo_id } satisfies components['schemas']['ExecutarRotinaRequest']) });
      if (!data?.execucao_id || data.processo_id !== run.processo_id || data.rotina_id !== run.id || !data.encerrado_em || !['concluido', 'parcialmente_concluido'].includes(data.estado)) throw new Error('Resposta incompleta. Consulte o estado antes de repetir.');
      return data;
    },
    onMutate: () => ({ session: client.getQueryData<Session>(['sessao']) }),
    onSettled: async (_result, error, _variables, context) => {
      if (error instanceof ApiError && error.status === 401) return;
      if (client.getQueryData<Session>(['sessao'])?.usuario !== context?.session?.usuario) return;
      // Business caches change only through the existing persisted-data revisions.
      await Promise.all([['automations'], ['operations']].map((queryKey) => client.invalidateQueries({ queryKey, refetchType: 'all' })));
    },
  });
}
