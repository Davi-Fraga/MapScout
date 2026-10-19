import { allowedReviewRequest } from '../review-mode';

export class ApiError extends Error {
  constructor(public status: number, message: string, public code?: string) { super(message); }
}

export async function apiResponse(path: string, options: RequestInit = {}): Promise<Response> {
  if (!allowedReviewRequest(path, (options.method || 'GET').toUpperCase())) {
    throw new ApiError(403, 'Acao indisponivel neste modo de revisao.', 'modo_revisao_restrito');
  }
  let response: Response;
  try {
    response = await fetch(`/api/v1${path}`, {
      ...options, credentials: 'same-origin',
      headers: { ...options.headers, ...(options.body ? { 'Content-Type': 'application/json' } : {}) },
    });
  } catch (error) {
    if (error instanceof Error && error.name === 'AbortError') throw error;
    throw new ApiError(0, 'Não foi possivel conectar ao servidor.');
  }
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null);
    const detail = body && typeof body === 'object' && 'detail' in body ? body.detail : null;
    const message = typeof detail === 'string' ? detail : response.status === 422
      ? 'Os filtros ou dados enviados são inválidos.' : 'Não foi possivel concluir a consulta.';
    const code = body && typeof body === 'object' && 'codigo' in body && typeof body.codigo === 'string' ? body.codigo : undefined;
    throw new ApiError(response.status, message, code);
  }
  return response;
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await apiResponse(path, options);
  return response.status === 204 ? undefined as T : response.json() as Promise<T>;
}
