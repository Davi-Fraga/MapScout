import { useState } from 'react';
import { Link } from 'react-router';
import { Activity, Play, RotateCcw, LoaderCircle } from 'lucide-react';
import { ApiError } from '../api/client';
import { ErrorState, Loading } from '../components/Feedback';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { useAutomations, useRunAutomation, useSettings, type Routine, type RoutineExecution } from '../queries/settings';

const labels: Record<RoutineExecution['estado'], string> = { executando: 'Executando', concluido: 'Concluído', parcialmente_concluido: 'Parcialmente concluído', ignorado_conflito: 'Ignorado por conflito', falhou: 'Falhou' };
function date(value: string | null) {
  return value ? new Date(/(?:Z|[+-]\d\d:\d\d)$/.test(value) ? value : `${value}Z`).toLocaleString('pt-BR') : 'Desconhecida';
}
function Execution({ data }: { data: RoutineExecution }) {
  return <div className="routine-result"><strong role="status">{labels[data.estado]}</strong><p className="muted">Execução {data.execucao_id} · {data.origem === 'manual' ? 'Manual' : 'Agendada'}</p>
    <dl className="audit-grid"><div className="audit-field"><dt>Início</dt><dd>{date(data.iniciado_em)}</dd></div><div className="audit-field"><dt>Encerramento</dt><dd>{data.encerrado_em ? date(data.encerrado_em) : 'Em andamento'}</dd></div></dl>
    <p>{data.itens_avaliados} avaliados · {data.itens_processados} reanalisados/persistidos · {data.falhas} falhas</p>
    {data.observacao === 'refresh_pendente' ? <p>{data.pendencias} registros antigos encontrados, até o limite da rotina. Refresh Google não implementado; datas preservadas.</p> : data.observacao === 'sem_pendencias' ? <p>Nenhuma pendência encontrada nesta consulta.</p> : data.observacao === 'reanalise' ? <p>Reanálise não comprova recuperação do site.</p> : data.observacao === 'interrompida' ? <p>Execução interrompida. Resultados já persistidos permanecem na base.</p> : data.observacao === 'falha_interna' ? <p>Falha interna. Detalhes técnicos disponíveis somente nos logs do servidor.</p> : null}
  </div>;
}

export function SettingsPage() {
  const settings = useSettings();
  const automations = useAutomations();
  const mutation = useRunAutomation();
  const [confirm, setConfirm] = useState<{ routine: Routine; processo_id: string } | null>(null);
  const [uncertain, setUncertain] = useState(false);
  const data = automations.data;
  const busy = !data || data.operacao_incompativel || mutation.isPending || uncertain || automations.isFetching;
  return <><div className="page-heading"><div><p className="eyebrow">Estado operacional</p><h1>Configurações e automações</h1></div><Link className="button" to="/operacoes"><Activity size={16} />Operações</Link></div>
    <section className="settings-section"><h2>Configurações atuais</h2>{settings.isPending ? <Loading /> : settings.error ? <ErrorState error={settings.error} retry={() => void settings.refetch()} /> : <><div className="table-scroll"><table className="settings-table"><thead><tr><th>Configuração</th><th>Valor</th><th>Origem</th></tr></thead><tbody>{settings.data.items.map((item) => <tr key={item.nome}><th scope="row">{item.nome}</th><td>{new Intl.NumberFormat('pt-BR').format(item.valor)} <span className="muted">{item.unidade}</span></td><td>{({ ambiente: 'Ambiente', padrao: 'Padrão (ambiente ausente/inválido)', codigo: 'Código' } as const)[item.origem]}</td></tr>)}</tbody></table></div><p className="muted">Somente leitura. Sem configuração persistente editável neste painel. Refresh Google não implementado.</p></>}</section>
    <section className="settings-section"><div className="section-heading"><h2>Rotinas existentes</h2><button className="button icon-button" title="Atualizar automações" aria-label="Atualizar automações" disabled={automations.isFetching} onClick={() => void automations.refetch()}><RotateCcw size={17} /></button></div>
      {automations.isPending ? <Loading /> : automations.error ? <ErrorState error={automations.error} retry={() => void automations.refetch()} /> : data ? <><p>Scheduler: <strong>{({ executando: 'Em funcionamento', pausado: 'Pausado no processo', parado: 'Parado' } as const)[data.scheduler_estado]}</strong></p><p className="muted">Resultados conhecidos somente neste processo; não há histórico persistido das rotinas.</p>
        {data.operacao_incompativel ? <p role="status">Operação ou rotina em andamento. Novas execuções temporariamente indisponíveis.</p> : null}
        {data.rotinas.map((routine) => <section className="routine-row" key={routine.id} aria-label={routine.nome}><div className="routine-heading"><h3>{routine.nome}</h3><button className="button" disabled={busy || !routine.registrada || data.scheduler_estado === 'parado'} onClick={() => { mutation.reset(); setConfirm({ routine, processo_id: data.processo_id }); }}><Play size={15} />Executar agora</button></div>
          <dl className="audit-grid"><div className="audit-field"><dt>Agendamento</dt><dd>{!routine.registrada ? 'Não registrado' : routine.pendente_registro ? 'Registro pendente de início' : routine.pausada ? 'Pausado' : 'Registrado'}</dd></div><div className="audit-field"><dt>Intervalo</dt><dd>{routine.intervalo_segundos === null ? 'Desconhecido' : `${routine.intervalo_segundos / 3600} horas`}</dd></div><div className="audit-field"><dt>Próxima execução</dt><dd>{routine.proxima_execucao ? date(routine.proxima_execucao) : 'Não disponível'}</dd></div><div className="audit-field"><dt>Limite</dt><dd>Até {routine.limite} leads por execução</dd></div></dl>
          <div className="routine-executions"><div><h4>Execução em andamento</h4>{routine.execucao ? <Execution data={routine.execucao} /> : <p>Nenhuma execução em andamento.</p>}</div><div><h4>Último resultado conhecido</h4>{routine.ultimo_resultado ? <Execution data={routine.ultimo_resultado} /> : <p>Desconhecido neste processo.</p>}</div></div>
        </section>)}
      </> : null}
    </section>
    {mutation.isPending ? <p role="status"><LoaderCircle className="animate-spin" size={16} />Aguardando conclusão no servidor. Não repita o pedido.</p> : null}
    {mutation.error ? <p className="form-error" role="alert">{mutation.error.message}</p> : null}
    {uncertain ? <div className="routine-uncertain"><p role="alert">Resposta não confirmada. A rotina pode ter concluído no servidor.</p><button className="button" disabled={automations.isFetching} onClick={async () => { const result = await automations.refetch(); if (result.isSuccess && !result.data.operacao_incompativel && !result.data.rotinas.some((routine) => routine.execucao)) { setUncertain(false); mutation.reset(); } }}><RotateCcw size={16} />Verificar estado antes de repetir</button></div> : null}
    <ConfirmDialog open={confirm !== null} title="Confirmar execução manual" pending={mutation.isPending} danger={false} confirmIcon={<Play size={16} />} confirmLabel="Confirmar execução" pendingLabel="Executando..." cancelLabel="Cancelar execução" disabled={busy} onCancel={() => setConfirm(null)} onConfirm={() => {
      if (!confirm || busy) return;
      mutation.mutate({ id: confirm.routine.id, processo_id: confirm.processo_id }, { onSuccess: () => { setConfirm(null); setUncertain(false); }, onError: (error) => { setConfirm(null); setUncertain(!(error instanceof ApiError) || error.status === 0 || error.status >= 500); } });
    }}><p>{confirm?.routine.nome}</p>{confirm?.routine.id === 'conformidade_google' ? <p>Consulta até {confirm.routine.limite} registros antigos. Não acessa Google Places nem renova datas de checagem.</p> : <p>Reanalisa até {confirm?.routine.limite} leads de nível 2. Pode acessar seus sites e persistir evidências existentes. Não comprova recuperação dos sites.</p>}<p>O pedido aguarda a conclusão. Se a resposta se perder, consulte o estado antes de repetir.</p></ConfirmDialog>
  </>;
}
