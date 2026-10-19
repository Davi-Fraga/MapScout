import { useQuery } from '@tanstack/react-query';
import { api } from '../api/client';
import type { components, paths } from '../types/api';
import { statusOptions } from '../types/status-options';
import { normalizeDiscoveryParams } from './opportunity-discovery';
import { restrictedReview } from '../review-mode';

export type Kanban = components['schemas']['KanbanResponse'];
export type KanbanPage = components['schemas']['KanbanPaginaResponse'];
export const kanbanPageKeys = [...statusOptions.map((status) => `pagina_${status}` as const), 'pagina_inconsistentes'] as const satisfies readonly (keyof NonNullable<paths['/api/v1/kanban']['get']['parameters']['query']>)[];

// URL normalization is syntactic only; selection and page reconciliation belong to the API.
export function normalizeKanbanParams(input: URLSearchParams) {
  const result = new URLSearchParams();
  for (const key of ['busca', 'cidade']) {
    const value = input.get(key)?.trim().slice(0, 200);
    if (value) result.set(key, value);
  }
  const level = input.get('nivel');
  if (level !== null && /^\d$/.test(level)) result.set('nivel', level);
  const status = input.get('status_lead');
  if (statusOptions.some((value) => value === status)) result.set('status_lead', status!);
  const score = input.get('min_score');
  if (score?.trim() && Number.isFinite(Number(score)) && Number(score) > 0) result.set('min_score', String(Number(score)));
  const order = input.get('ordenacao');
  if (order && ['score_desc', 'nome_asc', 'recentes'].includes(order)) result.set('ordenacao', order);
  for (const key of ['limite', ...kanbanPageKeys]) {
    const value = input.get(key);
    const number = Number(value);
    if (value && /^\d+$/.test(value) && Number.isSafeInteger(number) && number >= 1 && (key !== 'limite' || number <= 100)) result.set(key, String(number));
  }
  return result;
}

export function useKanban(filters: string) {
  return useQuery({ queryKey: ['kanban', filters], queryFn: ({ signal }) => api<Kanban>(`/kanban?${filters}`, { signal }) });
}

export function leadReturn(search: string) {
  const params = new URLSearchParams(search);
  if (restrictedReview()) {
    const normalized = params.get('origem') === 'oportunidades' ? normalizeDiscoveryParams(params).toString() : '';
    return { to: `/oportunidades${normalized ? `?${normalized}` : ''}`, label: 'Voltar às oportunidades' };
  }
  const lote = params.get('lote');
  if (params.get('origem') === 'lote' && lote && /^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i.test(lote)) {
    const next = new URLSearchParams({ lote });
    const retorno = params.get('retorno');
    if (retorno && /^\/leads(?:\?|$)/.test(retorno) && !/[\\\r\n]/.test(retorno)) next.set('retorno', retorno);
    const pagina = Number(params.get('pagina_lote'));
    if (Number.isSafeInteger(pagina) && pagina >= 1 && pagina <= 4) next.set('pagina_lote', String(pagina));
    return { to: `/operacoes?${next}`, label: 'Voltar ao lote' };
  }
  if (params.get('origem') === 'oportunidades') {
    const normalized = normalizeDiscoveryParams(params).toString();
    return { to: `/oportunidades${normalized ? `?${normalized}` : ''}`, label: 'Voltar às oportunidades' };
  }
  if (params.get('origem') === 'kanban') {
    const normalized = normalizeKanbanParams(params).toString();
    return { to: `/kanban${normalized ? `?${normalized}` : ''}`, label: 'Voltar ao Kanban' };
  }
  params.delete('origem');
  params.delete('oportunidade');
  params.delete('lote'); params.delete('retorno'); params.delete('pagina_lote');
  return { to: `/leads${params.size ? `?${params}` : ''}`, label: 'Voltar à lista' };
}
