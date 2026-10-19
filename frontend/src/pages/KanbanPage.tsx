import { useEffect, useRef } from 'react';
import { Link, useSearchParams } from 'react-router';
import { ChevronLeft, ChevronRight, Table2 } from 'lucide-react';
import { useDashboard } from '../queries';
import { normalizeKanbanParams, useKanban, type KanbanPage as Page } from '../queries/kanban';
import { Filters } from '../features/leads/Filters';
import { statusLabels } from '../features/leads/labels';
import { KanbanCard } from '../features/leads/KanbanCard';
import { ErrorState, Loading } from '../components/Feedback';

function Pagination({ page, name, change }: { page: Page; name: string; change: (page: number) => void }) {
  return <div className="pagination"><span>Página {page.pagina} de {page.total_paginas}</span><div>
    <button className="button icon-button" title={`Página anterior: ${name}`} aria-label={`Página anterior: ${name}`} disabled={page.pagina <= 1} onClick={() => change(page.pagina - 1)}><ChevronLeft size={18} /></button>
    <button className="button icon-button" title={`Próxima página: ${name}`} aria-label={`Próxima página: ${name}`} disabled={page.pagina >= page.total_paginas} onClick={() => change(page.pagina + 1)}><ChevronRight size={18} /></button>
  </div></div>;
}

export function KanbanPage() {
  const [raw, setParams] = useSearchParams();
  const normalized = normalizeKanbanParams(raw).toString();
  const params = new URLSearchParams(normalized);
  const dashboard = useDashboard();
  const board = useKanban(normalized);
  const scroll = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const next = normalizeKanbanParams(raw);
    if (board.data) {
      for (const column of [...board.data.colunas.map((column) => ({ key: `pagina_${column.status}`, ...column })), { key: 'pagina_inconsistentes', ...board.data.inconsistencias }]) {
        if (Number(next.get(column.key) || 1) !== column.pagina) next.set(column.key, String(column.pagina));
      }
    }
    if (next.toString() !== raw.toString()) setParams(next, { replace: true });
  }, [raw, setParams, board.data]);
  const changePage = (key: string, page: number) => { const next = new URLSearchParams(normalized); next.set(key, String(page)); setParams(next); };
  const context = new URLSearchParams(normalized); context.set('origem', 'kanban');
  const list = new URLSearchParams(normalized);
  for (const key of [...list.keys()]) if (key.startsWith('pagina_')) list.delete(key);
  return <><div className="page-heading"><div><p className="eyebrow">Acompanhamento por status</p><h1>Kanban</h1></div><Link className="button" to={`/leads?${list}`}><Table2 size={16} />Lista</Link></div>
    {dashboard.isPending ? <Loading /> : dashboard.error ? <ErrorState error={dashboard.error} retry={() => void dashboard.refetch()} /> : <Filters params={params} cities={dashboard.data.cidades} apply={(next) => { for (const key of ['ordenacao', 'limite']) if (params.has(key)) next.set(key, params.get(key)!); setParams(next); }} />}
    <div className="kanban-toolbar"><span className="count-label">{board.data ? `${board.data.total} resultados` : 'Consultando...'}</span><label className="sort-label">Ordenar por<select aria-label="Ordenar por" value={params.get('ordenacao') || 'score_desc'} onChange={(event) => { const next = new URLSearchParams(list); next.set('ordenacao', event.target.value); setParams(next); }}><option value="score_desc">Maior score</option><option value="nome_asc">Nome A-Z</option><option value="recentes">Mais recentes</option></select></label>
      <div className="kanban-scroll-actions"><button className="button icon-button" title="Colunas anteriores" aria-label="Colunas anteriores" onClick={() => scroll.current?.scrollBy({ left: -620, behavior: 'smooth' })}><ChevronLeft size={18} /></button><button className="button icon-button" title="Próximas colunas" aria-label="Próximas colunas" onClick={() => scroll.current?.scrollBy({ left: 620, behavior: 'smooth' })}><ChevronRight size={18} /></button></div>
      <label className="kanban-jump">Ir para coluna<select aria-label="Ir para coluna" defaultValue="" onChange={(event) => document.getElementById(`kanban-${event.target.value}`)?.scrollIntoView({ block: 'start' })}><option value="">Selecionar</option>{board.data?.colunas.map((column) => <option key={column.status} value={column.status}>{statusLabels[column.status]} ({column.total})</option>)}</select></label>
    </div>
    {board.isPending ? <Loading /> : board.error ? <ErrorState error={board.error} retry={() => void board.refetch()} /> : <>
      <div className="kanban-board" ref={scroll} aria-label="Quadro Kanban" aria-busy={board.isFetching}>{board.data.colunas.map((column) => <section className={`kanban-column column-${column.status}`} id={`kanban-${column.status}`} key={column.status} aria-label={statusLabels[column.status]}>
        <header><h2>{statusLabels[column.status]}</h2><span className="kanban-count" aria-label={`${column.total} leads`}>{column.total}</span></header>
        <Pagination page={column} name={statusLabels[column.status]} change={(page) => changePage(`pagina_${column.status}`, page)} />
        <div className="kanban-cards">{column.items.length ? column.items.map((lead) => <KanbanCard key={lead.place_id} lead={lead} context={context.toString()} />) : <p className="kanban-empty">Nenhum lead nesta coluna.</p>}</div>
      </section>)}</div>
      {board.data.inconsistencias.total > 0 ? <section className="audit-section" aria-label="Status históricos inconsistentes"><h2>Status históricos inconsistentes · {board.data.inconsistencias.total}</h2><p role="status">Registros com status fora das seis etapas. Consulte o detalhe ou confirme um status existente.</p><Pagination page={board.data.inconsistencias} name="Inconsistências" change={(page) => changePage('pagina_inconsistentes', page)} /><div className="kanban-inconsistencies">{board.data.inconsistencias.items.map((lead) => <div key={lead.place_id}><p className="muted">Status registrado: {lead.status_lead || '(vazio)'}</p><KanbanCard lead={lead} context={context.toString()} /></div>)}</div></section> : null}
    </>}
  </>;
}
