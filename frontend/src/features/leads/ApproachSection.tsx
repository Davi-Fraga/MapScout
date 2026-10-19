import { useState } from 'react';
import { Copy, FileText, LoaderCircle, RotateCcw } from 'lucide-react';
import { ApiError } from '../../api/client';
import { ApproachDraft } from './ApproachDraft';
import { ErrorState, Loading } from '../../components/Feedback';
import { useApproach, useGenerateApproach } from '../../queries';

export function ApproachSection({ id }: { id: string }) {
  return <ApproachContent key={id} id={id} />;
}

function ApproachContent({ id }: { id: string }) {
  const query = useApproach(id);
  const mutation = useGenerateApproach(id);
  const [uncertain, setUncertain] = useState(false);
  const [copyMessage, setCopyMessage] = useState('');
  const data = query.data;
  const approach = data?.abordagem;
  async function copy(text: string) {
    try { await navigator.clipboard.writeText(text); setCopyMessage('Texto copiado.'); }
    catch { setCopyMessage('Não foi possível copiar. Selecione o texto para copiar manualmente.'); }
  }
  return <section className="audit-section approach-section"><div className="approach-heading"><h2>Abordagem</h2><span className="muted">Sugestão gerada · revisão e envio por você</span></div>
    {query.isPending ? <Loading /> : query.error ? <ErrorState error={query.error} retry={() => void query.refetch()} /> : <>
      {approach ? <>
        <p className="approach-source">{data?.estado === 'gerada' ? 'Abordagem recém-gerada.' : 'Abordagem recuperada de cache válido.'}</p>
        <dl className="audit-grid"><div className="audit-field"><dt>Gancho atual</dt><dd>{approach.gancho_comercial}</dd></div><div className="audit-field"><dt>Justificativa</dt><dd>{approach.justificativa}</dd></div></dl>
        <ApproachDraft key={JSON.stringify([approach, data?.whatsapp_url])} original={approach.mensagem_whatsapp} whatsappUrl={data?.whatsapp_url || null} copy={copy} onEdit={() => setCopyMessage('')} />
        {approach.mensagem_email ? <div className="approach-text"><h3>Mensagem de e-mail</h3><p>{approach.mensagem_email}</p><button className="button" onClick={() => void copy(approach.mensagem_email!)}><Copy size={16} />Copiar e-mail</button></div> : null}
      </> : <><p>{data?.estado === 'cache_invalido' ? 'O cache existente está incompatível ou não passou pela validação. Uma nova geração é necessária.' : 'Nenhuma abordagem válida disponível.'}</p>
        <button className="button" disabled={mutation.isPending || uncertain || query.isFetching} onClick={() => {
          setCopyMessage('');
          mutation.mutate(undefined, { onSuccess: () => setUncertain(false), onError: (error) => setUncertain(!(error instanceof ApiError) || error.status === 0 || error.status >= 500) });
        }}>{mutation.isPending ? <LoaderCircle className="animate-spin" size={16} /> : <FileText size={16} />}{mutation.isPending ? 'Gerando abordagem...' : 'Gerar / obter abordagem'}</button>
      </>}
    </>}
    {mutation.error ? <p className="status-error" role="alert">{mutation.error.message}</p> : null}
    {uncertain ? <button className="button" disabled={query.isFetching} onClick={async () => { const result = await query.refetch(); if (result.isSuccess) { setUncertain(false); mutation.reset(); } }}><RotateCcw size={16} />Verificar abordagem antes de repetir</button> : null}
    {copyMessage ? <p role="status">{copyMessage}</p> : null}
  </section>;
}
