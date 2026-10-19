import { useState } from 'react';
import { NavLink, Navigate, Outlet, useLocation } from 'react-router';
import { Radar, LayoutDashboard, Building2, ExternalLink, LogOut, UserRound, Activity, Columns3, Settings } from 'lucide-react';
import { OperationsSync } from '../queries/operations';
import { useSession, queryClient } from '../queries';
import { api } from '../api/client';
import { ErrorState, Loading } from '../components/Feedback';
import { legacyBase } from './legacy';
import { clearOpportunityPending } from '../queries/opportunity-pending';
import { restrictedReview } from '../review-mode';

export function AppLayout() {
  const restricted = restrictedReview();
  const session = useSession();
  const location = useLocation();
  const [logoutError, setLogoutError] = useState('');
  const [pending, setPending] = useState(false);
  if (session.isPending) return <Loading />;
  if (session.error) return <ErrorState error={session.error} retry={() => void session.refetch()} />;
  if (!session.data) return <Navigate to="/login" state={{ from: location.pathname + location.search }} replace />;
  return <div className="app-shell">{!restricted ? <OperationsSync /> : null}<aside className="sidebar"><NavLink className="brand" to={restricted ? '/oportunidades' : '/'}><Radar size={29} /><span>MapScout</span></NavLink>
    <nav aria-label="Navegacao principal">{!restricted ? <><NavLink to="/" end><LayoutDashboard size={18} /> Visão geral</NavLink><NavLink to="/leads"><Building2 size={18} /> Empresas</NavLink><NavLink to="/kanban"><Columns3 size={18} /> Kanban</NavLink></> : null}<NavLink to="/oportunidades"><Radar size={18} /> Oportunidades</NavLink>{!restricted ? <><NavLink to="/operacoes"><Activity size={18} /> Operações</NavLink><NavLink to="/configuracoes"><Settings size={18} /> Configurações</NavLink></> : null}</nav>
    {!restricted ? <a className="legacy-link" href={`${legacyBase}/legado`}><ExternalLink size={15} /> Painel anterior</a> : null}
  </aside><div className="workspace"><header className="topbar"><span className="workspace-label"><span className="live-dot" /> Base de prospecção</span><div className="user-menu"><UserRound size={15} /><span>{session.data.usuario}</span><button className="button icon-button" title="Sair" aria-label="Sair" disabled={pending} onClick={async () => {
      setPending(true); setLogoutError('');
      try { await api('/logout', { method: 'POST' }); clearOpportunityPending(); queryClient.clear(); queryClient.setQueryData(['sessao'], null); }
      catch (error) { setLogoutError(error instanceof Error ? error.message : 'Falha ao sair.'); }
      finally { setPending(false); }
    }}><LogOut size={16} /></button></div></header>
    {logoutError ? <p className="form-error" role="alert">{logoutError}</p> : null}
    <main className="main"><Outlet /></main><footer className="footer">MapScout <span>Presença digital e prospecção</span></footer>
  </div></div>;
}
