import type { ReactNode } from 'react';
import { ArrowLeft, ExternalLink } from 'lucide-react';
import { Link, useLocation, useParams } from 'react-router';
import { useQuery } from '@tanstack/react-query';
import { api } from '../api/client';
import type { Tracking } from '../queries/opportunity-history';
import { useLead } from '../queries';
import { ApiError } from '../api/client';
import { safeWebUrl } from '../api/links';
import { Loading, ErrorState } from '../components/Feedback';
import { presenceLabels, statusLabels } from '../features/leads/labels';
import { StatusControl } from '../features/leads/StatusControl';
import { NotesSection } from '../features/leads/NotesSection';
import { BlockControl } from '../features/leads/BlockControl';
import { ApproachSection } from '../features/leads/ApproachSection';
import { leadReturn } from '../queries/kanban';
import { OpportunitiesSection } from '../features/leads/OpportunitiesSection';
import { ProcessEvidenceSection } from '../features/leads/ProcessEvidenceSection';
import { restrictedReview } from '../review-mode';

function Field({ label, children }: { label: string; children: ReactNode }) {
  return <div className="audit-field"><dt>{label}</dt><dd>{children}</dd></div>;
}
function ExternalValue({ value }: { value: string | null }) {
  const href = restrictedReview() ? null : safeWebUrl(value);
  return href ? <a className="audit-link" href={href} target="_blank" rel="noopener noreferrer">{value}<ExternalLink size={13} /></a> : <span>{value || 'Não informado'}</span>;
}
function booleanValue(value: boolean | null) { return value === null ? 'Não analisado' : value ? 'Sim' : 'Não'; }
function timestamp(value: string | null) {
  if (!value) return 'Não registrado';
  // SQLite stores naive UTC; do not interpret it as the browser's local timezone.
  const date = new Date(/(?:Z|[+-]\d\d:\d\d)$/.test(value) ? value : `${value}Z`);
  return Number.isNaN(date.getTime()) ? value : `${new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short', timeStyle: 'short', timeZone: 'UTC' }).format(date)} UTC`;
}
const number = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 });

export function LeadDetailPage() {
  const { id = '' } = useParams();
  const location = useLocation();
  const lead = useLead(id);
  const selectedId = Number(new URLSearchParams(location.search).get('oportunidade'));
  const selected = useQuery({ queryKey: ['opportunity-history', selectedId, 1, 1], enabled: Number.isSafeInteger(selectedId) && selectedId > 0 && !!lead.data,
    queryFn: ({ signal }) => api<Tracking>(`/oportunidades/${selectedId}/acompanhamento`, { signal }) });
  const humanRoot = selected.data?.place_id === id && selected.data.snapshot && 'raiz_id' in selected.data.snapshot ? selected.data.snapshot.raiz_id : null;
  const destination = leadReturn(location.search);
  const back = <Link className="detail-back" to={destination.to}><ArrowLeft size={16} />{destination.label}</Link>;
  if (lead.isPending) return <>{back}<Loading /></>;
  if (lead.error) return <>{back}{lead.error instanceof ApiError && lead.error.status === 404
    ? <div className="feedback" role="alert"><h1>Lead não encontrado</h1><p>Este registro não está disponível na base.</p></div>
    : <ErrorState error={lead.error} retry={() => void lead.refetch()} />}</>;
  const data = lead.data;
  return <>{back}<header className="detail-heading"><div><p className="eyebrow">Auditoria do lead</p><h1>{data.display_name}</h1><p className="muted">{data.cidade || 'Cidade não informada'}</p></div>
    <div className="detail-summary"><span className="status">{statusLabels[data.status_lead] || data.status_lead}</span><span>Score <strong>{number.format(data.score)}</strong></span></div></header>
    {!restrictedReview() ? <StatusControl key={data.place_id} id={data.place_id} current={data.status_lead} /> : null}
    {data.bloqueado ? <p className="blocked-label"><strong>Bloqueado para exportação</strong></p> : null}
    {!restrictedReview() ? <BlockControl key={`block-${data.place_id}`} id={data.place_id} /> : null}
    <section className="audit-section"><h2>Contato</h2><dl className="audit-grid">
      <Field label="Telefone">{data.national_phone_number || 'Não informado'}</Field>
      <Field label="Site cadastrado"><ExternalValue value={data.website_uri} /></Field>
      <Field label="E-mails encontrados">{data.emails === null ? 'Não registrados' : data.emails || 'Nenhum registrado'}</Field>
      <Field label="WhatsApp encontrado"><ExternalValue value={data.whatsapp_url} /></Field>
      <Field label="Instagram"><ExternalValue value={data.instagram_url} /></Field>
      <Field label="Facebook"><ExternalValue value={data.facebook_url} /></Field>
    </dl></section>
    <section className="audit-section"><h2>Presença digital</h2><dl className="audit-grid">
      <Field label="Nível de presença"><span className={`badge presence-${data.presence_level ?? 'unknown'}`}>{data.presence_level === null ? 'Não classificado' : `${data.presence_level} · ${presenceLabels[data.presence_level]}`}</span></Field>
      <Field label="Nível registrado">{data.presence_level_registrado ?? 'Não registrado'}</Field>
      <Field label="Evidência registrada"><span className="evidence">{data.presence_evidence || 'Sem evidência registrada'}</span></Field>
      <Field label="HTTP observado">{data.website_status_code ?? 'Não registrado'}</Field>
      <Field label="SSL">{booleanValue(data.has_ssl)}</Field>
      <Field label="Viewport mobile">{booleanValue(data.has_mobile_viewport)}</Field>
      <Field label="Ano de copyright">{data.copyright_year ?? 'Não registrado'}</Field>
      <Field label="Tecnologias detectadas">{data.tech_detected === null ? 'Não registradas' : data.tech_detected || 'Nenhuma registrada'}</Field>
    </dl></section>
    <section className="audit-section"><h2>Empresa</h2><dl className="audit-grid">
      <Field label="Endereço">{data.formatted_address || 'Não informado'}</Field>
      <Field label="Categoria principal">{data.primary_type_display_name || 'Não informada'}</Field>
      <Field label="Situação no Google">{data.business_status || 'Não informada'}</Field>
      <Field label="Avaliação">{data.rating === null ? 'Não informada' : number.format(data.rating)}</Field>
      <Field label="Quantidade de avaliações">{data.user_rating_count ?? 'Não informada'}</Field>
      <Field label="Google Maps"><ExternalValue value={data.google_maps_uri} /></Field>
    </dl></section>
    <section className="audit-section"><h2>Metadados</h2><dl className="audit-grid">
      <Field label="Place ID">{data.place_id}</Field>
      <Field label="Score registrado">{data.score_registrado === null ? 'Não registrado' : number.format(data.score_registrado)}</Field>
      <Field label="Coleta">{timestamp(data.coletado_em)}</Field>
      <Field label="Checagem cadastrada">{timestamp(data.checado_em)}</Field>
      <Field label="Enriquecimento">{timestamp(data.enriquecido_em)}</Field>
    </dl></section><OpportunitiesSection key={`opportunities-${data.place_id}`} id={data.place_id} selectedId={humanRoot ? 0 : selectedId} /><ProcessEvidenceSection lead={data.place_id} selectedRoot={humanRoot} selectedOpportunity={humanRoot ? selectedId : null} />{!restrictedReview() ? <><ApproachSection key={`approach-${data.place_id}`} id={data.place_id} /><NotesSection key={`notes-${data.place_id}`} id={data.place_id} /></> : null}</>;
}
