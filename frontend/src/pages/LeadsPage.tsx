import { ChevronLeft, ChevronRight } from 'lucide-react';
import { useSearchParams } from 'react-router';
import { useDashboard, useLeads } from '../queries';
import { ErrorState, Loading } from '../components/Feedback';
import { LeadSelection } from '../features/leads/LeadSelection';
import { Filters } from '../features/leads/Filters';
import { ExportControl } from '../features/leads/ExportControl';

export function LeadsPage() {
  const [params, setParams] = useSearchParams();
  const dashboard = useDashboard();
  const leads = useLeads(params.toString());
  const selectionFilters = new URLSearchParams(params); selectionFilters.delete('pagina'); selectionFilters.delete('limite'); selectionFilters.delete('ordenacao');
  const changePage = (page: number) => { const next = new URLSearchParams(params); next.set('pagina', String(page)); setParams(next); };
  return <><div className="page-heading"><div><p className="eyebrow">Consulta da base</p><h1>Empresas</h1></div><div className="list-actions"><span className="count-label">{leads.data ? `${leads.data.total} resultados` : 'Consultando...'}</span><ExportControl key={params.toString()} filters={params.toString()} /></div></div>
    {dashboard.isPending ? <Loading /> : dashboard.error ? <ErrorState error={dashboard.error} retry={() => void dashboard.refetch()} /> : <Filters params={params} cities={dashboard.data.cidades} apply={setParams} />}
    <section className="results"><div className="section-heading"><h2>Leads</h2><label className="sort-label">Ordenar por<select aria-label="Ordenar por" value={params.get('ordenacao') || 'score_desc'} onChange={(event) => { const next = new URLSearchParams(params); next.set('ordenacao', event.target.value); next.delete('pagina'); setParams(next); }}><option value="score_desc">Maior score</option><option value="nome_asc">Nome A-Z</option><option value="recentes">Mais recentes</option></select></label></div>
      {leads.isPending ? <Loading /> : leads.error ? <ErrorState error={leads.error} retry={() => void leads.refetch()} /> : <><LeadSelection key={selectionFilters.toString()} leads={leads.data.items} filters={selectionFilters.toString()} context={params.toString()} /><div className="pagination"><span>{leads.data.total} resultados <span className="muted">/ página {leads.data.pagina} de {leads.data.total_paginas}</span></span><div><button className="button icon-button" title="Página anterior" aria-label="Página anterior" disabled={leads.data.pagina <= 1} onClick={() => changePage(leads.data.pagina - 1)}><ChevronLeft size={18} /></button><button className="button icon-button" title="Próxima página" aria-label="Próxima página" disabled={leads.data.pagina >= leads.data.total_paginas} onClick={() => changePage(leads.data.pagina + 1)}><ChevronRight size={18} /></button></div></div></>}
    </section></>;
}
