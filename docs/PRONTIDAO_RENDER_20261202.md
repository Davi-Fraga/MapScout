# Prontidão operacional para Render — 02/12/2026

Estado posterior em 03/12: [deploy artificial e verificações executadas](RENDER_ARTIFICIAL_PUBLICADO_20261203.md).
Preservado abaixo o diagnóstico histórico, sem transformar o GO artificial em GO para dados reais.

Plano aprovado: [execução e fronteiras](superpowers/plans/2026-12-02-prontidao-render-e-dados-reais.md).
Situação: correção integrada validada; gates externos de publicação bloqueados.
Deploy artificial e dados reais continuam com gates independentes.

## Correção implementada

O caso anterior de pool saturado foi reproduzido antes da mudança. A operação
ocupava o event loop durante a aquisição síncrona de conexão. A implementação
agora executa unidades completas de banco em threads nos caminhos operacionais:
admissão de varredura/enriquecimento, lote, runner, orçamento HTTP e scheduler.
Reservas, agendamento e atualizações do TaskManager continuam no loop existente.
Handlers HTMX que manipulam banco usam endpoints síncronos após a leitura
assíncrona do formulário. Não houve mudança de contrato REST ou regra comercial.

Session é criada/usada/fechada na unidade de banco; resultados retornam
materializados. Cancelamento de espera não encerra uma thread: a conclusão
da unidade é aguardada antes de liberar reserva, inclusive com cancelamentos
repetidos. Admissão já persistida segue o agendamento único e pode ser consultada
após perda da resposta. UUIDs de lote continuam autoritativos no banco; a
referência de admissão no manager só coordena a operação em curso no processo.

O pool permanece cinco conexões, overflow zero. Não foi elevado o timeout para
obter verde. Não há fila, scheduler, score, família ou estado comercial novo.

## Regressões e revisão

- RED inicial: teste HTTP/ASGI com cinco conexões reais PostgreSQL ocupadas
  demonstrou bloqueio do health endpoint. Evidência privada saturation-red.log.
- Prova final reforçada: Uvicorn em loopback, HTTP/TCP real e PostgreSQL local
  descartável. Health responde durante espera; liberação permite202, timeout
  permite503 e uma nova operação explícita funciona depois. Sem rede comercial.
- Cancelamento repetido durante admissão mantém reserva até commit, não admite
  segunda operação e agenda exatamente um job persistido.
- Revisão Schrodinger: nenhum P1 confirmado nos caminhos revisados. Uma janela
  no fechamento de lote foi encontrada e corrigida antes do fechamento dos
  testes; estado terminal só libera exclusão após a finalização do banco.
- Revisão ampla Herschel encontrou um P2: a notificação dos commits parciais
  de enriquecimento se perdia se o lead seguinte falhasse. Teste RED/GREEN
  confirmou persistência parcial e invalidação exata; IDs confirmados agora
  são publicados antes de propagar o erro. Revisor confirmou a correção, sem
  novo achado no fix. Revisões não certificam carga arbitrária ou SLA Free.

## Configuração de publicação preparada

scripts/start_render_artificial.py valida antes de importar a aplicação:
consulta, React, quota bruta e efetiva0, automações off, dotenv desabilitado,
credenciais próprias, PostgreSQL/schema/banco explícitos, verify-full e CA
legível. Rejeita chaves externas, bootstrap e overrides de processo; inicia
um worker com lifespan off somente após validação. Configuração inválida não
pode cair no teto padrão500 ou SQLite efêmero nesse perfil.

render.yaml aponta ao serviço existente Virginia, Free, uma instância,
healthcheck /health, branch codex/preparacao-deploy e Auto-Deploy Off.
Dockerfile copia o entrypoint. Não foi aplicado blueprint/recriado serviço.
O modo operacional genérico anterior não foi redefinido silenciosamente.

## Testes desta etapa

- Ruff/format e Mypy completo aprovados. Comandos equivalentes de make check
  executados diretamente, pois make não está disponível neste host.
- Pytest completo1233 aprovado após a última correção, incluindo TCP real e
  notificação de commits parciais. Mypy141 arquivos; Ruff/format225 arquivos.
  Casos novos incluem135 verificações de configuração artificial, saturação,
  reserva/cancelamento e I/O dos runners. Nenhum skip PostgreSQL na rodada.
- ESLint/TypeScript/types:check, Vitest268/24 arquivos e build React aprovados.
- A primeira matriz184 completa passou antes do P2. Repetição final após P2:
  PostgreSQL/legado46 em2,4min; PostgreSQL/React46 em2,5min. SQLite/legado teve
  45 passados e timeout no histórico, com lacuna de14.605.896ms sem eventos no
  trace. Sem atribuir causa ao sistema operacional ou tratar4h como benchmark.
  Repetição SQLite/legado46 em3,2min e SQLite/React46 em2,9min aprovadas,
  mesmo timeout e build estável, sem retry automático. Matriz final184 passou;
  falha/evidência anterior preservadas. Números anteriores à integração remota.
- Build Docker real aprovado. Runtime UID/GID10001:10001; image ID
  sha256:a8e75de48227ecbb2b24c8e479ba047f020fbacc99ab7dcf91a485cbba2dfce2.
- Execução dessa imagem, rede none e ambiente incompleto: guard recusou com
  exit1 esperado antes de disponibilizar aplicação. Sem Node no runtime.
- Scan dos62 arquivos inicialmente selecionados para versionamento: nenhum
  dos quatro segredos artificiais gerados ou padrão forte de chave encontrado.
  Não se declara auditoria de todo o histórico Git. Dumps/chaves/logs/traces e
  relatórios históricos privados não foram adicionados indiscriminadamente.

## Bloqueio1 — política do ingresso Render

**Atualização posterior:** alternativa aprovada pelo usuário e implementada;
backup atualizado também restaurado. Ver
[continuação e gates atuais](RENDER_INGRESSO_FIXO_E_RECUPERACAO_20261202.md).
Os parágrafos abaixo preservam o diagnóstico anterior à aprovação, sem mudar
os resultados medidos naquela rodada. Ainda não houve deploy no Render.

Fontes oficiais consultadas não forneceram faixas dos peers de ingresso
aplicáveis ao serviço. IP de saída, Cloudflare, toda rede privada ou um peer
observado não provam uma allowlist de proxies. Não foi usado wildcard nem
preenchida a atestação MAPSCOUT_RENDER_PROXY_POLICY sem comprovação.

Alternativa submetida ao usuário: ignorar forwarded headers, Host literal
permitido, origem pública fixa https://mapscout.onrender.com, cookies Secure e
Origin/CSRF exatos, com limite global10 logins/minuto. Essa opção troca a
identificação do IP real por um limite compartilhado entre operadores e exige
testes próprios. **Aguardando escolha explícita; não implementada.**

Render foi revisitado em leitura nesta etapa: conta autorizada do sócio,
serviço Free/Virginia, branch main e Auto-Deploy Off confirmados. Nenhuma
configuração, secret, comando ou deploy foi alterado no serviço.

Referências oficiais:
- https://render.com/docs/web-services
- https://render.com/docs/health-checks
- https://render.com/docs/private-network
- https://render.com/articles/fastapi-production-best-practices
- https://uvicorn.dev/settings/#http

## Bloqueio2 — backup atual e conectividade ao banco

Projeto artificial Supabase verificado ACTIVE_HEALTHY; checks security,
performance e health completos sem issues no conector. A revisão do changelog
não indicou alteração aplicável ao uso atual de PostgreSQL nativo/session.

Tentativa de backup atualizado: o cliente Python Windows não conseguiu conectar
ao pooler TCP5432. Nova tentativa pelo cliente da imagem Docker própria, mesma
identidade/destino e verify-full, também expirou. Nem a leitura do baseline
atual completou; nenhum dump novo foi produzido. Não se alterou DNS, VPN,
firewall, confiança TLS, rede global ou dados. **Causa raiz não determinada.**

O dump e restore17 aprovados em01/12 foram preservados. Seu baseline antecede
revisões artificiais posteriores; não são apresentados como backup atual.
Necessário restabelecer acesso autorizado ao PostgreSQL e concluir novo backup,
restore em destino novo, comparação de dados/sequências/ACLs e rollback antes
do deploy. Sem novo serviço pago ou mecanismo próprio de exportação para
contornar esse gate. Provas anteriores não foram invalidadas pelo timeout atual.

Referências:
- https://supabase.com/changelog.md
- https://supabase.com/docs/guides/database/connecting-to-postgres
- https://supabase.com/docs/guides/platform/backups

## Dados reais e gasto zero

[Investigação pública atualizada](GOOGLE_PLACES_GATE_DADOS_REAIS_20261202.md):
o mask atual aciona SKU Enterprise; nem chave/API habilitada nem teto diário
garantem disponibilidade gratuita ou direito de persistência/exportação.
Matriz de fonte/uso/retenção/atribuição/histórico/backups e verificações de
conta necessárias estão discriminadas. Sem acesso a contas/chaves/billing,
Google Places, sites ou dados de estabelecimentos. Quota liberada permanece0.
É gate operacional fundamentado, não parecer jurídico ou certificação comercial.

## Versionamento, preservação e parecer

Consolidar no commit de preparação a adaptação PostgreSQL e correções anteriores
aprovadas, mais a correção de concorrência e guard atual; não atribuir todos os
arquivos/linhas adicionados a novas funcionalidades desta etapa. Branch de
preparação não muda main e não autoriza alterar o serviço antes dos gates.
Commit/push restritos à branch de preparação, após checks finais/revisão.
Auto-Deploy continua Off; versionamento não autoriza publicação sem os gates.

Commit de código e relatórios `fb0767c135f88e79ea8ed88d756cde23ecb7ae7b`,
publicado e confirmado por leitura da referência remota exclusivamente em
`codex/preparacao-deploy`. Nenhum merge em main, force-push ou deploy executado.
As suítes finais correspondem ao código desse commit; a anotação posterior de
encerramento é somente documental. Permanecem documentos históricos locais
não selecionados para publicação; não foram removidos nem incluídos em massa.

Antes da publicação foi identificada a branch remota três commits à frente da
base local: preparo SQLite explícito, startup/scheduler/lifecycle e documentos.
O diff local de64 arquivos foi preservado com patch, hashes e snapshot Git
antes de integrar. A versão combinada exige novamente validação completa;
nenhum trabalho remoto será sobrescrito nem haverá force-push/merge em main.

Integração realizada por fast-forward até c2d64d8 e reaplicação do snapshot
local preservado. Quatro conflitos resolvidos mantendo startup sem preparo
automático, validação PostgreSQL read-only estrita e cleanup do preview.
Scheduler canônico desativado por padrão; alias anterior validado, sem segunda
autoridade. O snapshot anterior permanece preservado, sem remoção do stash.

Revisão independente Sartre identificou um P1 nas fixtures locais: parâmetros
libpq da URL poderiam substituir o destino de loopback previamente conferido.
Corrigido recusando qualquer query e overrides PG* no ambiente antes de criar
engine/conectar nos três caminhos locais. Incluídos27 testes negativos, sem
tentar conexão externa; releitura estática sem novos achados. O bloqueio de
sockets externos dos testes admite apenas PostgreSQL artificial127.0.0.1:15437
e listeners efêmeros criados pelo próprio teste, inclusive socketpair Windows.
Validação pós-integração, distinta dos números anteriores:

| Verificação | Resultado efetivamente executado |
|---|---|
| Ruff / format | Aprovados;241 arquivos formatados |
| Mypy | Aprovado;150 arquivos |
| Pytest completo |1394 aprovados,4 ignorados,1398 coletados; exit0 |
| ESLint / TypeScript / types:check | Aprovados |
| Vitest |268/268,24 arquivos; suíte completa serial e repetição padrão aprovadas |
| Build React | Aprovado após a matriz E2E, sem alterar assets durante os testes |
| E2E SQLite legado / React |46/46 cada;2,8min /2,5min |
| E2E PostgreSQL legado / React |46/46 cada;3,4min /3,2min |
| Docker real | Build aprovado; UID/GID10001:10001 |
| Container sem rede / configuração incompleta | Guard recusou com exit1 esperado |
| Container sem rede / SQLite temporário | Criação, leitura e escrita aprovadas como UID10001 |

Imagem integrada final:
`sha256:d912f0721ad764f3a9a9752cc8dfcd2f2570685c081623585a27e7cf9f8fd3c1`.
O teste SQLite do container usou tmpfs próprio, não demonstra persistência cloud.
Não se repetiram experimentos de publicação de portas Docker Desktop.

Uma rodada paralela Vitest registrou267 aprovados e timeout de5s no teste de
presets. Arquivo isolado23/23, suíte serial268/268 e nova suíte padrão268/268
passaram, mantendo os mesmos timeouts e sem editar o frontend. Falha preservada;
causa não demonstrada, sem atribuição definitiva ao sistema ou à concorrência.
Primeira rodada Python integrada foi interrompida após novos ajustes das
fixtures; não conta como aprovação. A rodada final concluiu integralmente.
Os4 skips são cenários symlink do preparo SQLite: o host retorna OSError ao
criá-los. Motivo reexecutado com -rs em33 casos (29 aprovados/4 skips); não
ocultam falha da suíte PostgreSQL. Aviso de depreciação Starlette/httpx
preservado, sem upgrade.

Instância SQLite/imagem anterior em localhost11443 preservada. Fixtures locais
próprias usadas nos testes; volumes/dumps anteriores não excluídos. Segredos e
evidências integrais ficam no diretório privado externo mapscout-render-20261202.

GO para a correção local, revisão e versionamento na branch de preparação.
NO-GO atual para
deploy artificial por política de ingresso e backup/conectividade; NO-GO
independente para dados reais. Não há validação de Render/restart remoto,
desempenho regional ou rollback do serviço nesta etapa. Nenhum dado real ou
atividade comercial foi executado; Corte8 e merge em main continuam fora.
