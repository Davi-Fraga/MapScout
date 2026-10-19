import { Link } from 'react-router';
import { Star, ArrowUpRight, ShieldBan } from 'lucide-react';
import type { Lead } from '../../queries';
import { StatusControl } from './StatusControl';
import { presenceLabels } from './labels';

const number = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 });

export function KanbanCard({ lead, context }: { lead: Lead; context: string }) {
  return <article className="kanban-card" aria-label={lead.display_name}>
    <div className="kanban-card-heading"><Link className="company" to={`/leads/${encodeURIComponent(lead.place_id)}?${context}`}>{lead.display_name}<ArrowUpRight size={14} /></Link><strong className="score" title="Score efetivo">{number.format(lead.score)}</strong></div>
    <p className="muted">{lead.cidade || 'Cidade não informada'}{lead.rating !== null ? <span className="rating"><Star size={12} />{number.format(lead.rating)}{lead.user_rating_count !== null ? ` (${lead.user_rating_count})` : ''}</span> : null}</p>
    <span className={`badge presence-${lead.presence_level ?? 'unknown'}`}>{lead.presence_level === null ? 'Não classificado' : `${lead.presence_level} · ${presenceLabels[lead.presence_level]}`}</span>
    {lead.bloqueado ? <span className="blocked-label"><ShieldBan size={12} />Bloqueado para exportação</span> : null}
    <StatusControl id={lead.place_id} current={lead.status_lead} />
  </article>;
}
