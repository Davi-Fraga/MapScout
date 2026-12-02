# Render + Supabase — viabilidade e plano para decisao

**Aprovacao posterior em30/11/2026:** usuario autorizou adaptacao e testes de
PostgreSQL exclusivamente descartavel/artificial. A decisao de implementacao
abaixo deixou de estar pendente; gates cloud, push, deploy e dados reais continuam
separados. Resultados: [relatorio da adaptacao](POSTGRES_ADAPTACAO_E_VALIDACAO_20261130.md).
O restante deste documento preserva o diagnostico e a proposta originais.

Data:30/11/2026. Investigacao documental e estatica; nenhuma migracao, criacao de
projeto, alteracao do servico ou push executados nesta etapa.

## Objetivo e decisao pendente

Usuario pretende testar restaurantes em Goiania com orcamento estrito R$0 e a
maior amostra que caiba em limites comprovados. Tem conta Supabase, ainda sem
projeto MapScout; existencia da chave Places e API habilitada ainda incerta.

Supabase Free e candidato a armazenamento PostgreSQL externo. NAO e disco remoto
SQLite, e Storage de objetos nao e substituto para filesystem transacional do
banco ativo. Trocar apenas DATABASE_URL quebraria fluxos atuais.

Decisao material a aprovar: adaptar a persistencia para PostgreSQL mantendo
FastAPI/React, autenticacao por cookie e regras comerciais; banco cloud NOVO,
sem importar base pessoal/artificiais. A aprovacao anterior de preparo nao deve
ser interpretada como substituicao automatica da arquitetura SQLite aprovada.

GO para planejar/provar compatibilidade com fixtures; NO-GO atual para conectar
esta versao diretamente ao Supabase ou publicar coleta real por simples push.

## Verificacao efetiva do Render

Painel autenticado inspecionado em leitura no Chrome do operador:

- Servico MapScout, Docker Free, Virginia; URL mapscout.onrender.com.
- Repositorio Davi-Fraga/MapScout, branch main, Dockerfile ./Dockerfile, contexto .
- Ultimo commit publicado bc8320c235c34b253eacc0ce5fe3e6891c8a9ad0.
- Auto-Deploy efetivo On Commit. O autoDeploy:false no YAML local nao mudou esse
  estado. Push em main pode disparar deploy antes da preparacao.
- Nao foram lidos valores de Environment, revelados hooks/segredos ou alteradas
  configuracoes. Nao precisa relinkar o repositorio.

Manter push bloqueado. Antes da publicacao, controlar explicitamente auto-deploy
e confirmar configuracao, commit alvo e rollback; nao confiar so no YAML local.

## Bloqueadores comprovados no codigo

| Area | Arquivos/pontos de adaptacao |
| --- | --- |
| Driver parcial | db/session.py aceita URL postgres e psycopg ja esta no lock, mas isso so estabelece conexao |
| Catalogo SQL | db/opportunity_discovery.py usa json_extract/json_group_array e funcoes op_* |
| Fingerprints e contexto | db/opportunity_sql.py registra op_* somente em sqlite3.Connection; preservar serializacao, datas e true/false/null |
| Transacoes | db/opportunities.py:_escrita usa BEGIN IMMEDIATE; influencia qualificacoes, relatos, eventos e lotes |
| Quota | db/repo.py:reservar_api_call rejeita explicitamente dialect != sqlite |
| Concorrencia | batches/history dependem da mesma reserva para replay, cadeia vigente e UUID entre tabelas |
| Startup/schema | web/app.py prepara schema ao importar; db/migrations.py nao e transferencia SQLite->Postgres |
| Restricao e backups | web/pilot_policy.py exige SQLite nos modos restritos; sqlite_backup.py nao funciona em Postgres |
| Validacao | testes atuais usam SQLite; normalizar URL nao prova suporte PostgreSQL |

Remover BEGIN IMMEDIATE sem substituicao transacional e inseguro. Nao desativar
allowlist, quota, verificacoes de contexto, FKs, autenticacao ou origem para
facilitar a mudanca. Nao adicionar outro scheduler ou conectar React direto ao DB.

## Sequencia de implementacao proposta, somente apos aprovacao especifica

### 1. Prova PostgreSQL descartavel

- [ ] Criar fixture PostgreSQL local exclusiva, com imagem identificada e dados
  artificiais; nao usar projetos/bancos de outras aplicacoes ou contas reais.
- [ ] Escrever testes que demonstram as incompatibilidades acima antes de adaptar.
- [ ] Definir um caminho de persistencia PostgreSQL explicito e a estrategia para
  SQLite local. Nao manter duas regras comerciais; compartilhar detector,
  schemas, projecoes e validadores puros existentes.
- [ ] Adaptar SQL JSON/op_*, parametros e representacao de booleans/datas sem
  invalidar fingerprints/historicos nem transferir filtros para depois de LIMIT.
- [ ] Substituir reserva SQLite por mecanismo transacional PostgreSQL com ordem
  de lock definida, cobrindo quota, UUID, correcao concorrente e barreira de lote.
  Locks de transacao do banco nao constituem coordenacao distribuida dos jobs.

### 2. Integridade, startup e operacao

- [ ] Preparar schema versionado e usuario de execucao com privilegios limitados;
  manter credencial de manutencao separada. Schema aplicativo fora de superficies
  publicas Data API. Sem Supabase Auth, Realtime ou acesso pelo browser ao banco.
- [ ] Adaptar preflight dos modos consulta/qualificacao para PostgreSQL sem relaxar
  allowlist ou aceitar banco ambiguo. Documentar checkpoint de startup e restart.
- [ ] Backup/restore PostgreSQL com ferramenta nativa, destino novo e ensaio
  artificial; nao reutilizar backup SQLite nem migrar base pessoal nesta etapa.
- [ ] Manter worker/replica1 e automacoes automaticas desabilitadas inicialmente.
- [ ] Testar equivalencia de IDs/ordem/filtros/contagens/quality-v1/referencias;
  A->B->A, correcoes/anulacoes, nao heranca humana, blocklist, quota e idempotencia.
- [ ] Medir consulta completa com historico representativo em Postgres. Tempos
  aprovados do SQLite nao certificam a latencia no Free remoto.

### 3. Conta Supabase e Render, depois da prova

- [ ] Criar projeto gratuito exclusivo e vazio apos autorizacao de conta/termos;
  operador fornece senha/segredos privadamente. Nenhum plano/add-on pago.
- [ ] Usar conexao TLS backend->Postgres, preferencialmente session pooler se o
  Render exigir IPv4; confirmar disponibilidade e verificacao de certificado.
- [ ] Configurar DATABASE_URL e credenciais SOMENTE no ambiente do backend.
  Nao colocar senha, service role ou string de conexao no React, Git ou chat.
- [ ] Validar privilegios, superficie Data API e schema nao exposto; nao confiar
  apenas no fato de o projeto ser "privado" no dashboard.
- [ ] Ensaiar persistencia apos restart/redeploy e dump/restore com fixtures cloud
  artificiais, sem dados reais ou atualizacao destrutiva de bases existentes.
- [ ] Suites completas backend/frontend/E2E desktop/mobile, HTTPS/Origin/cookies,
  healthcheck e rollback. Commit/push somente depois do gate verde e controle do
  deploy automatico. Publicacao inicial com dados artificiais e coleta bloqueada.

## Dados reais e custo zero — gates independentes

As politicas e termos Google restringem armazenamento/cache, exportacao e certos
usos em diretorios/produtos publicitarios. A chave valida ou o aceite do operador
nao concede excecao contratual. A regra interna de refresh60dias nao comprova
conformidade. Place ID tem excecao propria; isso nao libera os demais campos,
snapshots derivados, exportacoes ou backups automaticamente.

Antes de coleta: mapear campo->fonte->permissao->retencao->atribuicao, incluindo
historicos e backups. Se o fluxo pretendido nao estiver coberto, escolher fonte
licenciada/adequar o escopo com aprovacao especifica; nao chamar de resolvido por
adicionar checkbox, politica de privacidade ou trocar o provedor do banco.
Nao se emite aqui certificacao juridica.

O field mask atual inclui dados como websiteUri que acionam SKU Enterprise.
Confirmar API, faturamento, SKUs, consumo gratuito restante, projetos que
compartilham a conta e restricoes da chave antes de calcular o teto. Alertas de
orcamento NAO bloqueiam cobranca. Com R$0, manter quota do MapScout0 ate haver
limite seguro comprovado; nao interpretar "maximo" como chamadas ilimitadas.
Comecar com amostra pequena e ampliar so apos conferir recibos/custo. Nenhuma
quantidade gratuita de restaurantes e garantida por esta investigacao.

## Limites dos planos consultados

Supabase Free:500MB de banco, possibilidade de pausa por baixa atividade e
necessidade de backup proprio. Limites da conta e vagas de projetos devem ser
confirmados no dashboard; nenhuma garantia de disponibilidade de producao.
Render Free pode suspender por inatividade/reiniciar; banco remoto evita perda
do SQLite efemero, mas nao impede interrupcao de operacoes em memoria.

## Fontes oficiais verificadas em30/11/2026

- https://supabase.com/pricing
- https://supabase.com/docs/guides/platform/free-project-pausing
- https://supabase.com/docs/guides/platform/backups
- https://supabase.com/docs/guides/database/connecting-to-postgres
- https://render.com/docs/free
- https://developers.google.com/maps/documentation/places/web-service/policies
- https://cloud.google.com/maps-platform/terms (secao3.2.3)
- https://developers.google.com/maps/documentation/places/web-service/text-search
- https://developers.google.com/maps/billing-and-pricing/manage-costs

Auditoria paralela Plato em leitura confirmou os bloqueadores. Nenhum teste novo
executado nesta investigacao; resultados982/268/92+12 pertencem ao corte anterior
e NAO validam PostgreSQL/Supabase. Codigo funcional e recursos cloud preservados.
