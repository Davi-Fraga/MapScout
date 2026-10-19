import { useState } from 'react';
import { useIsFetching, useQueryClient } from '@tanstack/react-query';
import { Link, useNavigate } from 'react-router';
import { ListChecks, Sparkles } from 'lucide-react';
import type { Lead, Session } from '../../queries';
import { useSession } from '../../queries';
import { ApiError } from '../../api/client';
import { LeadTable } from '../../components/LeadTable';
import { ConfirmDialog } from '../../components/ConfirmDialog';
import { ErrorState, Loading } from '../../components/Feedback';
import { pendingBatch, storeBatch, useBatchAction, useCoverage } from '../../queries/opportunity-batch';

export function LeadSelection({ leads, filters, context }: { leads: Lead[]; filters: string; context: string }) {
  const user = useSession().data?.usuario || '';
  return <Selection key={user} leads={leads} filters={filters} context={context} user={user} />;
}
function Selection({ leads, filters, context, user }: { leads: Lead[]; filters: string; context: string; user: string }) {
  const client = useQueryClient();
  const [ids, setIds] = useState<string[]>([]);
  const [open, setOpen] = useState(false);
  const [pending, setPending] = useState(() => pendingBatch(user));
  const [storageError, setStorageError] = useState(false);
  const navigate = useNavigate();
  const all = useCoverage(filters);
  const selectedParams = new URLSearchParams(); ids.slice().sort().forEach((id) => selectedParams.append('place_ids', id));
  const preview = useCoverage(selectedParams.toString(), !!ids.length);
  const mutation = useBatchAction();
  const listFetching = useIsFetching({ queryKey: ['leads'] });
  const busy = mutation.isPending || !!pending || listFetching > 0;
  const change = (id: string) => setIds((old) => old.includes(id) ? old.filter((i) => i !== id) : old.length < 100 ? [...old, id] : old);
  function start() {
    const data = preview.data;
    if (!data?.hash_previa || !data.executavel || preview.isFetching || busy) return;
    const id = crypto.randomUUID();
    try { storeBatch(user, id); } catch { setStorageError(true); return; }
    setPending(id);
    mutation.mutate({ request_id: id, confirmar: true, place_ids: ids, hash_previa: data.hash_previa, rules_version: data.rules_version }, {
      onSuccess: () => { if (client.getQueryData<Session | null>(['sessao'])?.usuario !== user) return; storeBatch(user, null); setOpen(false); navigate(`/operacoes?lote=${id}&retorno=${encodeURIComponent(`/leads${context ? `?${context}` : ''}`)}`); },
      onError: (error) => { setOpen(false); if (error instanceof ApiError && [401, 403, 409, 422].includes(error.status)) { storeBatch(user, null); setPending(null); void preview.refetch(); } },
    });
  }
  return <><section className="operation-quota" aria-label="Avaliacao local"><div className="section-heading"><h2>Avaliacao local</h2><span>{ids.length} / 100 selecionadas</span></div>
    {all.isPending ? <Loading /> : all.error ? <ErrorState error={all.error} retry={() => void all.refetch()} /> : all.data ? <><p>{all.data.total} empresas nos filtros · {all.data.contagens.atual} atuais · {all.data.contagens.nunca_avaliado} nunca avaliadas · {all.data.contagens.obsoleta} obsoletas · {all.data.contagens.incompativel} incompativeis · {all.data.contagens.bloqueados} bloqueadas</p><p>{all.data.contagens.com_oportunidades} com oportunidades · {all.data.contagens.sem_tipo_detectado} sem tipo detectado · {all.data.contagens.inconclusivos} inconclusivas</p></> : null}
    <p>Sem tipo detectado nao significa ausencia de oportunidade comercial. Mudar filtros limpa a selecao.</p>
    <div className="list-actions"><button className="button" disabled={busy || !leads.length || new Set([...ids, ...leads.map((l) => l.place_id)]).size > 100} onClick={() => setIds((old) => [...new Set([...old, ...leads.map((l) => l.place_id)])])}><ListChecks size={16} />Selecionar pagina</button>
      <button className="button" disabled={busy || !all.data?.executavel || all.isFetching} onClick={() => setIds(all.data!.items.map((i) => i.place_id))}>Selecionar todos os filtrados</button>
      <button className="button" disabled={busy || !ids.length} onClick={() => setIds([])}>Limpar selecao</button>
      <button className="button primary" disabled={busy || !ids.length} onClick={() => { setOpen(true); void preview.refetch(); }}><Sparkles size={16} />Avaliar selecionadas</button></div>
    {all.data && all.data.total > 100 ? <p>Mais de 100 resultados: refine os filtros ou selecione manualmente.</p> : null}
    {pending && !mutation.isPending ? <Link to={`/operacoes?lote=${pending}&retorno=${encodeURIComponent(`/leads${context ? `?${context}` : ''}`)}`}>Consultar recibo antes de nova tentativa</Link> : null}
    {storageError ? <p role="alert">Armazenamento de pendencia indisponivel. Nenhum pedido enviado.</p> : null}
    {mutation.error ? <p role="alert">{mutation.error.message}</p> : null}
  </section><LeadTable leads={leads} selection={{ ids, change, disabled: busy, full: ids.length >= 100 }} />
    <ConfirmDialog open={open} title="Confirmar avaliacao local" pending={mutation.isPending} disabled={!preview.data?.executavel || preview.isFetching || !!pending} danger={false} confirmIcon={<Sparkles size={16} />} confirmLabel="Confirmar avaliacao" cancelLabel="Fechar previa" onCancel={() => setOpen(false)} onConfirm={start}>
      {preview.isPending || preview.isFetching ? <Loading /> : preview.error ? <ErrorState error={preview.error} retry={() => void preview.refetch()} /> : preview.data ? <><p>{preview.data.total} empresas · {preview.data.contagens.bloqueados} excluidas por bloqueio · {preview.data.elegiveis.atual} atuais reutilizadas.</p><p>Somente sinais locais. Sem rede, abordagem ou alteracao de CRM.</p><ul>{preview.data.items.map((i) => <li key={i.place_id}>{i.nome} · {i.place_id} · {i.bloqueado ? 'excluida por bloqueio' : i.estado}</li>)}</ul></> : null}
    </ConfirmDialog></>;
}
