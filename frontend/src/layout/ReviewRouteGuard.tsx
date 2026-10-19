import type { ReactNode } from 'react';
import { Navigate, useLocation } from 'react-router';
import { allowedReviewDestination, restrictedReview, reviewMode } from '../review-mode';

export function ReviewRouteGuard({ children }: { children: ReactNode }) {
  const location = useLocation();
  if (reviewMode() === null) return <p role="alert">Modo de revisao indisponivel. Recarregue a pagina.</p>;
  if (restrictedReview() && location.pathname !== '/login' && !allowedReviewDestination(location.pathname + location.search)) {
    return <Navigate to="/oportunidades" replace />;
  }
  return children;
}
