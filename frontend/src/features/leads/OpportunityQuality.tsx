import type { components } from '../../types/api';

import { nextSteps, availability } from './quality-labels';
const events: Record<string, string> = {
  contato_realizado: 'Contato realizado', resposta_recebida: 'Resposta recebida',
  conversa_comercial: 'Conversa comercial', proposta_apresentada: 'Proposta apresentada',
  negocio_fechado: 'Negócio fechado (declarado)', oportunidade_perdida: 'Oportunidade perdida (declarada)',
};
export function OpportunityQuality({ quality }: { quality?: components['schemas']['OpportunityQuality'] }) {
  if (!quality) return null;
  return <div className="opportunity-quality">
    <p><strong>{nextSteps[quality.proximo_passo]}</strong> · {availability[quality.disponibilidade_operacional]}</p>
    <details><summary>Qualidade e próximo passo · assessment #{quality.assessment_id}</summary>
      <p>{quality.fonte === 'cadastro_local' ? 'Cadastro técnico local' : 'Relato da empresa declarado pelo operador'} · Contexto {quality.estado_contexto} · {quality.completude === 'suficiente_para_hipotese' ? 'Suficiente para hipótese' : quality.completude}</p>
      <ul>{quality.motivos.map(reason => <li key={reason.codigo}>{reason.descricao}{reason.referencias?.length ? ` · Referências ${reason.referencias.map(id => `#${id}`).join(', ')}` : ''}</li>)}</ul>
      {quality.eventos?.length ? <ul>{quality.eventos.map(event => <li key={event.id}>#{event.id} · {events[event.tipo] || event.tipo} · Registro {event.registrado_em} UTC</li>)}</ul> : <p>Nenhum evento comercial vigente neste contexto.</p>}
      {quality.possui_eventos_historicos ? <p>Há eventos históricos; consulte o acompanhamento.</p> : null}
      <ul>{quality.limitacoes.map((text, index) => <li key={`${index}:${text}`}>{text}</li>)}</ul>
      {quality.desconhecidos?.length ? <p>Desconhecidos declarados: {quality.desconhecidos.join(', ')}.</p> : null}
      <p>Recomendação consultiva. Consentimento e viabilidade desconhecidos. Nenhum envio autorizado automaticamente.</p>
    </details>
  </div>;
}
