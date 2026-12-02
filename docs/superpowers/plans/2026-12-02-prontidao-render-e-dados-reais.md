# Prontidão operacional e publicação artificial no Render — plano

> Plano aprovado pelo usuário em02/12/2026; execução em andamento por subagentes
> coordenados pelo arquiteto principal. Aprovação cobre as ações condicionais
> da tabela de autorização, não dados reais ou flexibilização de segurança.

**Objetivo:** resolver o bloqueador de concorrência, preparar o artefato e
validar uma publicação artificial autenticada; produzir uma decisão separada
sobre a viabilidade do primeiro uso real com orçamento R$0.

**Arquitetura:** preservar FastAPI/React, SQLModel síncrono e SQLite/PostgreSQL.
Executar unidades completas de I/O síncrono fora do event loop, mantendo a
coordenação operacional e o agendamento no TaskManager existente. Render serve
o build estático, um worker/uma réplica; Supabase exclusivo já preparado.

**Stack:** Python3.12, FastAPI, SQLModel/SQLAlchemy, psycopg, Uvicorn, React/Vite,
TanStack Query, PostgreSQL17 gerenciado, SQLite, Playwright.

**Referências:** CLAUDE.md; AGENTS.md; docs/SUPABASE_ENSAIO_CLOUD_20261201.md;
deploy/POSTGRES.md; docs/DEPLOY_RENDER_SUPABASE_VIABILIDADE_E_PLANO.md.

## Restrições globais

- A execução começou após aprovação explícita. Preservar os gates antes de
  commit/push, configuração externa e publicação artificial.
- Preservar contratos, regras, quality-v1, score, snapshots, autoria, histórico,
  idempotência, blocklist, modos consulta/qualificacao e handlers legados.
- Nenhuma fila, scheduler paralelo, nova família, feature comercial ou Corte8.
- Não ler/editar .env, bancos pessoais ou credenciais existentes. Segredos
  aprovados somente por ambiente/canal privado; nunca no Git, JS ou chat.
- Orçamento R$0: sem upgrade, add-on, recurso pago ou chamada exploratória à API.
- Preservar instância localhost:11443 e recursos de outros projetos.
- git pull origin main --ff-only antes de trabalho; preservar o diff existente.
- make check verde antes de commit/push. Se make estiver indisponível, registrar
  e executar os comandos equivalentes completos com o ambiente já preparado.

## Revisão independente do plano

- Socrates: publicação inicial consulta, serviço Virginia já existente, CA e
  runtime privados, bootstrap ausente, rollback compatível com PostgreSQL.
- Nietzsche: aprovação operacional não resolve fonte/licença/custo; quota
  ausente/inválida atualmente pode retornar500, portanto a configuração
  artificial deve falhar fechada antes de disponibilizar operações.
- Decisão do arquiteto: incorporar ambos. O aceite de dados reais é independente
  do aceite de software, e um resultado negativo nesse gate não será mascarado.

## Foco de revisão

1. Pool saturado: manter o loop responsivo; não ampliar pool/timeouts para verde.
2. Desconexão/cancelamento durante uma thread: não liberar admissão enquanto
   ainda houver escrita em andamento; confirmar commit/rollback e recibo.
3. Sessão/ORM: criação, uso e fechamento na mesma unidade de trabalho; retornar
   dados materializados, sem transportar Session ou lazy loads entre threads.
4. Configuração incompleta: não cair em SQLite efêmero, scheduler habilitado,
   quota500 ou SSL sem verificação no perfil de publicação artificial.
5. Rollback: o SHA antigo do Render não é automaticamente compatível com o
   novo banco; falha de compatibilidade exige suspensão, não restauração cega.

## 1. Correção focal de concorrência

**Arquivos de referência/possível alteração:** src/mapscout/tasks/manager.py,
tasks/opportunity_batch.py, tasks/scheduler.py, collect/runner.py,
collect/orcamento.py, web/operacoes.py, web/oportunidades.py, web/app.py e
db/session.py. Alterar apenas caminhos cuja execução síncrona no loop seja
demonstrada. Repositórios mantêm as regras e transações existentes.

- [x] Reproduzir com PostgreSQL descartável e dados artificiais a espera HTTP
  com as cinco conexões ocupadas, observando entrada real no pool e finalização
  das dependências. Guardar evidência RED antes da mudança.
- [x] Mapear admissão, lote, scheduler, coleta simulada e persistência dos
  caminhos async; localizar aquisição/espera/fechamento de cada sessão.
- [x] Extrair unidades síncronas completas para execução em thread pelo padrão
  já utilizado no lote; atualizar chamadores REST e legados correspondentes.
  Preservar exclusão antes do primeiro await, agendamento único no loop,
  efeitos explícitos e ausência de retry automático.
- [x] Tratar falhas transitórias pelo padrão de erro existente, sem resultado
  otimista nem POST repetido após perda de resposta. Não criar idempotência
  paralela para operações que já têm recibo/identidade.
- [x] Testar saturação e liberação com eventos/barreiras determinísticos:
  health responde em até2s no ambiente local controlado enquanto o banco está
  ocupado; a operação conclui após liberação ou falha dentro do timeout de
  aquisição vigente mais5s de margem de teste. Não aumentar esse timeout.
- [x] Provar ausência de execução duplicada, liberação após falha/cancelamento,
  histórico/idempotência preservados e recuperação por nova requisição.

**Aceite:** teste RED/GREEN de responsividade HTTP, não só da sexta conexão;
nenhuma Session atravessando threads; pool5/overflow0 e um worker mantidos.

## 2. Configuração artificial segura e validação completa

**Arquivos:** config/startup existentes, render.yaml, Dockerfile e documentação
de deploy; testes de configuração/concorrência, E2E existentes e de regressão.

- [x] Fazer o preflight do perfil artificial exigir banco/schema explícitos,
  TLS verify-full/CA correta, autenticação própria, modo consulta, lifespan off,
  automações desabilitadas e quota efetiva0. Ausência/inconsistência deve impedir
  essa implantação. Não redefinir silenciosamente padrões de outros perfis.
- [x] Provar quota0 sem HTTP; configuração ausente/vazia/inválida recusada pelo
  preflight artificial, sem fallback500. Nenhuma chave Places/OpenAI no runtime.
- [x] Reexecutar Ruff/format/Mypy/Pytest e ESLint/TypeScript/types/Vitest/build
  após a última alteração de código.
- [x] Reexecutar Playwright completo desktop/mobile em SQLite/PostgreSQL e
  entradas legado/React. Build estável durante as quatro rodadas.
- [ ] Revalidar a imagem final não privilegiada e o ensaio artificial cloud,
  sem repetir experimentos de publicação de rede Docker Desktop.
- [x] Revisor independente examina concorrência, cancelamento e o diff final.

**Aceite:** todos os checks verdes, regressão de saturação aprovada e nenhum
P1 de concorrência/segurança pendente antes da publicação operacional proposta.

## 3. Artefato Git, persistência e preparo do Render

- [x] Revisar diff, arquivos novos, exclusões e segredos; preservar mudanças
  anteriores. Registrar SHA, imagem, schema e configuração não sensível.
- [ ] Fazer backup atualizado do projeto artificial, com checksum; ensaiar
  restore em destino novo e validar registros, referências, sequências,
  marcador e ACLs. Não usar backup anterior como se incluísse revisões recentes.
- [ ] Reconciliar render.yaml com o serviço existente Virginia, sem recriar
  serviço ou contratar recursos. Healthcheck /health, worker1, réplica1.
- [ ] Manter Auto-Deploy Off. Preparar commit/push exclusivamente na branch
  codex/preparacao-deploy, sem force-push ou merge em main neste plano.
- [ ] Configurar no Render a branch/SHA revisados, DATABASE_URL de runtime,
  CA pública oficial e autenticação própria estável por canal privado. Nunca
  fornecer maintenance ou flag de bootstrap ao servidor.
- [ ] Confirmar Host/scheme/proxy por documentação e evidência do provedor;
  sem FORWARDED_ALLOW_IPS=* como atalho. Parar se a política não puder ser
  implementada com segurança no serviço existente.

**Aceite:** artefato revisado/versionado, configuração sem fallback inseguro,
backup recuperável e rollback executável. As ações Git/Render só serão feitas
se incluídas na aprovação explícita deste plano, conforme a tabela abaixo.

## 4. Publicação artificial autenticada e rollback

- [ ] Deploy manual do SHA revisado no serviço mapscout.onrender.com, somente
  com o projeto/banco artificial e modo consulta. Sem migração de banco pessoal.
- [ ] Validar login/logout/sessão,401/403, cookies Secure/HttpOnly/Lax,
  Origin/CSRF, forwarded headers e rotas diretas/refresh desktop/mobile.
- [ ] Validar catálogo/detalhe/filtros/retorno contextual, ausência de operações
  proibidas e de chamadas externas. Repetir medidas completas pelo backend
  hospedado; distinguir cold start, conexão e consulta em pelo menos3 leituras.
  Os500ms continuam referência documentada, sem declarar desempenho aprovado
  caso os resultados não a atinjam.
- [ ] Ensaiar reinício/reconexão/persistência e saturação limitada com fixtures;
  nenhuma escrita de qualificação no serviço consulta.
- [ ] Ensaiar rollback de artefato/configuração apenas com compatibilidade de
  schema comprovada; usar versão atual conhecida ou suspender o serviço se
  necessário. Recuperação de dados usa destino novo e validação, nunca --clean
  no banco ativo. Não reverter cegamente para o antigo código SQLite.

**Aceite:** host Render efetivamente validado com evidências; nenhuma operação
real habilitada. Falha crítica implica suspensão/rollback, não flexibilização.

## 5. Gate separado para dados reais e orçamento

- [ ] Revalidar fontes oficiais de políticas/preços e configurações do projeto
  Google autorizado, em leitura e sem chamar Places ou revelar sua chave.
- [ ] Mapear campo/fonte/uso/retencão/atribuição/descarte, incluindo derivados,
  histórico, exportação e backups; registrar desconhecidos como bloqueadores.
- [ ] Confirmar SKU de todo field mask, saldo gratuito/consumo compartilhado,
  paginação e retries. Alertas e teto diário isolados não garantem R$0.
- [ ] Definir mecanismo e teto compatíveis com gasto zero antes de qualquer
  habilitação. Sem comprovação suficiente, manter quota0 e registrar NO-GO.
- [ ] Apresentar decisão separada sobre amostra inicial pequena de restaurantes
  em Goiânia, com limite explícito; não interpretar “máximo” como ilimitado.

**Aceite:** parecer fundamentado GO/NO-GO e pendências identificadas. Aprovar
este plano não autoriza importar/coletar dados reais, preencher R1–R6, contatar
empresas, ativar operação irrestrita ou aceitar termos/compromissos financeiros.
Uma fonte incompatível não será contornada com coleta experimental.

## Autorização proposta e fronteiras

| Ação | Se o usuário aprovar integralmente este plano |
|---|---|
| Correções focais, configuração de deploy e testes artificiais | Executar |
| Commit/push na branch codex/preparacao-deploy | Executar só após gates verdes |
| Configurar Render/Supabase exclusivos, secrets/CA por canal privado | Executar dentro do plano; intervenção do operador quando necessária |
| Deploy manual público, autenticado, artificial em mapscout.onrender.com | Executar só após gates anteriores |
| Backup/restore em destinos artificiais próprios; restart/suspensão/rollback do serviço aprovado | Executar dentro do ensaio |
| Merge em main, plano pago, nova arquitetura ou novo schema comercial | Fora do escopo |
| Dados reais, coleta/contato, Corte8 | Exigem decisão/autorização posterior |

## Divisão do trabalho e entrega

Arquiteto principal: coordenação operacional, integração/revisão, decisões de
segurança, gates e condução das ações externas autorizadas. Subagente A:
unidades síncronas operacionais, em conjunto delimitado de arquivos. Subagente
B: testes independentes de saturação e segurança, sem disputar os mesmos
arquivos. Subagente C: deploy/runbook/rollback em arquivos de infraestrutura.
Revisor final em leitura, sem aprovar o próprio trabalho. Sessões/bancos de
teste isolados; E2E e builds coordenados para não gerar interferência.

Atualizações ao operador: checklist das cinco fases, resultado medido e
percentual por entregas aceitas; etapas bloqueadas não contam como concluídas.
Sem promessa de data/capacidade comercial antes dos gates. Só consultar o
operador para autenticação/MFA/termos, acesso indisponível, requisito financeiro
ou mudança material de escopo. Não repetir aprovação para correções rotineiras.

Entrega final: alterações/SHAs, testes/evidências, URL e modo efetivamente
publicados, backup/rollback ensaiados, latência/cold start, pendências e dois
pareceres distintos: prontidão do serviço artificial e liberação de dados reais.
