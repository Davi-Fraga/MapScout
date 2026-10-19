import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../api/client';
import type { components } from '../types/api';

export type Discovery = components['schemas']['DiscoveryResponse'];
export function normalizeDiscoveryParams(input: URLSearchParams) {
  const result = new URLSearchParams();
  const options: Record<string, string[]> = {
    origem_evidencia: ['tecnica', 'relato_humano'],
    familia: ['revisao_tecnica', 'destino_digital', 'manutencao_tecnica_web', 'sistemas_personalizados', 'automacao_processos', 'integracao_sistemas', 'evolucao_sistema_existente'], servico: ['revisao_link', 'revisao_destino', 'revisao_mobile', 'sistema_personalizado', 'automacao_processo', 'integracao_sistemas', 'manutencao_evolucao'],
    tipo: ['revisao_link_http404', 'revisao_destino_sem_url', 'revisao_destino_whatsapp', 'revisao_destino_social', 'revisao_destino_agregador', 'revisao_destino_marketplace', 'revisao_destino_subdominio', 'revisao_viewport_mobile', 'levantamento_sistema_sob_medida', 'levantamento_automacao_tarefa', 'levantamento_integracao_fluxo', 'levantamento_manutencao_evolucao'],
    qualificacao: ['nao_avaliada', 'sem_decisao_atual', 'confirmada', 'descartada', 'insuficiente'],
    proximo_passo: ['nao_abordar', 'verificar', 'qualificar', 'considerar_abordagem'],
    disponibilidade_operacional: ['bloqueada', 'suspensa_contexto', 'permitida_pelas_verificacoes_locais'],
    evento_declarado: ['contato_realizado', 'resposta_recebida', 'conversa_comercial', 'proposta_apresentada', 'negocio_fechado', 'oportunidade_perdida'],
    estado: ['atual', 'obsoleta', 'todos'], ordenacao: ['recentes', 'nome_asc'],
  };
  for (const [key, values] of Object.entries(options)) {
    const value = input.get(key);
    if (value && values.includes(value)) result.set(key, value);
  }
  for (const key of ['busca', 'cidade']) {
    const value = input.get(key)?.trim().slice(0, 200);
    if (value) result.set(key, value);
  }
  for (const key of ['pagina', 'limite']) {
    const value = input.get(key), number = Number(value);
    if (value && /^\d+$/.test(value) && Number.isSafeInteger(number) && number >= 1 && (key !== 'limite' || number <= 100)) result.set(key, String(number));
  }
  return result;
}
export function useDiscovery(filters: string) {
  const client = useQueryClient();
  return useQuery({ queryKey: ['opportunity-discovery', filters], enabled: client.getQueryData(['sessao']) !== null, queryFn: ({ signal }) => api<Discovery>(`/oportunidades?${filters}`, { signal }) });
}
