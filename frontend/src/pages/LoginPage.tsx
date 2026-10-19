import { useState } from 'react';
import { useLocation, useNavigate, Navigate } from 'react-router';
import { Radar, ArrowRight } from 'lucide-react';
import { api } from '../api/client';
import { queryClient, useSession, type Login, type Session } from '../queries';
import { ErrorState, Loading } from '../components/Feedback';
import { legacyBase } from '../layout/legacy';
import { clearOpportunityPending } from '../queries/opportunity-pending';
import { loginDestination, restrictedReview } from '../review-mode';

export function LoginPage() {
  const session = useSession();
  const navigate = useNavigate();
  const location = useLocation();
  const from: unknown = location.state?.from;
  const destination = loginDestination(from);
  const [error, setError] = useState('');
  const [pending, setPending] = useState(false);
  if (session.isPending) return <Loading />;
  if (session.error) return <ErrorState error={session.error} retry={() => void session.refetch()} />;
  if (session.data) return <Navigate to={destination} replace />;
  return <main className="login-page"><div className="login-content"><div className="login-brand"><Radar size={34} /><span>MapScout</span></div><h1>Entrar na sua base</h1>
    <form onSubmit={async (event) => {
      event.preventDefault(); setError(''); setPending(true);
      const data = new FormData(event.currentTarget);
      const credentials: Login = { usuario: String(data.get('usuario')), senha: String(data.get('senha')) };
      try {
        const current = await api<Session>('/login', { method: 'POST', body: JSON.stringify(credentials) });
        clearOpportunityPending();
        queryClient.clear(); queryClient.setQueryData(['sessao'], current);
        navigate(destination, { replace: true });
      } catch (err) { setError(err instanceof Error ? err.message : 'Falha ao entrar.'); }
      finally { setPending(false); }
    }}>
      <label>Usuário<input name="usuario" required autoComplete="username" autoFocus /></label>
      <label>Senha<input name="senha" type="password" required autoComplete="current-password" /></label>
      {error ? <p role="alert" className="form-error">{error}</p> : null}
      <button className="button primary" disabled={pending}>{pending ? 'Entrando...' : 'Entrar'}<ArrowRight size={17} /></button>
    </form>{!restrictedReview() ? <a href={`${legacyBase}/login`} className="legacy-link">Painel anterior</a> : null}</div></main>;
}
