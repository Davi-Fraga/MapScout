import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Ban, Check, ChevronLeft, ChevronRight, Pencil, Plus, RotateCcw, Search } from 'lucide-react';
import { api, ApiError } from '../../api/client';
import { ErrorState, Loading } from '../../components/Feedback';
import { useSession, type Session } from '../../queries';
import { clearProcessPending, readProcessPending, saveProcessPending, useProcess, useProcessAssessment, useProcesses, useProcessMutation, type ProcessContent, type ProcessPending, type ProcessRecord, type ProcessRequest } from '../../queries/process-evidence';
import type { components } from '../../types/api';
import { OpportunityQualification } from './OpportunityQualification';
import { OpportunityText } from './OpportunitiesSection';
import { restrictedReview } from '../../review-mode';

const services = { sistema_personalizado: 'Sistema personalizado', automacao_processo: 'Automação de processo', integracao_sistemas: 'Integração entre sistemas', manutencao_evolucao: 'Manutenção/evolução de sistema existente' };
const channels = { telefone: 'Telefone', email: 'E-mail', whatsapp: 'WhatsApp', presencial: 'Presencial', videoconferencia: 'Videoconferência', outro: 'Outro' };
const assessmentStates = { atual: 'Avaliação do relato atual', nunca_avaliado: 'Relato ainda não avaliado', obsoleta: 'Avaliação histórica', incompativel: 'Avaliação incompatível' };
function time(value: string) { return `${value} UTC`; }

export function ProcessEvidenceSection({ lead, selectedRoot = null, selectedOpportunity = null }: { lead: string; selectedRoot?: number | null; selectedOpportunity?: number | null }) {
  const session = useSession();
  return <ProcessSession key={`${session.data?.usuario || ''}:${lead}`} lead={lead} user={session.data?.usuario || ''} selectedRoot={selectedRoot} selectedOpportunity={selectedOpportunity} />;
}

function ProcessSession({ lead, user, selectedRoot, selectedOpportunity }: { lead: string; user: string; selectedRoot: number | null; selectedOpportunity: number | null }) {
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<number | null>(null);
  const [creating, setCreating] = useState(false);
  const [pending, setPending] = useState<ProcessPending | null>(() => restrictedReview() ? null : readProcessPending(user, lead));
  const [message, setMessage] = useState('');
  const [storageError, setStorageError] = useState('');
  const [checking, setChecking] = useState(false);
  const client = useQueryClient();
  const mutation = useProcessMutation(lead);
  const list = useProcesses(lead, page);
  const chosen = selected ?? selectedRoot;
  function clear() { try { clearProcessPending(user, lead); } catch { /* Server receipt remains authoritative. */ } setPending(null); }
  async function reconcile(resolve = false) {
    if (!pending || mutation.isPending || checking) return;
    setChecking(true);
    const identity = client.getQueryData<Session>(['sessao']);
    const path = `/leads/${encodeURIComponent(lead)}/relatos/recibos/${pending.request_id}`;
    try {
      const result = resolve ? await api<ProcessRecord>(`${path}/resolver-pendencia`, { method: 'POST', body: JSON.stringify({ confirmar: true }) }) : await api<ProcessRecord>(path);
      if (client.getQueryData<Session>(['sessao']) !== identity) return;
      if (result.request_id !== pending.request_id || result.autor !== user || result.place_id !== lead) throw new Error('Recibo incompatível.');
      clear(); setCreating(false); setSelected(result.raiz_id); setMessage(result.operacao === 'nao_admitido' ? 'UUID encerrada antes da admissão. Nenhum relato criado.' : 'Registro confirmado no servidor.');
      for (const key of ['process-evidence', 'process-evidence-root', 'process-evidence-history', 'process-assessment', 'opportunity-discovery', 'opportunity-history', 'opportunity-approach']) await client.invalidateQueries({ queryKey: [key], refetchType: 'all' });
    } catch (error) { setMessage(error instanceof ApiError && error.status === 404 ? 'Recibo ainda ausente. Isso não cancela o POST. Consulte novamente ou encerre a UUID explicitamente.' : error instanceof Error ? error.message : 'Falha ao consultar recibo.'); } finally { setChecking(false); }
  }
  function save(data: ProcessRequest, root: number | null) {
    const identity = client.getQueryData<Session>(['sessao']);
    const value: ProcessPending = { request_id: data.request_id, place_id: lead, raiz_id: root, tipo: 'relato' };
    try { saveProcessPending(user, value); setStorageError(''); } catch { setStorageError('Armazenamento de pendência indisponível. Nenhuma ação enviada.'); return; }
    setPending(value); setMessage('');
    mutation.mutate({ path: root ? `/relatos/${root}/revisoes` : `/leads/${encodeURIComponent(lead)}/relatos`, data }, {
      onSuccess: result => {
        if (client.getQueryData<Session>(['sessao']) !== identity) return;
        if (!('request_id' in result) || result.request_id !== data.request_id || result.place_id !== lead || result.autor !== user) { setMessage('Resposta incompleta; consulte o recibo.'); return; }
        clear(); setCreating(false); setSelected(result.raiz_id); setMessage('Relato salvo no servidor. Avaliação não executada automaticamente.');
      },
      onError: error => {
        if (client.getQueryData<Session>(['sessao']) !== identity) return;
        if (error instanceof ApiError && [403, 404, 409, 422].includes(error.status)) clear();
      },
    });
  }
  return <section className="audit-section process-evidence-section"><h2>Relatos de processos</h2>
    <p className="muted">Declarações registradas pelo operador, não verificadas automaticamente. Não inclua credenciais, dados pessoais desnecessários ou conversas completas.</p>
    {pending ? <div role="alert"><p>Ação pendente de confirmação. Nenhum reenvio automático.</p><div className="note-actions"><button className="button" disabled={mutation.isPending} onClick={() => void reconcile()}><RotateCcw size={16} />Consultar recibo do relato</button><button className="button" disabled={mutation.isPending} onClick={() => { if (window.confirm('Encerrar esta UUID somente se não admitida? Um relato já salvo não será cancelado.')) void reconcile(true); }}><Ban size={16} />Encerrar UUID não admitida</button></div></div> : null}
    {message ? <p role="status">{message}</p> : null}{storageError ? <p role="alert">{storageError}</p> : null}{mutation.error ? <p role="alert">{mutation.error.message}</p> : null}
    {list.isPending ? <Loading /> : list.error ? <ErrorState error={list.error} retry={() => void list.refetch()} /> : <>
      {!list.data.items.length ? <p>Nenhum relato registrado.</p> : <ul className="note-history">{list.data.items.map(row => <li key={row.id}><strong>{row.conteudo?.processo || row.conteudo?.necessidade_relatada || 'Relato anulado'}</strong><p className="muted">Necessidade #{row.raiz_id} · revisão #{row.id} · {row.autor} · {time(row.registrado_em)}</p><button className="button" onClick={() => { setSelected(row.raiz_id); setCreating(false); }}>{row.operacao === 'anular' ? 'Consultar histórico do relato' : 'Examinar relato'}</button></li>)}</ul>}
      <div className="note-actions"><button className="button" aria-label="Página anterior de relatos" disabled={list.data.pagina <= 1} onClick={() => setPage(list.data.pagina - 1)}><ChevronLeft size={16} /></button><span>{list.data.total} necessidades · Página {list.data.pagina} de {list.data.paginas}</span><button className="button" aria-label="Próxima página de relatos" disabled={list.data.pagina >= list.data.paginas} onClick={() => setPage(list.data.pagina + 1)}><ChevronRight size={16} /></button></div>
    </>}
    {!restrictedReview() ? <button className="button" disabled={!!pending || mutation.isPending} onClick={() => { setCreating(!creating); setSelected(null); }}><Plus size={16} />Novo relato</button> : null}
    {creating ? <ProcessForm key={`new:${lead}`} blocked={!!pending || mutation.isPending} save={data => save(data, null)} /> : chosen ? <ProcessDetail key={chosen} root={chosen} lead={lead} selectedOpportunity={selectedOpportunity} blocked={!!pending || mutation.isPending} save={data => save(data, chosen)} /> : null}
  </section>;
}

function ProcessDetail({ root, lead, selectedOpportunity, blocked, save }: { root: number; lead: string; selectedOpportunity: number | null; blocked: boolean; save: (data: ProcessRequest) => void }) {
  const query = useProcess(root), assessment = useProcessAssessment(root), action = useProcessMutation(lead);
  const [editing, setEditing] = useState(false);
  const [annulling, setAnnulling] = useState(false);
  const [uncertain, setUncertain] = useState(false);
  if (query.isPending) return <Loading />;
  if (query.error) return <ErrorState error={query.error} retry={() => void query.refetch()} />;
  const row = query.data;
  if (row.place_id !== lead) return <p role="alert">Relato fora desta empresa.</p>;
  return <div><h3>Necessidade #{root}</h3><p>{row.conteudo?.processo || 'Relato anulado'}</p><p className="note-text">{row.conteudo?.necessidade_relatada}</p>
    <p className="muted">{row.conteudo?.canal_fonte || 'Fonte preservada no histórico'} · Data declarada: {row.conteudo?.relatado_em || 'Desconhecida'} · {row.autor} · Registro: {time(row.registrado_em)}</p>
    <ProcessArchive root={root} />
    {!restrictedReview() ? row.vigente ? <div className="note-actions"><button className="button" disabled={blocked} onClick={() => { setEditing(!editing); setAnnulling(false); }}><Pencil size={16} />Corrigir relato</button><button className="button" disabled={blocked} onClick={() => { setAnnulling(!annulling); setEditing(false); }}><Ban size={16} />Anular relato</button></div> : <p>Relato anulado. Registros antigos não foram reativados.</p> : null}
    {(editing || annulling) && row.vigente ? <ProcessForm key={`${row.id}:${annulling}`} row={row} annul={annulling} blocked={blocked || query.isFetching} save={save} /> : null}
    {assessment.isPending ? <Loading /> : assessment.error ? <ErrorState error={assessment.error} retry={() => void assessment.refetch()} /> : <>
      <p><strong>{assessmentStates[assessment.data.estado]}</strong></p>
      {assessment.data.snapshot ? <><p>{assessment.data.snapshot.motivo}</p><dl className="audit-grid">{assessment.data.snapshot.evidencias.map(item => <div className="audit-field" key={item.campo}><dt>{item.campo} · relato declarado</dt><dd>{item.valor === null ? 'Desconhecido' : typeof item.valor === 'boolean' ? item.valor ? 'Sim (true)' : 'Não (false)' : item.valor}</dd></div>)}</dl><ul>{assessment.data.snapshot.limitacoes?.map(item => <li key={item}>{item}</li>)}</ul></> : null}
      {assessment.data.oportunidades?.map(item => <div key={item.id}><h3>{item.servico}</h3>{item.id === selectedOpportunity ? <p className="muted">Oportunidade selecionada no catálogo · #{item.id}</p> : null}<p>{item.fato}</p>{!restrictedReview() && assessment.data.estado === 'atual' ? <OpportunityText key={`${row.id}:${item.id}`} leadId={lead} id={item.id} verifying={query.isFetching || assessment.isFetching} /> : null}<OpportunityQualification id={item.id} leadId={lead} /></div>)}
      {selectedOpportunity && !assessment.data.oportunidades?.some(item => item.id === selectedOpportunity) ? <OpportunityQualification id={selectedOpportunity} leadId={lead} /> : null}
    </>}
    {!restrictedReview() && row.vigente ? <button className="button" disabled={blocked || action.isPending || uncertain || query.isFetching} onClick={() => { if (window.confirm('Avaliar somente esta revisão do relato? Nenhuma abordagem será gerada.')) action.mutate({ path: `/relatos/${root}/avaliar`, data: { revisao_id: row.id, contexto: row.contexto, confirmar: true } }, { onError: error => setUncertain(!(error instanceof ApiError) || error.status >= 500 || error.status === 0) }); }}><Search size={16} />{action.isPending ? 'Avaliando relato...' : 'Avaliar relato explicitamente'}</button> : null}
    {action.error ? <p role="alert">{action.error.message}</p> : null}
    {uncertain ? <button className="button" onClick={async () => { const result = await assessment.refetch(); if (result.isSuccess) { setUncertain(false); action.reset(); } }}><RotateCcw size={16} />Consultar avaliação antes de repetir</button> : null}
  </div>;
}

function ProcessArchive({ root }: { root: number }) {
  const [open, setOpen] = useState(false), [page, setPage] = useState(1);
  const query = useQuery({ queryKey: ['process-evidence-history', root, page], enabled: open, queryFn: ({ signal }) => api<components['schemas']['ProcessPage']>(`/relatos/${root}/historico?pagina=${page}`, { signal }) });
  return <div><button className="button" aria-expanded={open} onClick={() => setOpen(!open)}>Histórico do relato</button>{open ? query.isPending ? <Loading /> : query.error ? <ErrorState error={query.error} retry={() => void query.refetch()} /> : <><ol className="note-history">{query.data.items.map(row => <li key={row.id}><p>#{row.id} · {row.operacao} · {row.autor} · {time(row.registrado_em)}</p><p className="note-text">{row.conteudo?.processo} {row.conteudo?.necessidade_relatada}</p>{row.conteudo ? <details><summary>Conteúdo original e proveniência</summary><dl className="audit-grid">{Object.entries(row.conteudo).map(([key, value]) => <div className="audit-field" key={key}><dt>{key}</dt><dd>{value === null ? 'Desconhecido' : typeof value === 'object' ? JSON.stringify(value) : String(value)}</dd></div>)}</dl></details> : null}<p>{row.motivo}</p><p className="muted">{row.vigente ? 'Ponta vigente' : 'Histórico/anulado'}</p></li>)}</ol><div className="note-actions"><button className="button" disabled={query.data.pagina <= 1} onClick={() => setPage(query.data.pagina - 1)}>Anterior</button><span>{query.data.pagina} / {query.data.paginas}</span><button className="button" disabled={query.data.pagina >= query.data.paginas} onClick={() => setPage(query.data.pagina + 1)}>Próxima</button></div></> : null}</div>;
}

function ProcessForm({ row, annul = false, blocked, save }: { row?: ProcessRecord; annul?: boolean; blocked: boolean; save: (data: ProcessRequest) => void }) {
  const [service, setService] = useState<NonNullable<ProcessContent['servico_candidato']> | ''>(row?.conteudo?.servico_candidato || '');
  const [confirmed, setConfirmed] = useState(false);
  const c = row?.conteudo;
  const text = (name: keyof ProcessContent, label: string, max: number, area = false) => <label>{label}{area ? <textarea name={name} maxLength={max} rows={2} defaultValue={typeof c?.[name] === 'string' ? String(c[name]) : ''} /> : <input name={name} maxLength={max} defaultValue={typeof c?.[name] === 'string' ? String(c[name]) : ''} />}</label>;
  const flag = (name: 'tarefa_repetitiva' | 'intervencao_manual' | 'demanda_recorrente', label: string) => <label>{label}<select name={name} defaultValue={c?.[name] === null || c?.[name] === undefined ? '' : String(c[name])}><option value="">Desconhecido</option><option value="true">Sim, declarado</option><option value="false">Não, declarado</option></select></label>;
  return <form className="note-form process-form" aria-label={annul ? 'Anular relato' : row ? 'Corrigir relato' : 'Registrar relato'} onSubmit={event => {
    event.preventDefault(); if (!confirmed || blocked) return;
    const fields = new FormData(event.currentTarget);
    const data: ProcessRequest = { request_id: crypto.randomUUID(), confirmar_declaracao: true, operacao: annul ? 'anular' : row ? 'corrigir' : 'registrar' };
    if (row) { data.alvo_id = row.id; data.contexto = row.contexto; data.motivo = String(fields.get('motivo') || ''); }
    if (!annul) {
      const content: ProcessContent = { schema_version: 1, origem: 'relato_empresa', canal_fonte: String(fields.get('canal_fonte')) as ProcessContent['canal_fonte'], servico_candidato: service || null };
      for (const name of ['processo', 'necessidade_relatada', 'proxima_verificacao', 'ferramenta_origem', 'ferramenta_destino', 'transferencia_ou_retrabalho', 'sistema_existente', 'demanda_relatada', 'contradicao_identificada'] as const) { const value = fields.get(name); if (typeof value === 'string' && value.trim()) content[name] = value.trim(); }
      const date = fields.get('relatado_em'); content.relatado_em = typeof date === 'string' && date ? date : null;
      const tools = fields.get('ferramentas'); content.ferramentas = fields.get('ferramentas_conhecidas') === 'on' ? String(tools || '').split('\n').map(s => s.trim()).filter(Boolean) : null;
      content.desconhecidos = fields.getAll('desconhecidos') as NonNullable<ProcessContent['desconhecidos']>;
      for (const name of ['tarefa_repetitiva', 'intervencao_manual', 'demanda_recorrente'] as const) { const value = fields.get(name); if (value !== null) content[name] = value === '' ? null : value === 'true'; }
      data.conteudo = content;
    }
    save(data);
  }}><fieldset disabled={blocked}><legend>{annul ? 'Anular relato' : row ? 'Corrigir relato' : 'Registrar relato'}</legend>
    {!annul ? <>
      {text('processo', 'Processo ou atividade relatada', 600, true)}{text('necessidade_relatada', 'Necessidade relatada', 1000, true)}
      <label>Serviço candidato<select value={service} onChange={e => setService(e.target.value as typeof service)}><option value="">Ainda desconhecido</option>{Object.entries(services).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
      <div className="audit-grid"><label>Canal do relato<select name="canal_fonte" defaultValue={c?.canal_fonte || 'telefone'}>{Object.entries(channels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label><label>Data declarada, se conhecida<input name="relatado_em" type="date" defaultValue={c?.relatado_em || ''} /></label></div>
      {service === 'automacao_processo' ? <div className="audit-grid">{flag('tarefa_repetitiva', 'Tarefa repetitiva relatada')}{flag('intervencao_manual', 'Intervenção manual relatada')}</div> : null}
      {service === 'integracao_sistemas' ? <>{text('ferramenta_origem', 'Ferramenta/instância de origem', 120)}{text('ferramenta_destino', 'Ferramenta/instância de destino', 120)}{text('transferencia_ou_retrabalho', 'Transferência ou retrabalho relatado', 600, true)}</> : null}
      {service === 'manutencao_evolucao' ? <>{text('sistema_existente', 'Sistema existente relatado', 200)}{text('demanda_relatada', 'Demanda sobre o sistema', 600, true)}{flag('demanda_recorrente', 'Recorrência declarada')}</> : null}
      <details><summary>Ferramentas, lacunas e próxima verificação</summary><label><input type="checkbox" name="ferramentas_conhecidas" defaultChecked={c?.ferramentas !== null && c?.ferramentas !== undefined} />Ferramentas conhecidas no relato</label><label>Ferramentas, uma por linha<textarea name="ferramentas" maxLength={604} rows={2} defaultValue={c?.ferramentas?.join('\n') || ''} /></label><div className="process-unknowns">{(['escopo', 'frequencia', 'ferramentas', 'viabilidade', 'interesse'] as const).map(value => <label key={value}><input name="desconhecidos" type="checkbox" value={value} defaultChecked={c?.desconhecidos?.includes(value)} />{value} desconhecido</label>)}</div>{text('proxima_verificacao', 'Próxima verificação necessária', 600, true)}{text('contradicao_identificada', 'Contradição conhecida, se houver', 600, true)}</details>
    </> : <p>A anulação preserva o texto histórico e não apaga dados sensíveis.</p>}
    {row ? <label>Motivo obrigatório<textarea name="motivo" minLength={3} maxLength={2000} required rows={2} /></label> : null}
    <label><input type="checkbox" checked={confirmed} onChange={e => setConfirmed(e.target.checked)} />Confirmo esta declaração manual{annul ? ' e sua anulação auditável' : ', não inferida automaticamente'}</label>
    <button className="button" type="submit" disabled={!confirmed}><Check size={16} />{annul ? 'Confirmar anulação do relato' : 'Salvar relato'}</button>
  </fieldset></form>;
}
