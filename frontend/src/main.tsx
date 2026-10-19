import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter, Route, Routes, Link } from 'react-router';
import { QueryClientProvider } from '@tanstack/react-query';
import { queryClient } from './queries';
import { AppLayout } from './layout/AppLayout';
import { LoginPage } from './pages/LoginPage';
import { DashboardPage } from './pages/DashboardPage';
import { LeadsPage } from './pages/LeadsPage';
import { LeadDetailPage } from './pages/LeadDetailPage';
import { OperationsPage } from './pages/OperationsPage';
import { KanbanPage } from './pages/KanbanPage';
import { SettingsPage } from './pages/SettingsPage';
import { OpportunitiesPage } from './pages/OpportunitiesPage';
import './styles.css';
import { initializeReviewMode } from './review-mode';
import { ReviewRouteGuard } from './layout/ReviewRouteGuard';

const mode = initializeReviewMode();
createRoot(document.getElementById('root')!).render(mode === null ? <p role="alert">Modo de revisao indisponivel. Recarregue a pagina.</p> : <StrictMode><QueryClientProvider client={queryClient}><BrowserRouter basename="/app"><ReviewRouteGuard><Routes>
  <Route path="login" element={<LoginPage />} />
  <Route element={<AppLayout />}><Route index element={<DashboardPage />} /><Route path="leads" element={<LeadsPage />} /><Route path="kanban" element={<KanbanPage />} /><Route path="oportunidades" element={<OpportunitiesPage />} /><Route path="leads/:id" element={<LeadDetailPage />} /><Route path="operacoes" element={<OperationsPage />} /><Route path="configuracoes" element={<SettingsPage />} /><Route path="*" element={<div className="feedback"><h1>Página não encontrada</h1><Link to="/">Voltar ao painel</Link></div>} /></Route>
</Routes></ReviewRouteGuard></BrowserRouter></QueryClientProvider></StrictMode>);
