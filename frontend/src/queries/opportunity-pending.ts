export type PendingAction = { request_id: string; opportunity_id: number; tipo: 'revisoes' | 'eventos' };
const prefix = 'mapscout-opportunity-pending:';
const key = (user: string, id: number) => `${prefix}${encodeURIComponent(user)}:${id}`;

export function readPending(user: string, id: number): PendingAction | null {
  let raw: string | null;
  try { raw = sessionStorage.getItem(key(user, id)); } catch { return null; }
  if (!raw) return null;
  try {
    const value = JSON.parse(raw) as PendingAction;
    if (value.opportunity_id !== id || !['revisoes', 'eventos'].includes(value.tipo) || !/^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i.test(value.request_id)) throw new Error('Pendência inválida');
    return { request_id: value.request_id, opportunity_id: id, tipo: value.tipo };
  } catch { sessionStorage.removeItem(key(user, id)); return null; }
}
export function savePending(user: string, value: PendingAction) {
  sessionStorage.setItem(key(user, value.opportunity_id), JSON.stringify({ request_id: value.request_id, opportunity_id: value.opportunity_id, tipo: value.tipo }));
}
export function removePending(user: string, id: number) { sessionStorage.removeItem(key(user, id)); }
export function clearOpportunityPending() {
  try {
    for (let i = sessionStorage.length - 1; i >= 0; i--) {
      const name = sessionStorage.key(i);
      if (name?.startsWith(prefix)) sessionStorage.removeItem(name);
    }
  } catch { /* Storage denial must not prevent session expiration/logout. */ }
}
