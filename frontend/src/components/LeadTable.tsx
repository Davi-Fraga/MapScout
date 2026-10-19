import { Globe, Star, CircleOff } from 'lucide-react';
import { Link, useLocation } from 'react-router';
import { safeWebUrl as website } from '../api/links';
import type { Lead } from '../queries';
import { EmptyState } from './Feedback';
import { presenceLabels, statusLabels } from '../features/leads/labels';
const number = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 });

export function LeadTable({ leads, selection }: { leads: Lead[]; selection?: { ids: string[]; change: (id: string) => void; disabled: boolean; full: boolean } }) {
  const location = useLocation();
  if (!leads.length) return <EmptyState />;
  return <div className="table-scroll"><table className="lead-table">
    <thead><tr><th>Empresa</th><th>Presença digital</th><th>Reputação</th><th className="numeric">Score</th><th>Status</th></tr></thead>
    <tbody>{leads.map((lead) => <tr key={lead.place_id}>
      <td>{selection ? <input type="checkbox" aria-label={`Selecionar ${lead.display_name}`} checked={selection.ids.includes(lead.place_id)} disabled={selection.disabled || (selection.full && !selection.ids.includes(lead.place_id))} onChange={() => selection.change(lead.place_id)} /> : null}<Link className="company company-link" to={`/leads/${encodeURIComponent(lead.place_id)}${location.pathname === '/leads' ? location.search : ''}`}>{lead.display_name}</Link><span className="secondary">{lead.cidade || 'Cidade nao informada'}</span>
        {website(lead.website_uri) ? <a className="website" href={website(lead.website_uri)} target="_blank" rel="noopener noreferrer"><Globe size={12} />{lead.website_uri}</a>
          : <span className="secondary">{lead.national_phone_number || 'Contato não informado'}</span>}
        <span className="mobile-meta">{statusLabels[lead.status_lead] || lead.status_lead}{lead.rating !== null ? ` · ${number.format(lead.rating)} (${lead.user_rating_count ?? 0})` : ''}</span>
        {lead.bloqueado ? <span className="blocked-label"><CircleOff size={12} />Bloqueado para exportação</span> : null}</td>
      <td><span className={`badge presence-${lead.presence_level ?? 'unknown'}`}>
        {lead.presence_level === null ? <CircleOff size={12} /> : null}
        {lead.presence_level === null ? 'Não classificado' : presenceLabels[lead.presence_level]}</span></td>
      <td>{lead.rating !== null ? <span className="rating"><Star size={13} />{number.format(lead.rating)}<span className="muted">({number.format(lead.user_rating_count ?? 0)})</span></span> : <span className="muted">Sem avaliações</span>}</td>
      <td className="numeric score">{number.format(lead.score)}</td>
      <td><span className="status"><span className={`status-dot status-${lead.status_lead}`} />{statusLabels[lead.status_lead] || lead.status_lead}</span></td>
    </tr>)}</tbody>
  </table></div>;
}
