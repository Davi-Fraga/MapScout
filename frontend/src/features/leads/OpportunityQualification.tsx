import { useId, useRef, useState } from 'react';
import { Check, Pencil, Ban, ChevronLeft, ChevronRight, RotateCcw } from 'lucide-react';
import { useIsMutating, useQueryClient } from '@tanstack/react-query';
import { api, ApiError } from '../../api/client';
import { ErrorState, Loading } from '../../components/Feedback';
import { useSession, type Session } from '../../queries';
import { useSaveHistory, useTracking, type HistoryKind, type HistoryRecord, type Tracking, type ReviewRequest, type EventRequest } from '../../queries/opportunity-history';
import { readPending, removePending, savePending, type PendingAction } from '../../queries/opportunity-pending';
import { OpportunityQuality } from './OpportunityQuality';
import { canReview, restrictedReview } from '../../review-mode';

const decisions = { confirmada: 'Confirmada', descartada: 'Descartada', insuficiente: 'Insuficiente' };
const events = { contato_realizado: 'Contato realizado', resposta_recebida: 'Resposta recebida', conversa_comercial: 'Conversa comercial realizada', proposta_apresentada: 'Proposta apresentada', negocio_fechado: 'Negócio fechado (aceite declarado)', oportunidade_perdida: 'Oportunidade perdida' };
const channels = { whatsapp: 'WhatsApp', email: 'E-mail', telefone: 'Telefone', presencial: 'Presencial', videoconferencia: 'Videoconferência', outro: 'Outro' };
function recordedAt(value: string) {
  const utc = /(?:Z|[+-]\d\d:\d\d)$/.test(value) ? value : `${value}Z`;
  return `${new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short', timeStyle: 'short', timeZone: 'UTC' }).format(new Date(utc))} UTC`;
}

export function OpportunityQualification({ id, leadId }: { id: number; leadId?: string }) {
  const session = useSession();
  const user = session.data?.usuario || '';
  return <QualificationSession key={`${user}:${id}`} id={id} user={user} leadId={leadId} />;
}

function QualificationSession({ id, user, leadId }: { id: number; user: string; leadId?: string }) {
  const client = useQueryClient();
  const saving = useIsMutating({ mutationKey: ['opportunity-save-history', id] });
  const [reviewPage, setReviewPage] = useState(1);
  const [eventPage, setEventPage] = useState(1);
  const query = useTracking(id, reviewPage, eventPage);
  const [pending, setPending] = useState<PendingAction | null>(() => {
    const value = readPending(user, id);
    return canReview() && (!restrictedReview() || value?.tipo === 'revisoes') ? value : null;
  });
  const [checking, setChecking] = useState(false);
  const [message, setMessage] = useState('');
  const [formEpoch, setFormEpoch] = useState(0);
  const [selected, setSelected] = useState<{ kind: HistoryKind; row: HistoryRecord; operation: 'corrigir' | 'anular' } | null>(null);
  if (query.isPending) return <Loading />;
  if (query.error) return <ErrorState error={query.error} retry={() => void query.refetch()} />;
  const data = query.data;
  if (leadId && data.place_id !== leadId) return <p role="alert">Oportunidade fora do contexto deste lead.</p>;
  async function reconcile() {
    if (!pending || saving) return;
    const session = client.getQueryData<Session>(['sessao']);
    setChecking(true); setMessage('');
    try {
      const result = await api<Tracking>(`/oportunidades/${id}/acompanhamento?request_id=${encodeURIComponent(pending.request_id)}`);
      if (result?.opportunity_id !== id || (result.reconciliado && (result.reconciliado.request_id !== pending.request_id || result.reconciliado.autor !== user))) throw new Error('Recibo incompatível. A pendência foi preservada.');
      if (client.getQueryData<Session>(['sessao']) !== session) return;
      removePending(user, id); setPending(null);
      if (result.reconciliado) { setSelected(null); setFormEpoch(value => value + 1); }
      setMessage(result.reconciliado ? 'Registro confirmado no servidor.' : 'UUID não encontrada nesta consulta. Nenhum reenvio automático; revise e confirme. Após refresh, o texto anterior não é recuperado.');
      await client.invalidateQueries({ queryKey: ['opportunity-history', id], refetchType: 'all' });
      if (result.reconciliado) await client.invalidateQueries({ queryKey: ['opportunity-discovery'], refetchType: 'all' });
    } catch (error) { setMessage(error instanceof Error ? error.message : 'Falha ao consultar recibo.'); }
    finally { setChecking(false); }
  }
  return <div className="opportunity-tracking"><h3>Qualificação humana</h3>
    <OpportunityQuality quality={data.qualidade} />
    {data.snapshot ? <details><summary>Evidências originais · assessment #{data.assessment_id}</summary><p>{data.snapshot.motivo}</p><dl className="audit-grid">{data.snapshot.evidencias.map(item => <div className="audit-field" key={item.campo}><dt>{item.campo} · {item.origem}</dt><dd>{item.valor === null ? 'Desconhecido' : String(item.valor)}</dd></div>)}</dl><ul>{data.snapshot.limitacoes?.map(item => <li key={item}>{item}</li>)}</ul></details> : <p role="alert">Snapshot incompatível. Histórico original preservado.</p>}
    <p><strong>{data.qualificacao?.decisao ? decisions[data.qualificacao.decisao] : data.revisoes.total ? 'Sem decisão humana atual' : 'Não avaliada humanamente'}</strong>{!data.atual ? data.snapshot && 'origem' in data.snapshot ? ' · Contexto do relato histórico' : ' · Contexto técnico obsoleto' : ''}</p>
    {data.qualificacao ? <p className="note-text">{data.qualificacao.observacao} · {data.qualificacao.autor} · {recordedAt(data.qualificacao.registrado_em)}</p> : null}
    <p className="muted">Decisão humana não comprova necessidade financeira nem venda. Eventos abaixo são declarações manuais, não comprovantes de envio, pagamento ou receita.</p>
    {pending ? <div role="alert"><p>Há uma ação pendente de confirmação. Consulte o servidor antes de uma nova tentativa.</p><button className="button" disabled={checking || saving > 0} onClick={() => void reconcile()}><RotateCcw size={16} />{checking ? 'Consultando recibo...' : 'Consultar ação pendente'}</button></div> : null}
    {message ? <p role="status">{message}</p> : null}
    {canReview() ? selected ? <HistoryForm key={`${data.contexto}:${selected.kind}:${selected.row.id}:${selected.operation}:${formEpoch}`} id={id} user={user} data={data} kind={selected.kind} selected={selected} blocked={!!pending || query.isFetching} onPending={setPending} onDone={() => setSelected(null)} /> : <>
      {data.atual ? <HistoryForm key={`review:${data.contexto}:${formEpoch}`} id={id} user={user} data={data} kind="revisoes" blocked={!!pending || query.isFetching} onPending={setPending} /> : <p>{data.snapshot && 'origem' in data.snapshot ? 'Nova qualificação exige avaliação da revisão vigente do relato.' : 'Nova qualificação exige reavaliação técnica atual.'} O histórico permanece consultável.</p>}
      {!restrictedReview() ? <><h3>Resultados comerciais</h3><HistoryForm key={`event:${data.contexto}:${formEpoch}`} id={id} user={user} data={data} kind="eventos" blocked={!!pending || query.isFetching} onPending={setPending} /></> : null}
    </> : null}
    {selected ? <button className="button" disabled={!!pending} onClick={() => setSelected(null)}>Cancelar correção/anulação</button> : null}
    {(['revisoes', 'eventos'] as const).map(kind => {
      const page = data[kind];
      return <div key={kind}><h4>{kind === 'revisoes' ? 'Histórico de decisões' : 'Histórico de resultados'} · {page.total}</h4>
        {!page.total ? <p>Nenhum registro.</p> : <ol className="note-history">{page.items.map(row => <li key={row.id}>
          <p><strong>#{row.id} · {row.operacao === 'anular' ? 'Anulação' : row.decisao ? decisions[row.decisao] : row.tipo ? events[row.tipo] : ''}</strong>{row.canal ? ` · ${channels[row.canal]}` : ''} · {row.autor} · {recordedAt(row.registrado_em)}</p>
          <p className="note-text">{row.observacao}</p>{row.motivo ? <p className="note-text">Motivo: {row.motivo}</p> : null}
          <p className="muted">Raiz #{row.raiz_id}{row.alvo_id ? ` · substitui #${row.alvo_id}` : ''} · {row.vigente ? 'Versão vigente da cadeia' : 'Substituído/anulado'}{row.historico ? ' · Qualificação/contexto histórico' : ''} · Assessment #{row.assessment_id}</p>
          {row.vigente && canReview() && (!restrictedReview() || kind === 'revisoes') ? <div className="note-actions"><button className="button" disabled={!!pending} onClick={() => setSelected({ kind, row, operation: 'corrigir' })}><Pencil size={14} />Corrigir #{row.id}</button><button className="button" disabled={!!pending} onClick={() => setSelected({ kind, row, operation: 'anular' })}><Ban size={14} />Anular #{row.id}</button></div> : null}
        </li>)}</ol>}
        <div className="note-actions"><button className="button" aria-label={`Página anterior de ${kind}`} disabled={page.pagina <= 1 || query.isFetching} onClick={() => kind === 'revisoes' ? setReviewPage(page.pagina - 1) : setEventPage(page.pagina - 1)}><ChevronLeft size={16} /></button><span>Página {page.pagina} de {page.paginas}</span><button className="button" aria-label={`Próxima página de ${kind}`} disabled={page.pagina >= page.paginas || query.isFetching} onClick={() => kind === 'revisoes' ? setReviewPage(page.pagina + 1) : setEventPage(page.pagina + 1)}><ChevronRight size={16} /></button></div>
      </div>;
    })}
  </div>;
}

function HistoryForm({ id, user, data, kind, selected, blocked, onPending, onDone }: {
  id: number; user: string; data: Tracking; kind: HistoryKind; blocked: boolean;
  selected?: { row: HistoryRecord; operation: 'corrigir' | 'anular' };
  onPending: (value: PendingAction | null) => void; onDone?: () => void;
}) {
  const uid = useId();
  const client = useQueryClient();
  const mutation = useSaveHistory(id);
  const [decision, setDecision] = useState<NonNullable<ReviewRequest['decisao']>>(selected?.row.decisao || 'insuficiente');
  const [type, setType] = useState<NonNullable<EventRequest['tipo']>>(selected?.row.tipo || 'contato_realizado');
  const [channel, setChannel] = useState<NonNullable<EventRequest['canal']> | ''>(selected?.row.canal || '');
  const [text, setText] = useState(selected?.row.observacao || '');
  const [reason, setReason] = useState('');
  const [confirmed, setConfirmed] = useState(false);
  const [historical, setHistorical] = useState(false);
  const [storageError, setStorageError] = useState('');
  const lastAttempt = useRef<{ signature: string; request_id: string } | null>(null);
  const annul = selected?.operation === 'anular';
  const old = !data.atual || !!selected?.row.historico || (!!selected && selected.row.contexto !== data.contexto);
  const label = selected ? annul ? 'Confirmar anulação' : 'Confirmar correção' : kind === 'revisoes' ? 'Registrar decisão humana' : 'Registrar evento comercial';
  const valid = (annul || text.trim().length >= 3) && (!selected || reason.trim().length >= 3) && confirmed && (!old || historical);
  return <form className="note-form" aria-label={label} onSubmit={event => {
    event.preventDefault();
    if (!valid || blocked || mutation.isPending) return;
    const session = client.getQueryData<Session>(['sessao']);
    const common = { confirmar: true as const, contexto: data.contexto, confirmar_historico: historical,
      operacao: selected?.operation || 'registrar' as const,
      ...(selected ? { alvo_id: selected.row.id, motivo: reason } : {}), ...(annul ? {} : { observacao: text }) };
    const intent = kind === 'revisoes' ? { ...common, ...(annul ? {} : { decisao: decision }) } : { ...common, ...(annul ? {} : { tipo: type, canal: channel || null }) };
    const signature = JSON.stringify(intent);
    // Retain a key only for this exact in-memory intent after reconciliation.
    const request_id = lastAttempt.current?.signature === signature ? lastAttempt.current.request_id : crypto.randomUUID();
    const pending: PendingAction = { request_id, opportunity_id: id, tipo: kind };
    const payload: ReviewRequest | EventRequest = { ...intent, request_id };
    try { savePending(user, pending); setStorageError(''); } catch { setStorageError('Armazenamento de pendência indisponível. Nenhuma ação enviada.'); return; }
    onPending(pending);
    lastAttempt.current = { signature, request_id };
    mutation.mutate({ kind, data: payload }, {
      onSuccess: () => {
        if (client.getQueryData<Session>(['sessao']) !== session) return;
        lastAttempt.current = null;
        removePending(user, id); onPending(null); setText(''); setReason(''); setConfirmed(false); setHistorical(false); onDone?.();
      },
      onError: error => {
        if (client.getQueryData<Session>(['sessao']) !== session) return;
        if (error instanceof ApiError && [403, 404, 409, 422].includes(error.status)) {
          lastAttempt.current = null;
          removePending(user, id); onPending(null);
          void client.invalidateQueries({ queryKey: ['opportunity-history', id], refetchType: 'all' });
        }
      },
    });
  }}>
    <fieldset disabled={blocked || mutation.isPending}><legend>{label}{selected ? ` · #${selected.row.id}` : ''}</legend>
      {!annul ? <>
        {kind === 'revisoes' ? <label>Decisão<select value={decision} onChange={e => setDecision(e.target.value as typeof decision)}>{Object.entries(decisions).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label> : <>
          <label>Evento<select value={type} onChange={e => setType(e.target.value as typeof type)}>{Object.entries(events).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
          <label>Canal<select value={channel} required={!['negocio_fechado', 'oportunidade_perdida'].includes(type)} onChange={e => setChannel(e.target.value as typeof channel)}><option value="">Selecionar</option>{Object.entries(channels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
        </>}
        <label htmlFor={`${uid}-text`}>Observação obrigatória</label><textarea id={`${uid}-text`} value={text} maxLength={2000} minLength={3} required rows={2} onChange={e => setText(e.target.value)} />
      </> : null}
      {selected ? <><label htmlFor={`${uid}-reason`}>Motivo da {annul ? 'anulação' : 'correção'}</label><textarea id={`${uid}-reason`} required minLength={3} maxLength={2000} rows={2} value={reason} onChange={e => setReason(e.target.value)} /></> : null}
      {old ? <label><input type="checkbox" checked={historical} onChange={e => setHistorical(e.target.checked)} />Confirmo atribuição ao assessment histórico #{data.assessment_id}</label> : null}
      <label><input type="checkbox" checked={confirmed} onChange={e => setConfirmed(e.target.checked)} />Confirmo esta declaração manual{annul ? ' e sua anulação auditável' : ''}</label>
      <button className="button" type="submit" disabled={!valid || mutation.isPending}><Check size={16} />{mutation.isPending ? 'Salvando...' : label}</button>
    </fieldset>
    {mutation.isSuccess ? <p role="status">Registro salvo no servidor.</p> : null}
    {mutation.error ? <p role="alert">{mutation.error.message}</p> : null}
    {storageError ? <p role="alert">{storageError}</p> : null}
  </form>;
}
