import { useEffect } from 'react';
import { Link, useSearchParams } from 'react-router';
import { useQueryClient } from '@tanstack/react-query';
import { ChevronLeft, ChevronRight } from 'lucide-react';
import { ApiError } from '../../api/client';
import { ErrorState, Loading } from '../../components/Feedback';
import { useSession } from '../../queries';
import { pendingBatch, storeBatch, useBatch, useResolveBatch } from '../../queries/opportunity-batch';

export function BatchReceipt() {
  const [params] = useSearchParams();
  const raw = params.get('lote');
  const id = raw && /^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i.test(raw) ? raw : null;
  return id ? <Receipt key={id.toLowerCase()} id={id.toLowerCase()} retorno={params.get('retorno')} /> : null;
}
function Receipt({ id, retorno }: { id: string; retorno: string | null }) {
  const [params, setParams] = useSearchParams();
  const rawPage = Number(params.get('pagina_lote'));
  const page = Number.isSafeInteger(rawPage) && rawPage >= 1 && rawPage <= 4 ? rawPage : 1;
  const setPage = (value: number) => { const next = new URLSearchParams(params); next.set('pagina_lote', String(value)); setParams(next); };
  const query = useBatch(id, page);
  const resolver = useResolveBatch();
  const client = useQueryClient();
  const user = useSession().data?.usuario;
  useEffect(() => {
    if (!query.data || !user) return;
    if (pendingBatch(user) === id) storeBatch(user, null);
    if (query.data.leads_alterados?.length) {
      for (const key of ['opportunity-coverage', 'opportunity-discovery']) void client.invalidateQueries({ queryKey: [key] });
      for (const lead of query.data.leads_alterados) for (const key of ['opportunities', 'opportunity-archive']) void client.invalidateQueries({ queryKey: [key, lead] });
      for (const opportunity of query.data.oportunidades_afetadas || []) for (const key of ['opportunity-history', 'opportunity-approach']) void client.invalidateQueries({ queryKey: [key, opportunity] });
    }
  }, [query.data, user, client, id]);
  const back = retorno && /^\/leads(?:\?|$)/.test(retorno) && !/[\\\r\n]/.test(retorno) ? retorno : '/leads';
  return <section className="operation-current"><h2>Recibo da avaliacao local</h2><p>{id}</p>
    {query.isPending ? <Loading /> : query.error ? <><ErrorState error={query.error} retry={() => void query.refetch()} />{query.error instanceof ApiError && query.error.status === 404 ? <><p>Nao encontrado nao comprova que o pedido anterior nao chegara.</p><button className="button" disabled={resolver.isPending} onClick={() => { if (window.confirm('Encerrar esta pendencia sem iniciar lote? Um pedido tardio com esta UUID sera recusado.')) resolver.mutate(id); }}>Resolver pendencia explicitamente</button></> : null}</> : query.data ? <>
      <p role="status">{query.data.estado} · {query.data.resolvidos} / {query.data.total} itens resolvidos</p><p>{Object.entries(query.data.contagens).map(([key, n]) => `${key}: ${n}`).join(' · ')}</p>
      <p>Processo de origem: {query.data.processo_id}. Resultados persistidos; nenhuma retomada automatica.</p>
      <ul>{query.data.items.map((item) => <li key={item.place_id}><Link to={`/leads/${encodeURIComponent(item.place_id)}?${new URLSearchParams({ origem: 'lote', lote: id, pagina_lote: String(page), retorno: back })}`}>{item.place_id}</Link> · {item.estado} · {item.oportunidades} oportunidades {item.assessment_id ? `· avaliacao #${item.assessment_id}` : ''}</li>)}</ul>
      <div className="pagination"><button className="button icon-button" aria-label="Resultados anteriores" disabled={page <= 1} onClick={() => setPage(page - 1)}><ChevronLeft size={16} /></button><span>{query.data.pagina} / {query.data.paginas}</span><button className="button icon-button" aria-label="Proximos resultados" disabled={page >= query.data.paginas} onClick={() => setPage(page + 1)}><ChevronRight size={16} /></button></div>
    </> : null}
    {resolver.error ? <p role="alert">{resolver.error.message}</p> : null}
    <div className="list-actions"><Link className="button" to={back}>Voltar a selecao</Link><Link className="button" to="/oportunidades">Consultar oportunidades</Link></div>
  </section>;
}
