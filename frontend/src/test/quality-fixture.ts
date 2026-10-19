import type { components } from '../types/api';
export const qualityFixture: components['schemas']['OpportunityQuality'] = {
  projection_version: 'quality-v1', opportunity_id: 1, assessment_id: 1, contexto: 'a'.repeat(64),
  proximo_passo: 'verificar', disponibilidade_operacional: 'permitida_pelas_verificacoes_locais',
  fonte: 'cadastro_local', estado_contexto: 'atual', completude: 'suficiente_para_hipotese',
  contradicao: 'nao_registrada', revisao_humana: 'nao_avaliada', relevancia_servico: 'hipotese_tecnica',
  viabilidade: 'desconhecida', consentimento: 'desconhecido', situacao_externa: 'desconhecida', possui_eventos_historicos: false,
  motivos: [{ codigo: 'sem_confirmacao', descricao: 'Sem confirmação humana vigente.', referencias: [] }],
  limitacoes: ['Situação externa desconhecida.'], eventos: [], desconhecidos: [],
};
