import { useState } from 'react';
import { Link } from 'react-router';
import { Search, Sparkles, Square, RotateCcw, ChevronRight, LoaderCircle } from 'lucide-react';
import { ApiError } from '../api/client';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { BatchReceipt } from '../features/leads/BatchReceipt';
import { ErrorState, Loading } from '../components/Feedback';
import { useOperationAction, useOperationConfig, useOperations, useScan, type Operation } from '../queries/operations';

const statusLabels: Record<Operation['status'], string> = { idle: 'Sem operacao manual', running: 'Executando', completed: 'Concluido', partially_completed: 'Parcialmente concluido', failed: 'Falhou', cancelled: 'Cancelado', paused_quota: 'Teto diario atingido' };
const categories = [['Dentista', 'dentista'], ['Estética', 'clinica de estetica'], ['Advogado', 'advogado'], ['Contabilidade', 'contabilidade'], ['Pet Shop', 'pet shop'], ['Imobiliária', 'imobiliaria']] as const;
const cities = [['Campinas', 'SP'], ['São Paulo', 'SP'], ['Rio de Janeiro', 'RJ'], ['Belo Horizonte', 'MG'], ['Curitiba', 'PR'], ['Santos', 'SP'], ['Goiânia', 'GO']] as const;
function date(value: string | null) {
  return value ? new Date(value.endsWith('Z') || /[+-]\d\d:\d\d$/.test(value) ? value : `${value}Z`).toLocaleString('pt-BR') : 'Nao disponivel';
}

export function OperationsPage() {
  const query = useOperations();
  const config = useOperationConfig();
  const mutation = useOperationAction();
  const [cancelOpen, setCancelOpen] = useState(false);
  const [cancelId, setCancelId] = useState<string | null>(null);
  const [uncertain, setUncertain] = useState(false);
  const [selected, setSelected] = useState<number | null>(null);
  const detail = useScan(selected);
  const data = query.data;
  const operation = data?.operacao;
  const busy = !!operation?.ativa || !!operation?.monitor_ativo || mutation.isPending || uncertain || query.isFetching;

  function act(path: string, body: Parameters<typeof mutation.mutate>[0]['body']) {
    mutation.mutate({ path, body }, {
      onSuccess: () => { setCancelOpen(false); setUncertain(false); },
      onError: (error) => { setCancelOpen(false); setUncertain(!(error instanceof ApiError) || error.status === 0 || error.status >= 500); },
    });
  }

  return <><div className="page-heading"><div><p className="eyebrow">Operacao da base</p><h1>Operacoes</h1></div><button className="button icon-button" title="Atualizar estado" aria-label="Atualizar estado" disabled={query.isFetching} onClick={() => void query.refetch()}><RotateCcw size={18} /></button></div>
    <BatchReceipt />
    {query.isPending ? <Loading /> : query.error ? <ErrorState error={query.error} retry={() => void query.refetch()} /> : data && operation ? <>
      <section className="operation-current"><div className="section-heading"><h2>{operation.tipo === 'varredura' ? 'Varredura' : operation.tipo === 'enriquecimento' ? 'Enriquecimento' : 'Estado atual'}</h2><strong role="status">{operation.cancelamento_solicitado && operation.ativa ? 'Cancelando' : statusLabels[operation.status]}</strong></div>
        <p>{operation.mensagem}</p>
        {operation.ativa ? operation.total > 0 ? <><progress aria-label="Progresso da operacao" max={100} value={operation.porcentagem} /><p>{operation.progresso_atual} / {operation.total} · {operation.porcentagem}%</p></> : <progress aria-label="Progresso indeterminado" /> : null}
        <dl className="audit-grid"><div className="audit-field"><dt>Inicio</dt><dd>{date(operation.iniciado_em)}</dd></div><div className="audit-field"><dt>Encerramento</dt><dd>{date(operation.encerrado_em)}</dd></div></dl>
        {Object.entries(operation.detalhes).length ? <dl className="operation-summary">{Object.entries(operation.detalhes).map(([key, value]) => <div key={key}><dt>{({ categoria: 'Categoria', cidade: 'Cidade', novos: 'Novos', total_bruto: 'Resultados', chamadas: 'Tentativas HTTP', enriquecidos: 'Diagnosticados', total: 'Total' } as Record<string, string>)[key] || key}</dt><dd>{String(value ?? 'Nao disponivel')}</dd></div>)}</dl> : null}
        {operation.monitor_ativo ? <p>Rotina de manutenção em execução. Início manual temporariamente indisponível.</p> : null}
        {operation.pode_cancelar ? <button className="button" disabled={mutation.isPending} onClick={() => { setCancelId(operation.execucao_id); setCancelOpen(true); }}><Square size={16} />Solicitar cancelamento</button> : null}
        {!operation.ativa && operation.execucao_id ? <Link className="button" to="/leads"><ChevronRight size={16} />Ver empresas</Link> : null}
      </section>
      <section className="operation-quota"><h2>Google Places</h2><p><strong>{data.quota.chamadas_hoje}</strong> / {data.quota.teto_diario} tentativas no dia UTC {data.quota.dia_utc} · {data.quota.restantes} restantes · {data.quota.rate_limit_rps} req/s</p></section>
      <section className="operation-forms"><form onSubmit={(event) => { event.preventDefault(); const form = new FormData(event.currentTarget); act('/varreduras', { categoria: String(form.get('categoria')), cidade: String(form.get('cidade')), lat: form.get('lat') ? Number(form.get('lat')) : null, lng: form.get('lng') ? Number(form.get('lng')) : null, raio_km: Number(form.get('raio_km')), passo_m: Number(form.get('passo_m')) }); }}>
        <h2>Nova varredura</h2><div className="operation-fields"><label>Categoria<input name="categoria" required maxLength={200} defaultValue="dentista" disabled={busy} /></label><label>Cidade<input name="cidade" required maxLength={200} defaultValue="Campinas" list="operation-cities" disabled={busy} /></label><label>Raio (km)<input name="raio_km" type="number" required min={1} max={25} defaultValue={5} disabled={busy} /></label><label>Passo da celula (m)<input name="passo_m" type="number" required min={100} max={50000} defaultValue={1000} disabled={busy} /></label></div>
        <div className="scan-presets" role="group" aria-label="Presets de categoria">{categories.map(([label, value]) => <button className="preset-button" type="button" key={value} disabled={busy} onClick={(event) => { const field = event.currentTarget.form?.elements.namedItem('categoria'); if (field instanceof HTMLInputElement) { field.value = value; field.focus(); } }}>{label}</button>)}</div>
        <div className="scan-presets" role="group" aria-label="Presets de cidade">{cities.map(([name, uf]) => <button className="preset-button" type="button" key={name} disabled={busy} onClick={(event) => {
          const form = event.currentTarget.form;
          const city = config.data?.cidades.find((item) => item.nome === name && item.uf === uf);
          for (const [fieldName, value] of [['cidade', name], ['lat', city ? String(city.lat) : ''], ['lng', city ? String(city.lng) : '']]) {
            const field = form?.elements.namedItem(fieldName); if (field instanceof HTMLInputElement) field.value = value;
          }
          const field = form?.elements.namedItem('cidade'); if (field instanceof HTMLInputElement) field.focus();
        }}>{name}/{uf}</button>)}</div>
        <details><summary>Centro manual</summary><div className="operation-fields"><label>Latitude<input name="lat" type="number" min={-90} max={90} step="any" disabled={busy} /></label><label>Longitude<input name="lng" type="number" min={-180} max={180} step="any" disabled={busy} /></label></div></details>
        <datalist id="operation-cities">{config.data?.cidades.map((city) => <option key={`${city.nome}-${city.uf}`} value={city.nome}>{city.uf}</option>)}</datalist>
        <button className="button primary" disabled={busy || data.quota.restantes === 0}>{mutation.isPending && mutation.variables.path === '/varreduras' ? <><LoaderCircle className="animate-spin" size={16} />Iniciando varredura...</> : <><Search size={16} />Iniciar varredura</>}</button>
      </form><form onSubmit={(event) => { event.preventDefault(); const form = new FormData(event.currentTarget); act('/enriquecimentos', { limite: form.get('limite') ? Number(form.get('limite')) : null, concorrencia: Number(form.get('concorrencia')) }); }}>
        <h2>Enriquecer pendentes</h2><div className="operation-fields"><label>Limite de leads<input name="limite" type="number" min={1} step={1} disabled={busy} /></label><label>Concorrencia<input name="concorrencia" type="number" min={1} max={20} defaultValue={5} disabled={busy} /></label></div><button className="button primary" disabled={busy}>{mutation.isPending && mutation.variables.path === '/enriquecimentos' ? <><LoaderCircle className="animate-spin" size={16} />Iniciando enriquecimento...</> : <><Sparkles size={16} />Iniciar enriquecimento</>}</button>
      </form></section>
      {config.error ? <ErrorState error={config.error} retry={() => void config.refetch()} /> : null}
      {config.data?.zonas.length ? <section className="operation-quota"><h2>Zonas recentes</h2><ul>{config.data.zonas.map((zone, index) => <li key={index}>{zone.cidade} · {zone.categoria} · {zone.total_encontrados} leads</li>)}</ul></section> : null}
      <section className="results operation-history"><div className="section-heading"><h2>Varreduras registradas</h2></div>{data.varreduras.length ? <div className="table-scroll"><table><thead><tr><th>Busca</th><th>Estado</th><th>Inicio</th><th>Total</th></tr></thead><tbody>{data.varreduras.map((scan) => <tr key={scan.id}><td><button className="company-link" onClick={() => setSelected(scan.id)}>{scan.query}</button></td><td>{scan.execucao_ativa ? 'Executando neste processo' : scan.estado === 'running' ? 'Sem execucao ativa neste processo' : scan.estado === 'pending' ? 'Registro pendente, sem execucao ativa' : statusLabels[scan.estado as Operation['status']] || scan.estado}</td><td>{date(scan.iniciado_em)}</td><td>{scan.total_encontrado}</td></tr>)}</tbody></table></div> : <p>Nenhuma varredura registrada.</p>}</section>
      {selected !== null ? <section className="operation-current"><div className="section-heading"><h2>Varredura #{selected}</h2><button className="button" onClick={() => setSelected(null)}>Fechar detalhe</button></div>{detail.isPending ? <Loading /> : detail.error ? <ErrorState error={detail.error} retry={() => void detail.refetch()} /> : detail.data ? <><p>{detail.data.query} · {detail.data.cidade}</p><p>{detail.data.execucao_ativa ? 'Execucao ativa neste processo' : 'Registro persistido; sem execucao ativa neste processo'}</p><p>{detail.data.total_processado} celulas processadas · {detail.data.total_encontrado} resultados</p><p>Inicio: {date(detail.data.iniciado_em)} · Encerramento: {date(detail.data.concluido_em)}</p>{detail.data.erro ? <p role="alert">{detail.data.erro}</p> : null}</> : null}</section> : null}
    </> : null}
    {mutation.isPending ? <p role="status">Solicitando operacao...</p> : null}
    {mutation.isSuccess ? <p role="status">Pedido confirmado pelo backend.</p> : null}
    {mutation.error ? <p role="alert" className="form-error">{mutation.error.message}</p> : null}
    {uncertain ? <button className="button" disabled={query.isFetching} onClick={async () => { const result = await query.refetch(); if (result.isSuccess) { setUncertain(false); mutation.reset(); } }}><RotateCcw size={16} />Verificar estado antes de repetir</button> : null}
    <ConfirmDialog open={cancelOpen} title="Solicitar cancelamento" pending={mutation.isPending} pendingLabel="Solicitando..." confirmLabel="Solicitar cancelamento" onCancel={() => setCancelOpen(false)} onConfirm={() => { if (cancelId) act(`/operacoes/${encodeURIComponent(cancelId)}/cancelamento`, { confirmar: true }); }}><p>A celula em andamento termina antes de encerrar a varredura. Resultados ja salvos permanecem na base.</p></ConfirmDialog>
  </>;
}
