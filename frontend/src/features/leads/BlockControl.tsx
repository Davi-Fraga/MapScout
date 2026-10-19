import { useState } from 'react';
import { ShieldBan } from 'lucide-react';
import { ApiError } from '../../api/client';
import { ErrorState, Loading } from '../../components/Feedback';
import { ConfirmDialog } from '../../components/ConfirmDialog';
import { useBlockLead, useBlockState } from '../../queries';

export function BlockControl({ id }: { id: string }) {
  const state = useBlockState(id);
  const mutation = useBlockLead(id);
  const [open, setOpen] = useState(false);
  const [uncertain, setUncertain] = useState(false);
  const error = mutation.error;
  const message = error instanceof ApiError ? ({
    403: 'Bloqueio recusado pela proteção de origem.', 404: 'Lead não encontrado.',
    422: 'Confirmação inválida. Consulte o estado e tente novamente.',
  } as Record<number, string>)[error.status] || 'Não foi possível confirmar o bloqueio. Verifique o estado antes de reenviar.' : error ? 'Não foi possível confirmar o bloqueio. Verifique o estado antes de reenviar.' : '';
  const data = state.data;
  return <section className="audit-section block-section"><h2>Opt-out / blocklist</h2>
    {state.isPending ? <Loading /> : state.error ? <ErrorState error={state.error} retry={() => void state.refetch()} /> : data ? <>
      {data.bloqueado ? <div className="block-notice"><strong><ShieldBan size={16} />Bloqueado para exportação</strong><p>{data.registro?.motivo || 'Motivo não registrado'}</p>{data.registro ? <p className="muted">Registro #{data.registro.id} · {data.registro.data} UTC</p> : null}{data.registro?.place_id && data.registro.place_id !== id ? <p>Registro de bloqueio originado em outro lead; a regra também corresponde a este lead.</p> : null}</div> : <p>Sem correspondência na blocklist.</p>}
      <p className="muted">O bloqueio exclui correspondências da exportação. O registro permanece na base, nas listas e nas contagens; coleta e status não são alterados.</p>
      <button className="button danger-button" type="button" disabled={data.bloqueado || state.isFetching || mutation.isPending || uncertain} onClick={() => { mutation.reset(); setOpen(true); }}><ShieldBan size={16} />Bloquear / opt-out</button>
      <ConfirmDialog open={open} title="Confirmar opt-out" pending={mutation.isPending} onCancel={() => setOpen(false)} onConfirm={() => {
        if (mutation.isPending || data.bloqueado || uncertain) return;
        mutation.mutate(undefined, {
          onSuccess: () => { setOpen(false); setUncertain(false); },
          onError: (failure) => { setOpen(false); setUncertain(!(failure instanceof ApiError) || failure.status === 0 || failure.status >= 500); },
        });
      }}>
        <p>Excluir da exportação os registros correspondentes aos identificadores abaixo?</p>
        <dl className="block-identifiers"><dt>Place ID</dt><dd>{data.identificadores.place_id}</dd><dt>Telefone normalizado</dt><dd>{data.identificadores.telefone_e164 || 'Não disponível'}</dd><dt>Domínio registrável</dt><dd>{data.identificadores.dominio || 'Não disponível'}</dd></dl>
        {data.identificadores.telefone_e164 || data.identificadores.dominio_aplicavel ? <p>Outras empresas com o mesmo telefone ou domínio aplicável também serão excluídas da exportação.</p> : null}
        {data.identificadores.dominio && !data.identificadores.dominio_aplicavel ? <p>Domínio de plataforma compartilhada: não bloqueia outras empresas por domínio.</p> : null}
        <p>Os dados não serão apagados. Não há desbloqueio disponível neste painel.</p>
      </ConfirmDialog>
    </> : null}
    {mutation.isSuccess ? <p role="status">Bloqueio registrado.</p> : null}
    {message ? <p className="status-feedback status-error" role="alert">{message}</p> : null}
    {uncertain ? <button className="button" type="button" disabled={state.isFetching} onClick={async () => {
      const result = await state.refetch();
      if (result.isSuccess) { setUncertain(false); mutation.reset(); }
    }}>Verificar estado antes de reenviar</button> : null}
  </section>;
}
