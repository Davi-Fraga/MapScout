import { useState } from 'react';
import { Download, RotateCcw } from 'lucide-react';
import { ApiError } from '../../api/client';
import { downloadExport } from '../../api/download';
import { ConfirmDialog } from '../../components/ConfirmDialog';
import { ErrorState, Loading } from '../../components/Feedback';
import { useExport, useExportPreview, type ExportRequest } from '../../queries';

export function ExportControl({ filters }: { filters: string }) {
  const [open, setOpen] = useState(false);
  const [format, setFormat] = useState<ExportRequest['formato']>('csv');
  const [consentedAt, setConsentedAt] = useState<number | null>(null);
  const [uncertain, setUncertain] = useState(false);
  const preview = useExportPreview(filters, open);
  const mutation = useExport();
  const data = preview.data;
  const consent = consentedAt === preview.dataUpdatedAt;
  return <><button className="button" onClick={() => { setOpen(true); setConsentedAt(null); setUncertain(false); mutation.reset(); }}><Download size={16} />Exportar resultados</button>
    <ConfirmDialog open={open} title="Exportar leads" pending={mutation.isPending} cancelLabel="Fechar exportação" confirmLabel="Baixar arquivo" pendingLabel="Preparando arquivo..." confirmIcon={<Download size={16} />} danger={false}
      disabled={!data || !!preview.error || preview.isFetching || !data.elegiveis || (data.sem_abordagem > 0 && !consent) || uncertain || mutation.isSuccess}
      onCancel={() => setOpen(false)} onConfirm={() => {
        if (!data || preview.isFetching || uncertain || mutation.isPending || (data.sem_abordagem > 0 && !consent)) return;
        mutation.mutate({ filtros: data.filtros, formato: format, gerar_abordagens: consent && data.sem_abordagem > 0, max_geracoes: consent ? data.sem_abordagem : 0 }, {
          onSuccess: (result) => { downloadExport(result.blob, format); setUncertain(false); },
          onError: (error) => { setConsentedAt(null); setUncertain(!(error instanceof ApiError) || error.status === 0 || error.status >= 500 || error.status === 409); },
        });
      }}>
      {preview.isPending ? <Loading /> : preview.error ? <ErrorState error={preview.error} retry={() => void preview.refetch()} /> : data ? <>
        <p>Todos os resultados filtrados, independentemente da página. Arquivo ordenado por score.</p>
        <dl className="export-counts"><div><dt>Elegíveis</dt><dd>{data.elegiveis}</dd></div><div><dt>Bloqueados, excluídos</dt><dd>{data.bloqueados}</dd></div><div><dt>Com abordagem válida</dt><dd>{data.com_abordagem}</dd></div><div><dt>Precisam de geração</dt><dd>{data.sem_abordagem}</dd></div></dl>
        <dl className="block-identifiers"><dt>Busca</dt><dd>{data.filtros.busca || 'Todas'}</dd><dt>Cidade</dt><dd>{data.filtros.cidade || 'Todas'}</dd><dt>Nível</dt><dd>{data.filtros.nivel ?? 'Todos'}</dd><dt>Status</dt><dd>{data.filtros.status_lead || 'Todos'}</dd><dt>Score mínimo</dt><dd>{data.filtros.min_score}</dd></dl>
        {!data.elegiveis ? <p>Nenhum lead elegível para estes filtros.</p> : null}
        {data.sem_abordagem > 0 ? <label className="export-consent"><input type="checkbox" checked={consent} disabled={mutation.isPending || uncertain || preview.isFetching} onChange={(event) => setConsentedAt(event.target.checked ? preview.dataUpdatedAt : null)} /><span>Existem {data.sem_abordagem} leads sem abordagem válida. Autorizo gerar essas abordagens e gravar o cache para concluir esta exportação.</span></label> : null}
        <label className="export-format">Formato<select value={format} disabled={mutation.isPending} onChange={(event) => setFormat(event.target.value as ExportRequest['formato'])}><option value="csv">CSV</option><option value="json">JSON</option></select></label>
      </> : null}
      {mutation.isSuccess ? <p role="status">Arquivo preparado: {mutation.data.count ?? '—'} leads. Download iniciado.</p> : null}
      {mutation.error ? <p className="status-error" role="alert">{mutation.error.message}</p> : null}
      {uncertain ? <button className="button" disabled={preview.isFetching} onClick={async () => { const result = await preview.refetch(); if (result.isSuccess) { setUncertain(false); setConsentedAt(null); mutation.reset(); } }}><RotateCcw size={16} />Verificar prévia antes de repetir</button> : null}
    </ConfirmDialog>
  </>;
}
