import { Link, Navigate, useSearchParams } from 'react-router';
import { ArrowRight, ChevronLeft, ChevronRight, Filter } from 'lucide-react';
import { ErrorState, Loading } from '../components/Feedback';
import { normalizeDiscoveryParams, useDiscovery } from '../queries/opportunity-discovery';
import { OpportunityQuality } from '../features/leads/OpportunityQuality';
import { nextSteps, availability } from '../features/leads/quality-labels';
import { restrictedReview } from '../review-mode';

const qualifications = { nao_avaliada: 'Não avaliada humanamente', sem_decisao_atual: 'Sem decisão atual', confirmada: 'Confirmada', descartada: 'Descartada', insuficiente: 'Insuficiente' };
const families = { revisao_tecnica: 'Revisão técnica', destino_digital: 'Destino digital', manutencao_tecnica_web: 'Manutenção técnica web', sistemas_personalizados: 'Sistemas personalizados', automacao_processos: 'Automação de processos', integracao_sistemas: 'Integração entre sistemas', evolucao_sistema_existente: 'Manutenção/evolução de sistema existente' };
const types: Record<string, string> = { revisao_link_http404: 'HTTP 404 registrado', revisao_destino_sem_url: 'URL ausente', revisao_destino_whatsapp: 'WhatsApp', revisao_destino_social: 'Rede social', revisao_destino_agregador: 'Agregador', revisao_destino_marketplace: 'Marketplace', revisao_destino_subdominio: 'Subdomínio de plataforma', revisao_viewport_mobile: 'Sinal de viewport não identificado' };
Object.assign(types, { levantamento_sistema_sob_medida: 'Necessidade de sistema relatada', levantamento_automacao_tarefa: 'Tarefa repetitiva manual relatada', levantamento_integracao_fluxo: 'Transferência/retrabalho relatado', levantamento_manutencao_evolucao: 'Demanda sobre sistema existente relatada' });

export function OpportunitiesPage() {
  const [raw, setParams] = useSearchParams();
  const params = normalizeDiscoveryParams(raw);
  const query = useDiscovery(params.toString());
  if (raw.toString() !== params.toString()) return <Navigate replace to={`?${params}`} />;
  const data = query.data;
  const services = [...new Map(data?.opcoes.map(item => [item.servico_id, item.servico])).entries()];
  function page(value: number) { const next = new URLSearchParams(params); next.set('pagina', String(value)); setParams(next); }
  return <><header className="page-heading discovery-heading"><h1>Oportunidades</h1>{!restrictedReview() ? <Link className="button" to="/leads"><ArrowRight size={16} />Selecionar empresas para avaliacao local</Link> : null}</header>
    <p className="muted">Somente avaliações persistidas. Empresas não avaliadas não significam ausência de oportunidades. Totais não representam autorização para contato.</p>
    <form className="discovery-filters" key={`${params}:${data ? 'loaded' : 'loading'}`} onSubmit={event => {
      event.preventDefault(); const next = new URLSearchParams();
      new FormData(event.currentTarget).forEach((value, key) => { if (typeof value === 'string' && value) next.set(key, value); });
      setParams(normalizeDiscoveryParams(next));
    }}>
      <label>Serviço<select name="servico" defaultValue={params.get('servico') || ''}><option value="">Todos</option>{services.map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select></label>
      <label>Origem da evidência<select name="origem_evidencia" defaultValue={params.get('origem_evidencia') || ''}><option value="">Todas</option><option value="tecnica">Cadastro técnico local</option><option value="relato_humano">Relato humano declarado</option></select></label>
      <label>Família<select name="familia" defaultValue={params.get('familia') || ''}><option value="">Todas</option>{Object.entries(families).map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select></label>
      <label>Tipo<select name="tipo" defaultValue={params.get('tipo') || ''}><option value="">Todos</option>{data?.opcoes.map(item => <option key={item.tipo} value={item.tipo}>{types[item.tipo] || item.tipo}</option>)}</select></label>
      <label>Qualificação<select name="qualificacao" defaultValue={params.get('qualificacao') || ''}><option value="">Todas</option>{Object.entries(qualifications).map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select></label>
      <label>Próximo passo<select name="proximo_passo" defaultValue={params.get('proximo_passo') || ''}><option value="">Todos</option>{Object.entries(nextSteps).map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select></label>
      <label>Disponibilidade operacional<select name="disponibilidade_operacional" defaultValue={params.get('disponibilidade_operacional') || ''}><option value="">Todas</option>{Object.entries(availability).map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select></label>
      <label>Evento declarado<select name="evento_declarado" defaultValue={params.get('evento_declarado') || ''}><option value="">Todos</option>{Object.entries({ contato_realizado: 'Contato realizado', resposta_recebida: 'Resposta recebida', conversa_comercial: 'Conversa comercial', proposta_apresentada: 'Proposta apresentada', negocio_fechado: 'Fechamento declarado', oportunidade_perdida: 'Perda declarada' }).map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select></label>
      <label>Estado da avaliação<select name="estado" defaultValue={params.get('estado') || 'atual'}><option value="atual">Atuais</option><option value="obsoleta">Históricas / obsoletas</option><option value="todos">Todos</option></select></label>
      <label>Busca<input name="busca" maxLength={200} defaultValue={params.get('busca') || ''} /></label>
      <label>Cidade<input name="cidade" maxLength={200} defaultValue={params.get('cidade') || ''} /></label>
      <label>Ordenação<select name="ordenacao" defaultValue={params.get('ordenacao') || 'recentes'}><option value="recentes">Mais recentes</option><option value="nome_asc">Nome</option></select></label>
      <label>Por página<select name="limite" defaultValue={params.get('limite') || '25'}>{[...new Set([25, 50, 100, Number(params.get('limite') || 25)])].map(n => <option key={n} value={n}>{n}</option>)}</select></label>
      <button className="button" type="submit" disabled={!data || query.isFetching}><Filter size={16} />Aplicar</button>
    </form>
    {query.isPending ? <Loading /> : query.error ? <ErrorState error={query.error} retry={() => void query.refetch()} /> : <>
      {data ? <><p role="status">{data.total} oportunidades · {data.leads_distintos} empresas · Página {data.pagina} de {data.paginas}</p>
        <div className="discovery-results" aria-busy={query.isFetching}>{data.items.length ? data.items.map(item => {
          const context = new URLSearchParams(params); context.set('pagina', String(data.pagina)); context.set('origem', 'oportunidades'); context.set('oportunidade', String(item.oportunidade.id));
          return <section className="discovery-row" key={item.oportunidade.id}><div><h2>{item.nome}</h2><p className="muted">{item.cidade || 'Cidade não informada'} · {types[item.oportunidade.tipo] || item.oportunidade.tipo} · {item.origem === 'relato_humano' ? 'Relato humano declarado' : 'Cadastro técnico local'}</p>
            <p>{item.oportunidade.fato}</p><p className="muted">{item.oportunidade.inferencia}</p><details><summary>Limitações e avaliação #{item.assessment_id}</summary><p>{item.motivo}</p><ul>{item.limitacoes.map(text => <li key={text}>{text}</li>)}</ul><p>{item.criado_em} UTC · {item.rules_version}</p></details></div>
            <div className="discovery-actions"><OpportunityQuality quality={item.qualidade} /><span>{item.estado === 'atual' ? 'Atual' : item.estado === 'incompativel' ? 'Incompatível' : 'Obsoleta'}</span><span>{qualifications[item.qualificacao]}</span><Link className="button" to={`/leads/${encodeURIComponent(item.place_id)}?${context}`}>Examinar evidências<ArrowRight size={16} /></Link></div>
          </section>;
        }) : <p>Nenhuma oportunidade persistida neste recorte.</p>}</div>
        <div className="note-actions"><button className="button" aria-label="Página anterior" disabled={data.pagina <= 1 || query.isFetching} onClick={() => page(data.pagina - 1)}><ChevronLeft size={16} /></button><span>{data.pagina} / {data.paginas}</span><button className="button" aria-label="Próxima página" disabled={data.pagina >= data.paginas || query.isFetching} onClick={() => page(data.pagina + 1)}><ChevronRight size={16} /></button></div>
      </> : null}
    </>}
  </>;
}
