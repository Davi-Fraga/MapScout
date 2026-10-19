import { ArrowUpRight, Building2, Globe, MessageCircle, Unplug } from 'lucide-react';
import { Link } from 'react-router';
import { useDashboard, useLeads } from '../queries';
import { ErrorState, Loading } from '../components/Feedback';
import { LeadTable } from '../components/LeadTable';

export function DashboardPage() {
  const dashboard = useDashboard();
  const leads = useLeads('limite=10');
  if (dashboard.isPending) return <Loading />;
  if (dashboard.error) return <ErrorState error={dashboard.error} retry={() => void dashboard.refetch()} />;
  const data = dashboard.data;
  const metrics = [
    { label: 'Empresas na base', value: data.total_leads, icon: Building2, color: 'teal' },
    { label: 'Sem site cadastrado', value: data.sem_site, icon: Globe, color: 'amber' },
    { label: 'Presença fraca / fora do ar', value: data.site_fraco_ou_fora, icon: Unplug, color: 'coral' },
    { label: 'Em prospecção (status)', value: data.em_prospeccao, icon: MessageCircle, color: 'teal' },
  ];
  return <><div className="page-heading"><div><p className="eyebrow">Base de prospecção</p><h1>Visão geral</h1></div><Link className="button" to="/leads">Ver empresas <ArrowUpRight size={16} /></Link></div>
    <section className="metrics" aria-label="Indicadores">{metrics.map(({ label, value, icon: Icon, color }) => <div className="metric" key={label}><span className={`metric-icon ${color}`}><Icon size={19} /></span><span className="metric-label">{label}</span><strong>{new Intl.NumberFormat('pt-BR').format(value)}</strong></div>)}</section>
    <section className="results"><div className="section-heading"><h2>Maiores scores da base</h2><span className="muted">{Math.min(data.total_leads, 10)} empresas</span></div>
      {leads.isPending ? <Loading /> : leads.error ? <ErrorState error={leads.error} retry={() => void leads.refetch()} /> : <LeadTable leads={leads.data.items} />}
    </section>
    <p className="data-note">Refresh cadastral Google pendente. A rotina atual identifica dados antigos e preserva as datas de checagem.</p>
    <p className="data-note">Contagens da base incluem registros bloqueados para exportação.</p>
  </>;
}
