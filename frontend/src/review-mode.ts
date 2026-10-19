export type ReviewMode = 'desativado' | 'consulta' | 'qualificacao';
let bootMode: ReviewMode | null | undefined;

export function resolveReviewMode(document: Document, environment: string): ReviewMode | null {
  const tags = document.querySelectorAll('meta[name="mapscout-modo-revisao"]');
  if (!tags.length && environment === 'test') return 'desativado';
  if (tags.length !== 1) return null;
  const value = tags[0].getAttribute('content');
  return value === 'desativado' || value === 'consulta' || value === 'qualificacao' ? value : null;
}

export function initializeReviewMode() {
  bootMode = resolveReviewMode(document, import.meta.env.MODE);
  return bootMode;
}

export function reviewMode() {
  return bootMode === undefined ? resolveReviewMode(document, import.meta.env.MODE) : bootMode;
}
export function restrictedReview() { return reviewMode() !== 'desativado'; }
export function canReview() { return reviewMode() === 'desativado' || reviewMode() === 'qualificacao'; }

function safePath(path: string) {
  return !/[\\\s#%]/.test(path) && ![...path].some(char => char.charCodeAt(0) <= 32 || char.charCodeAt(0) === 127) &&
    !path.includes('//') && !path.split('/').some(segment => segment === '.' || segment === '..');
}

export function allowedReviewDestination(value: unknown): value is string {
  if (typeof value !== 'string' || /[\\\r\n#]/.test(value)) return false;
  const path = value.split('?')[0];
  return safePath(path) && /^(?:\/oportunidades|\/leads\/[^/?]+)$/.test(path);
}

export function loginDestination(value: unknown) {
  if (restrictedReview()) return allowedReviewDestination(value) ? value : '/oportunidades';
  return typeof value === 'string' && !/[\\\r\n]/.test(value) && /^(?:\/|\/leads(?:\/[^/?]+)?|\/operacoes|\/kanban|\/configuracoes|\/oportunidades)(?:\?.*)?$/.test(value) ? value : '/';
}

// Presentation defense only; the backend remains the authority for every request.
export function allowedReviewRequest(path: string, method: string) {
  const mode = reviewMode();
  if (mode === 'desativado') return true;
  if (mode === null) return false;
  const pathname = path.split('?')[0];
  if (!safePath(pathname)) return false;
  if (method === 'POST') return /^\/(?:login|logout)$/.test(pathname) ||
    (mode === 'qualificacao' && /^\/oportunidades\/[1-9]\d*\/revisoes$/.test(pathname));
  return method === 'GET' && /^(?:\/sessao|\/oportunidades|\/leads\/[^/?]+(?:\/oportunidades(?:\/historico)?|\/relatos)?|\/oportunidades\/[1-9]\d*\/acompanhamento|\/relatos\/[1-9]\d*(?:\/historico|\/avaliacao)?)$/.test(pathname);
}
