# Supabase — ensaio cloud artificial

Data: 01/12/2026. Escopo autorizado: projeto Free exclusivo, dados artificiais,
preparo do Render e correções estritamente necessárias à compatibilidade.
Orçamento R$0. Nenhum commit, push, deploy público, coleta ou dado real.

## Resultado operacional comprovado

- Projeto **mapscout-artificial**, ref **udofnqkcfllkyipsibrz**, organização
  mmsxdev's Org, Free, região us-east-1. Cotação do conector: amount0/mês.
  PostgreSQL17.12, ACTIVE_HEALTHY. Não houve upgrade, add-on ou branching pago.
- O usuário confirmou autorização de uso da conta do sócio; o painel Supabase
  próprio foi acessado no Brave. A diferença entre contas deixou de ser bloqueio.
- SSL enforcement habilitado e confirmado no painel. Data API desabilitada e
  salva. CA oficial obtida pelo link do próprio projeto; conexões reais com
  sslmode=verify-full e TLS confirmado pelo cliente, sem aceitar certificado
  arbitrário nem reduzir a política para require.
  Teste negativo real com uma CA artificial não relacionada: certificado
  rejeitado por verify-full. Nenhuma conexão sem TLS foi usada para contornar.
- Endpoint session IPv4: aws-2-us-east-1.pooler.supabase.com:5432, banco postgres.
  Schema exclusivo mapscout_app, não exposto ao frontend. React continua REST,
  cookie HttpOnly e contratos Pydantic/OpenAPI; nenhuma conexão Supabase no JS.
- Papéis próprios maintenance/runtime, senhas aleatórias somente em diretório
  privado externo com ACL do operador. Sem superuser/createdb/createrole,
  NOINHERIT; runtime sem memberships. Nenhuma credencial existente foi extraída.
- Bootstrap explícito no schema vazio; preflight posterior somente em leitura,
  inclusive depois de dispose/reconexão. Nenhuma importação contra banco pessoal.
- Uso real do catálogo e detalhe no browser contra esse banco cloud, em um
  Uvicorn privado loopback/HTTPS, um worker, lifespan off e modos restritos.
  Scheduler/coleta/monitor/enriquecimento/geração/exportação não iniciados.
- Render do repositório Davi-Fraga/MapScout: serviço Docker Free, branch main,
  versão antiga bc8320c. Auto-Deploy alterado de On Commit para **Off**, salvo
  e confirmado no controle desabilitado. Manual Deploy não acionado;
  Environment/secrets do serviço não foram abertos ou alterados.

## Correções e falhas preservadas

1. **Search path pelo pooler:** options=-csearch_path foi ignorado pelo Supavisor.
   O preflight recusou o schema padrão antes do bootstrap. ALTER ROLE ... IN
   DATABASE ... SET search_path configurou os dois papéis; conexões próprias
   ociosas foram renovadas e novas conexões comprovaram exatamente
   [mapscout_app, pg_catalog]. Nenhuma flexibilização do preflight.
2. **Default privileges:** tentativa administrativa em nome do proprietário
   falhou42501 e foi revertida. Grants/revogações foram aplicados pelo verdadeiro
   proprietário, usando deploy/postgres_runtime.sql. Não se elevou o runtime.
   anon/authenticated/service_role sem USAGE/CREATE no schema ou acesso ao
   marcador. Runtime sem CREATE/DELETE/TRUNCATE/escrita no marcador; UPDATE
   também revogado nas tabelas de auditoria append-only. Cinco tentativas reais
   indevidas negadas42501. Setval pela conta runtime foi negado na primeira
   cópia de fixtures e a transação revertida; cópia refeita com maintenance.
3. **Reserva após flush:** revisão independente identificou que new/dirty/deleted
   vazios não provam ausência de escrita após flush. Dois testes RED reproduziram
   a fragilidade. A reserva agora consulta pg_current_xact_id_if_assigned e
   recusa descartar transação que já recebeu escrita. Mantém lock/snapshot e
   regras comerciais. Oito testes focais passaram após a correção.
4. **Conexões:** primeiro E2E consulta falhou2/2 com503; logs mostraram limite de
   cinco conexões runtime ultrapassado pelo pool padrão5+overflow10. Aplicação
   PostgreSQL inicialmente usou pool3, overflow0; papel runtime limitado a15,
   maintenance5. O E2E completo depois revelou que três era insuficiente no
   fluxo operacional. Ajuste final pool5, overflow0, dentro do mesmo orçamento.
   Seis E2E focais Kanban/lote passaram38,4s. Teste ocupa as cinco conexões e
   exige TimeoutError da sexta tentativa dentro
   do worker, depois comprova nova aquisição após liberação explícita. Isso não
   comprova recuperação HTTP sob saturação. Sem novo pooler, fila ou réplica.
   A primeira rodada PostgreSQL geral interrompida e seus erros ficaram
   preservados; a matriz completa foi repetida e passou após o último ajuste.
5. **Espera no E2E cloud:** primeira qualificação passou desktop e falhou mobile
   na espera padrão5s, apesar de POST200 e leitura posterior registrada. Rerun
   usa expect15s somente com MAPSCOUT_CLOUD_ARTIFICIAL=1; o padrão permanece5s.
   Timeout total do teste cloud180s, sem alterar timeouts/retry da aplicação.
   Rodada seguinte passou2/2 em54,642s. As falhas originais foram preservadas.
6. **Runbook:** pg_restore agora exige --dbname explícito e verifica destino e
   código de saída. Sem essa opção o utilitário só emitia SQL.

## Amostra e equivalência

Reutilizado scripts/seed_piloto_artificial.py em SQLite novo privado: 32 casos
artificiais técnicos e dois humanos, 34 oportunidades. Inclui score0, contexto
obsoleto, blocklist, correção humana sem nova avaliação, histórico e texto XSS.
Não é nova amostra comercial nem cobertura cloud dos12 tipos: estes continuam
cobertos pelos testes de equivalência locais.

Cópia por mecanismo de fixture existente, preservando IDs, autores, timestamps
e referências. Quatro consultas completas comparadas antes das revisões E2E:
catálogo, página2, filtro seletivo e histórico humano: DTOs exatamente iguais
entre SQLite e Supabase. Os POSTs E2E acrescentaram somente declarações humanas
artificiais; não houve evento comercial, mutação CRM ou mensagem automática.

Jornada real desktop/mobile, consulta com pool3: **2/2**, 32,237s;
qualificação com pool3: **2/2**, 54,642s. Repetição após último ajuste pool5:
consulta **2/2**, 31,122s; qualificação **2/2**, 50,342s.
Login, catálogo/filtro/página2, detalhe/refresh/retorno,
qualificação explícita, persistência/histórico, logout e401; operação proibida
403, XSS não executado, nenhum request externo do browser, sem links de contato
ou leitura operacional fora da allowlist. Processos privados encerrados pelo
harness após cada rodada. Reinício da aplicação/reconexão comprovados; **restart
administrativo do banco gerenciado não foi executado**.

Smoke HTTPS adicional contra a aplicação privada e o Supabase reais, somente
com credenciais/fixtures artificiais: sessão401 antes do login, Origin externo
403 no login/logout, login200, sessão/catálogo200, cookie Secure/HttpOnly/Lax,
sessão preservada após logout negado, header de override403, legado/status/
geração403, logout204 e sessão401 depois. Não escreve decisões nem cria eventos.
Esse transporte é Uvicorn HTTPS privado, **não o proxy do Render**.

## Backup e recuperação reais

pg_dump17.12 em imagem oficial fixada por digest, TLS verify-full, identidade
maintenance; formato custom somente mapscout_app, sem owner/ACL, sem senha na
linha de comando. Backup externo privado, sem dados reais:

SHA256: 6d657a36626ab13ffeb05fd34bf513dc79bc10dd9b6a5f90224e21d9c82e4863

Restauração nativa em PostgreSQL17 novo e descartável, banco
mapscout_restore_cloud, porta127.0.0.1:15438, volume exclusivo e label verificada.
pg_restore --dbname explícito, --exit-on-error --single-transaction, sem --clean.
Comparação exata de todas as linhas das tabelas dos modelos com baseline do
backup: IDs/autoria/datas/contextos preservados. Marcador v2 aceito sem regravação.
O backup precede os POSTs E2E; não é alegado como cópia das revisões posteriores.
Após parar/iniciar esse container próprio, preflight e comparação das15 tabelas
dos modelos passaram novamente, com34 empresas e todas as linhas iguais ao
baseline. A primeira checagem adicional usou str(datetime), diferente do
isoformat do baseline; ajustado somente o comparador descartável para usar a
mesma serialização. Nenhum registro/marcador foi modificado para obter igualdade.
O restore cloud ativo ou sobre banco pessoal não foi feito. ACLs devem ser
reaplicadas pelo proprietário antes de usar qualquer destino recuperado.

## Medições cloud — não são aceitação de desempenho em produção

Primeira rodada com pool3: Windows até pooler us-east-1, 34 oportunidades,
36 revisões humanas artificiais, três leituras completas por
recorte, serialização/hidratação incluídas, conexão previamente aberta. Cada
leitura executou em transação READ ONLY; comandos capturados: SET e WITH, sem
DDL/DML. Nenhum detector ou geração. Duração do procedimento completo66,425s,
incluindo preflight, consultas auxiliares e reconexão, não só os12 recortes.

| Recorte | Total | Mediana ms | Mínimo–máximo ms |
|---|---:|---:|---:|
| Todos, primeira página | 34 | 1796,33 | 1285,73–3263,11 |
| Segunda página | 34 | 1172,11 | 1158,95–1331,68 |
| Família humana | 2 | 1447,08 | 1129,69–1672,87 |
| Filtro vazio | 0 | 1160,90 | 1131,54–1586,62 |

Repetição após o último ajuste pool5 e os POSTs finais (34 oportunidades,
38 revisões artificiais), mesmas consultas completas e transações READ ONLY:

| Recorte | Total | Mediana ms | Mínimo–máximo ms |
|---|---:|---:|---:|
| Todos, primeira página | 34 | 1287,63 | 1129,30–1507,75 |
| Segunda página | 34 | 1107,80 | 1106,18–1144,57 |
| Família humana | 2 | 1135,40 | 1125,27–1152,14 |
| Filtro vazio | 0 | 1120,97 | 1107,83–1145,94 |

Procedimento final57,312s incluindo preflight/reconexão. Não é comparação
pareada de otimização: histórico e carga concorrente do host mudaram entre
rodadas. As duas evidências foram preservadas; não atribuir a diferença ao pool.

**Todos acima500ms.** A referência SQLite do Corte7 e sua exceção para três
filtros vazios não são transferidas ao cloud. Medição pequena e não pareada com
um backend na região do Render: mistura RTT, pooler e trabalho da consulta.
Não identifica isoladamente a causa nem certifica escala/concorrência. Sem nova
otimização, índice ou cache neste corte. Timeout efetivo observado no papel:
statement_timeout2min; lock_timeout0 e idle_in_transaction_session_timeout0.
São limitações operacionais a avaliar antes de carga/publicação.

## Validação geral final

Make indisponível neste host: executados diretamente os comandos equivalentes
do make check com o Python3.12 e dependências congeladas já preparados.

- Ruff e format: aprovados217 arquivos.
- Mypy completo: aprovado137 arquivos.
- Pytest completo final após pool5:1077 aprovados, incluindo95 PostgreSQL,
  sem skips. Aviso preexistente de depreciação Starlette/httpx; sem upgrade.
- ESLint/TypeScript/types:check: aprovados. A primeira invocação de types:check
  faltou PYTHONPATH e falhou antes de gerar contrato; repetida com src correto.
- Vitest:268 aprovados,24 arquivos. Build React aprovado.
- Docker build real final aprovado, dependências frozen e imagens fixadas;
  runtime final sem Node. Linux/Python3.12.15/UID10001, pool5 e preflight de
  conexão real ao cloud com TLS comprovados. Image ID final:
  sha256:145e8c13c4f4aaecf7b2133455750f6d39b9cdddebee47df0bee88e0ccc16454.
- Matriz Playwright geral final:184/184 aprovados, desktop/mobile, sem retries.
  PostgreSQL/legado46 em3,1min; PostgreSQL/React46 em2,6min; SQLite/legado46
  em2,2min; SQLite/React46 em2,2min. Cada rodada usa schema/banco descartável
  próprio e o mesmo build estável. Simulações operacionais em preview, sem
  chamadas reais à Places/sites. Não é deploy nem execução no Render.
- Revisão independente Planck: riscos iniciais tratados; revisão estática final
  do teste do pool e configuração de espera sem achados concretos restantes.
- Segunda revisão independente Hume: SQL síncrono nos caminhos operacionais
  async pode bloquear o event loop sob saturação do pool. Pool5 é mitigação da
  carga testada, não correção desse mecanismo. Sem vazamento permanente de
  conexão identificado no caminho revisado. Tratar/ensaiar saturação HTTP é gate
  antes de publicar operações irrestritas, mesmo que E2E funcional fique verde.

## Evidências e preservação

Diretório privado externo mapscout-cloud-20261201: manifesto artificial,
comparações DTO, JSON de medições, resultados/logs/screenshots E2E, backup e
baseline. Credenciais, chaves TLS e dumps não entram no Git/chat/frontend.
Varredura de333 arquivos publicáveis/versionáveis contra os quatro segredos
artificiais gerados: nenhuma ocorrência. Não é auditoria de todos os segredos
históricos; .env e bancos existentes não foram lidos.
Novos containers de ferramenta sem mounts de outros projetos; volumes próprios
preservados. PostgreSQL17 de restauração parado após conferir ownership, com
volume e arquivo de backup preservados; nenhum volume foi excluído.
PostgreSQL16 auxiliar de testes também parado depois dos184 E2E, com label,
rede e volume próprios preservados. Nenhum container de outro projeto alterado.
Instância anterior https://localhost:11443/app permanece intacta,
com sua imagem e SQLite anteriores, sem migração silenciosa para o Supabase.

## Gates restantes

1. Não houve deploy nem configuração dos secrets/runtime no Render. Validar
   origem/forwarded headers/HTTPS/cookies e operação real nesse host ainda é gate.
   render.yaml histórico indica Oregon, enquanto o serviço existente observado
   está em Virginia; não reaplicar blueprint sem reconciliar essa diferença.
   Não habilitar coleta/enriquecimento enquanto persistir o risco de bloqueio
   do event loop identificado na revisão Hume. A correção exige separar o SQL
   síncrono da admissão/agendamento no loop e teste de saturação; não se fez essa
   refatoração operacional neste ensaio cloud restrito.
2. Revisar diff publicável, arquivos operacionais e exclusões; aprovação própria
   de commit/push/deploy. Auto-deploy está Off, mas isso não é autorização de push.
3. Definir manifesto e rollback de artefato/schema. O restore local17 está provado;
   não se afirma restore/restart do serviço gerenciado ou restore de dados reais.
4. APIs externas, legitimidade das fontes e quota gratuita seguem pendentes.
   Nenhuma chave Places foi consultada ou confirmada; coleta permanece inativa.
5. Não há certificação de isolamento de egress, disponibilidade Free, capacidade
   em produção ou uso comercial. Pausa/reconexão gerenciada e limites do plano
   precisam de critérios operacionais próprios. Nenhum produto pago contratado.

## Arquivos principais deste corte

- src/mapscout/db/transactions.py: proteção de escrita já enviada antes da reserva.
- src/mapscout/db/session.py: pool PostgreSQL limitado, sem overflow.
- tests/test_postgres_transactions.py e tests/test_postgres_environment.py:
  regressões de flush/Core DML e saturação/retorno de conexão.
- scripts/validate_supabase_artificial.py: harness exclusivo para o projeto e
  manifesto artificiais, credenciais backend separadas do ambiente do browser.
- frontend/playwright.piloto.config.ts: prazo de expect cloud explicitamente
  identificado, sem mudar frontend funcional ou retry.
- deploy/postgres_runtime.sql e deploy/POSTGRES.md: ACLs e operação/recuperação.
- ROADMAP.md e este relatório: resultados e gates. Mudanças anteriores da
  adaptação PostgreSQL permanecem no diff e não são atribuídas só a este corte.

**Parecer final: GO para encerrar o ensaio cloud artificial restrito e a
preparação comprovada. NO-GO para publicação operacional irrestrita e dados
reais.** Suites funcionais verdes não encerram o risco de saturação identificado.

Próxima sequência mínima: correção pontual da espera SQL no event loop e teste
de saturação/recuperação; revisar artefato publicável e configuração Render
(CA, secrets, worker, automações, região, origem e rollback); somente com
autorização correspondente realizar push/deploy inicial artificial e validar
esse host. Uso real continua condicionado à fonte/quota R$0. Nenhuma dessas
etapas pendentes foi declarada executada ou autorizada por este parecer.

Fontes oficiais consultadas nesta etapa:
- https://supabase.com/docs/guides/database/connecting-to-postgres
- https://supabase.com/docs/guides/platform/ssl-enforcement
- https://supabase.com/changelog.md
