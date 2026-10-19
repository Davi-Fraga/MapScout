import { useState } from 'react';
import { Copy, FileText, RotateCcw, Search } from 'lucide-react';
import { safeWebUrl } from '../../api/links';
import { ApiError } from '../../api/client';
import { ErrorState, Loading } from '../../components/Feedback';
import { useAssessment, useOpportunityAction, useOpportunityApproach } from '../../queries/opportunities';
import { ApproachDraft } from './ApproachDraft';
import { OpportunityQualification } from './OpportunityQualification';
import { useHistoricalOpportunities } from '../../queries/opportunity-history';
import { restrictedReview } from '../../review-mode';

const states = { nunca_avaliado: 'Nunca avaliado', atual: 'Avaliação atual', obsoleta: 'Avaliação obsoleta', incompativel: 'Avaliação incompatível' };
const familyLabels: Record<string, string> = { revisao_tecnica: 'Revisão técnica', destino_digital: 'Destino digital', manutencao_tecnica_web: 'Manutenção técnica web' };
const familyStates: Record<string, string> = { avaliado: 'Avaliado', insuficiente: 'Insuficiente', inconclusivo: 'Inconclusivo' };
const fields: Record<string, string> = { website_uri: 'URL cadastrada', website_status_code: 'HTTP registrado', presence_level: 'Nível registrado', enriquecido_em: 'Enriquecimento registrado', has_mobile_viewport: 'Sinal de viewport identificado pelo parser' };

export function OpportunitiesSection({ id, selectedId = 0 }: { id: string; selectedId?: number }) {
  const query = useAssessment(id);
  const action = useOpportunityAction(id);
  const [uncertain, setUncertain] = useState(false);
  return <section className="audit-section opportunities-section"><h2>Oportunidades</h2>
    {query.isPending ? <Loading /> : query.error ? <ErrorState error={query.error} retry={() => void query.refetch()} /> : <>
      <p><strong>{states[query.data.estado]}</strong></p>
      {query.data.snapshot ? <>
        <p>{query.data.snapshot.resultado === 'insuficiente' ? 'Evidência insuficiente. ' : query.data.snapshot.resultado === 'inconclusivo' ? 'Evidência inconclusiva. ' : ''}{query.data.snapshot.motivo}</p>
        <p className="muted">Avaliação: {query.data.criado_em} UTC · {query.data.autor} · {query.data.rules_version}</p>
        <dl className="audit-grid">{query.data.snapshot.evidencias.map((evidence) => {
          const value = evidence.valor === null ? 'Desconhecido' : typeof evidence.valor === 'boolean' ? evidence.valor ? 'Sim (true)' : 'Não (false)' : String(evidence.valor);
          const href = !restrictedReview() && evidence.campo === 'website_uri' ? safeWebUrl(value) : null;
          return <div className="audit-field" key={evidence.campo}><dt>{fields[evidence.campo] || evidence.campo} · cadastro local</dt><dd>{href ? <a href={href} target="_blank" rel="noopener noreferrer">{value}</a> : value}</dd></div>;
        })}</dl>
        <dl className="audit-grid">{Object.entries(query.data.snapshot.familias || {}).map(([family, state]) => <div className="audit-field" key={family}><dt>{familyLabels[family] || family}</dt><dd>{familyStates[state] || state}</dd></div>)}</dl>
        <ul>{query.data.snapshot.limitacoes?.map((item) => <li key={item}>{item}</li>)}</ul>
      </> : <p>{query.data.estado === 'incompativel' ? 'Snapshot não interpretável; histórico original preservado.' : 'Nenhuma avaliação registrada.'}</p>}
      {query.data.oportunidades?.map((item) => <div key={item.id} id={`oportunidade-${item.id}`}>
        {selectedId === item.id ? <p className="muted">Oportunidade selecionada no catálogo · #{item.id}</p> : null}
        <h3>{item.servico}</h3><dl className="audit-grid">
          <div className="audit-field"><dt>Fato histórico</dt><dd>{item.fato}</dd></div>
          <div className="audit-field"><dt>Inferência</dt><dd>{item.inferencia}</dd></div>
          <div className="audit-field"><dt>Confiança {item.confianca}</dt><dd>{item.motivo_confianca}</dd></div>
        </dl><p>Oportunidade potencial; necessidade e interesse desconhecidos.</p>
        {!restrictedReview() ? query.data.estado === 'atual' ? <OpportunityText key={`${id}:${query.data.id}:${item.id}`} leadId={id} id={item.id} verifying={query.isFetching} /> : <p>Reavalie antes de obter uma abordagem.</p> : null}
        <OpportunityQualification id={item.id} leadId={id} />
      </div>)}
      {!restrictedReview() ? <button className="button" disabled={action.isPending || query.isFetching || uncertain} onClick={() => action.mutate(undefined, { onError: (error) => setUncertain(!(error instanceof ApiError) || error.status === 0 || error.status >= 500) })}><Search size={16} />{action.isPending ? 'Avaliando...' : query.data.estado === 'nunca_avaliado' ? 'Avaliar dados registrados' : 'Reavaliar dados registrados'}</button> : null}
    </>}
    {action.error ? <p role="alert">{action.error.message}</p> : null}
    <OpportunityArchive key={`${id}:${selectedId}`} leadId={id} selectedId={Number.isSafeInteger(selectedId) && selectedId > 0 ? selectedId : null} displayedIds={query.data?.oportunidades?.map(item => item.id) || []} />
    {uncertain ? <button className="button" onClick={async () => { const result = await query.refetch(); if (result.isSuccess) { setUncertain(false); action.reset(); } }}><RotateCcw size={16} />Verificar avaliação antes de repetir</button> : null}
  </section>;
}

function OpportunityArchive({ leadId, displayedIds, selectedId }: { leadId: string; displayedIds: number[]; selectedId: number | null }) {
  const [open, setOpen] = useState(selectedId !== null);
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<number | null>(selectedId);
  const query = useHistoricalOpportunities(leadId, page, open);
  return <div><button className="button" onClick={() => setOpen(!open)} aria-expanded={open}>Histórico de oportunidades</button>
    {open ? <>{query.isPending ? <Loading /> : query.error ? <ErrorState error={query.error} retry={() => void query.refetch()} /> : <>
      <label>Avaliação anterior<select value={selected ?? ''} onChange={e => setSelected(e.target.value ? Number(e.target.value) : null)}><option value="">Selecionar oportunidade anterior</option>{selected && !query.data.items.some(item => item.id === selected && !displayedIds.includes(item.id)) ? <option value={selected}>Oportunidade #{selected} · selecionada no catálogo</option> : null}{query.data.items.filter(item => !displayedIds.includes(item.id)).map(item => <option key={item.id} value={item.id}>Oportunidade #{item.id} · {item.tipo} · assessment #{item.assessment_id} · {item.criado_em} · {item.atual ? 'sinais compatíveis' : 'histórica'}</option>)}</select></label>
      <div className="note-actions"><button className="button" disabled={query.data.pagina <= 1} onClick={() => { setPage(query.data.pagina - 1); setSelected(null); }}>Anterior</button><span>Página {query.data.pagina} de {query.data.paginas} · {query.data.total}</span><button className="button" disabled={query.data.pagina >= query.data.paginas} onClick={() => { setPage(query.data.pagina + 1); setSelected(null); }}>Próxima</button></div>
    </>}{selected && !displayedIds.includes(selected) ? <OpportunityQualification key={selected} id={selected} leadId={leadId} /> : null}</> : null}
  </div>;
}

export function OpportunityText({ leadId, id, verifying }: { leadId: string; id: number; verifying: boolean }) {
  const query = useOpportunityApproach(id);
  const action = useOpportunityAction(leadId, id);
  const [message, setMessage] = useState('');
  const [uncertain, setUncertain] = useState(false);
  async function copy(text: string) {
    try { await navigator.clipboard.writeText(text); setMessage('Texto da oportunidade copiado.'); }
    catch { setMessage('Não foi possível copiar. Selecione o texto manualmente.'); }
  }
  if (query.isPending) return <Loading />;
  if (query.error) return <ErrorState error={query.error} retry={() => void query.refetch()} />;
  const data = query.data;
  const permitted = ['ausente', 'cache_invalido', 'gerada', 'cache_valido'].includes(data.estado);
  return <div><h3>Abordagem desta oportunidade</h3>
    {data.abordagem && !action.isPending && !query.isFetching && !verifying ? <>
      <p>{data.abordagem.justificativa}</p>
      <ApproachDraft key={JSON.stringify([id, data.abordagem, data.whatsapp_url])} original={data.abordagem.mensagem_whatsapp} whatsappUrl={data.whatsapp_url || null} copy={copy} onEdit={() => setMessage('')} />
      {data.abordagem.mensagem_email ? <><p>{data.abordagem.mensagem_email}</p><button className="button" onClick={() => void copy(data.abordagem!.mensagem_email!)}><Copy size={16} />Copiar e-mail da oportunidade</button></> : null}
    </> : <p>{data.estado === 'bloqueada' ? 'Contato bloqueado por opt-out.' : data.estado === 'obsoleta' ? 'Oportunidade obsoleta.' : data.estado === 'insuficiente' ? 'Evidência insuficiente para abordagem.' : 'Nenhuma abordagem válida desta oportunidade.'}</p>}
    {permitted ? <button className="button" disabled={action.isPending || query.isFetching || verifying || uncertain} onClick={() => action.mutate(undefined, { onError: (error) => setUncertain(!(error instanceof ApiError) || error.status === 0 || error.status >= 500) })}><FileText size={16} />{action.isPending ? 'Obtendo abordagem...' : 'Obter abordagem da oportunidade'}</button> : null}
    {action.error ? <p role="alert">{action.error.message}</p> : null}
    {uncertain ? <button className="button" onClick={async () => { const result = await query.refetch(); if (result.isSuccess) { setUncertain(false); action.reset(); } }}><RotateCcw size={16} />Verificar abordagem da oportunidade</button> : null}
    {message ? <p role="status">{message}</p> : null}
  </div>;
}
