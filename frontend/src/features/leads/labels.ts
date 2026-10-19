import type { components } from '../../types/api';

export const presenceLabels = ['Sem site cadastrado', 'Google Site', 'Site fora do ar', 'Link de WhatsApp',
  'Domínio estacionado', 'Rede social / agregador', 'Construtor gratuito', 'Marketplace', 'Site com falhas', 'Site saudável'];
export const statusLabels: Record<string, string> = { novo: 'Novo', contatado: 'Contatado', em_conversa: 'Em conversa', proposta: 'Proposta', fechado: 'Fechado', perdido: 'Perdido' } satisfies Record<components['schemas']['StatusLead'], string>;
