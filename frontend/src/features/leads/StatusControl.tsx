import { useState } from 'react';
import { LoaderCircle, Save } from 'lucide-react';
import { ApiError } from '../../api/client';
import { useChangeStatus, type Status } from '../../queries';
import { statusOptions } from '../../types/status-options';
import { statusLabels } from './labels';

export function StatusControl({ id, current }: { id: string; current: string }) {
  const mutation = useChangeStatus(id);
  const [draft, setDraft] = useState<Status | ''>('');
  const target = draft || current;
  const error = mutation.error;
  const message = error instanceof ApiError ? ({
    401: 'Sessão expirada. Entre novamente.', 403: 'Alteração recusada pela proteção de origem.',
    404: 'Lead não encontrado. Nenhuma alteração foi confirmada.', 422: 'Status inválido. Nenhuma alteração foi confirmada.',
  } as Record<number, string>)[error.status] || error.message : error ? 'Não foi possível confirmar a alteração. Tente novamente.' : undefined;
  return <form className="status-control" aria-label="Alterar status do lead" aria-busy={mutation.isPending} onSubmit={(event) => {
    event.preventDefault();
    if (target !== current && statusOptions.some((value) => value === target)) mutation.mutate({ status_lead: target as Status });
  }}>
    <label>Status desejado<select aria-label="Status desejado" disabled={mutation.isPending} value={statusOptions.some((value) => value === target) ? target : ''} onChange={(event) => { setDraft(event.target.value as Status); mutation.reset(); }}>
      <option value="" disabled>Selecione um status</option>{statusOptions.map((value) => <option key={value} value={value}>{statusLabels[value] || value}</option>)}
    </select></label>
    <button className="button" disabled={mutation.isPending || target === current || !target} type="submit">{mutation.isPending ? <LoaderCircle className="animate-spin" size={16} /> : <Save size={16} />}{mutation.isPending ? 'Salvando...' : error ? 'Tentar novamente' : 'Salvar status'}</button>
    {mutation.isSuccess ? <span className="status-feedback" role="status">Status atualizado.</span> : null}
    {message ? <span className="status-feedback status-error" role="alert">{message}</span> : null}
  </form>;
}
