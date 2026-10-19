# Operacoes existentes no React

Entrega de 07/10/2026. Escopo: iniciar varredura/enriquecimento existentes,
acompanhar, concluir/falhar/cancelar quando suportado e sincronizar a base.
Sem novos crawlers, diagnosticos, scoring, CRM, filas, historico persistente de
enriquecimento, recuperacao automatica, WebSocket/SSE ou automacoes novas.

## 1. Comportamento anterior

O painel legado oferece nova varredura (categoria, cidade, centro, raio, passo),
enriquecimento dos pendentes e banner consultado por HTMX a cada segundo.
`TaskManager` guarda apenas a ultima operacao no processo, usando asyncio.
Varreduras possuem `SearchJob` e `GridLog` persistidos; enriquecimento nao tem
historico persistido proprio. O resultado do enriquecimento e gravado na base.

Uma operacao manual ativa bloqueava outra apenas no mesmo manager/processo.
O monitor do APScheduler nao compartilhava essa exclusividade. O botao legado
de cancelamento aparecia tambem no enriquecimento, embora o lote nao verificasse
o pedido. Erros podiam carregar excecoes internas. A tabela era atualizada
manualmente pelo banner, sem reconciliar automaticamente os demais caches.

## 2. TaskManager corrigido

Cada inicio tem `execucao_id` UUID, distinto do `job_id` persistido de varredura.
`processo_id` identifica a vida do manager. Inicio/fim usam timestamps UTC do
backend. Reinicio consistente limpa tipo, job ID, detalhes, contadores, tarefa e
pedido de cancelamento; enriquecimento sem pendentes termina corretamente, com
identidade nova, sem herdar estado da varredura anterior.

Falhas de inicio encerram estado parcial, sem deixar `running` ficticio. Falhas
de execucao geram mensagens publicas fixas; traceback/contexto ficam no logging
interno. Erro persistido do SearchJob nao e exposto literalmente pelo REST.

O lote de enriquecimento aguarda requests irmas terminarem antes de propagar
uma falha. Nao e cancelamento novo: evita liberar a exclusividade enquanto
requests do lote ainda rodam. Ao persistir enriquecimento, o repositorio atualiza
somente campos de diagnostico/enriquecimento; nao sobrescreve status editado
concomitantemente a partir de uma instancia antiga de Place.

## 3. Quota e auditoria por tentativa

Antes: o runner verificava `chamadas_hoje` por celula e persistia as chamadas
somente junto aos resultados de uma busca concluida. Paginas/retries podiam
ultrapassar o saldo restante; se a busca falhasse, sua lista local de chamadas
nao era persistida. O intervalo de rate limit era aplicado entre celulas.

Agora `OrcamentoPlaces`, injetado pelo runner no cliente existente, atua antes
de **cada tentativa HTTP**, incluindo primeira pagina, paginas seguintes e retry:

1. Respeita o intervalo configurado no processo atual.
2. Sob `BEGIN IMMEDIATE` no SQLite, consulta a contagem UTC e reserva um registro
   em `api_calls` apenas se houver saldo. Commit acontece antes do envio HTTP.
3. Finaliza o mesmo registro com o status HTTP e quantidade retornada, sem contar
   duas vezes. Persistencia da auditoria nao depende de salvar a celula.

Significado dos status adicionais na tabela existente: `0` = reserva ainda nao
finalizada; `-1` = tentativa interrompida/sem resposta HTTP; positivos = HTTP real.
Reserva e tentativa interrompida contam conservadoramente no teto. Nao significam
cobranca confirmada pelo Google. Queda do processo pode deixar status 0; ele nao
e apagado/reembolsado automaticamente, evitando subcontagem silenciosa.

Contagem continua por dia UTC de inicio/reserva, como o repositorio existente.
Teto e RPS configurados nao foram alterados. Backoff, limite de paginas, pausa de
page token, field mask e algoritmo permanecem. Nenhum parametro REST permite
substituir quota/RPS. Dois runners no mesmo SQLite disputam a reserva atomicamente;
saldo 1 nao admite duas tentativas. Rate limit e coordenacao operacional continuam
locais ao processo, nao sao um servico distribuido.

Esta protecao cobre varredura do painel e CLI, que usam o runner. O cliente avulso
continua aceitando controle opcional para preservar usos internos/testes; o comando
CLI de busca avulsa nao foi redesenhado. Nao e caminho oferecido pela UI nova.
Reserva atomica implementada para SQLite; outros backends falham antes de HTTP,
sem fingir a mesma garantia. Nao ha tabela/coluna nova para esse mecanismo.

## 4. Retomada das subdivisoes

Ao reencontrar `GridLog.saturada`, o runner reconstroi as filhas geometricas
pendentes usando a subdivisao existente e o nivel persistido. Cada filha ja
executada e pulada; filhas ainda nao executadas voltam a busca. Um conjunto local
evita enfileirar geometria repetida na mesma execucao. Sem nova fila/checkpoint.

Teste reproduz mae saturada e uma filha ja salva: a retomada nao paga nova busca
para mae/filha concluida, busca somente as outras tres e completa cinco registros.
Isso nao cria retomada automatica apos restart: usuario inicia de novo com os
mesmos parametros, e o runner aproveita o trabalho persistido.

Celula interrompida entre paginas nao e marcada concluida. Tentativas feitas ficam
auditadas, mas paginas parciais nao ganham checkpoint novo: podem ser repetidas
na retomada. Essa limitacao permanece explicita, nao foi criado outro algoritmo.

## 5. Manual x monitor

Regra compartilhada pelo legado/REST/monitor no processo atual:

| Situacao | Resultado |
| --- | --- |
| Manual ativo; outro inicio manual | Recusado; REST 409 |
| Manual ativo; monitor tenta executar | Rotina ignorada nesta tentativa; historico legado registra `ignorado_operacao_ativa` |
| Monitor ativo; inicio manual | Recusado; REST 409 |
| Monitor ativo; outro monitor | Recusado/ignorado |
| Sem operacao incompatível | Operacao admitida |

Monitor libera reserva em `finally`, inclusive em falha, e publica revisoes para
os registros que realmente salvou. Intervalo/agendamento nao foram alterados e
nao se enfileira repeticao automatica. A verificacao de dados Google antigos
continua apenas sinalizando refresh pendente, sem consulta cadastral nova.

CLI e outros workers nao compartilham essa exclusividade em memoria. Para estado
operacional coerente, executar FastAPI com um worker. Nao foram adicionados locks
distribuidos nem exclusividade ficticia entre processos. Quota do runner tem a
garantia atomica separada sobre o mesmo arquivo SQLite.

## 6. Contratos REST

| Metodo / rota | Contrato |
| --- | --- |
| GET `/api/v1/operacoes` | `OperacoesResponse`: operacao em memoria, varreduras recentes e quota |
| GET `/api/v1/operacoes/configuracao` | Cidades locais e zonas recentes ja existentes, sem rede |
| GET `/api/v1/varreduras/{job_id}` | `VarreduraResponse`: registro persistido e `execucao_ativa` separada |
| POST `/api/v1/varreduras` | `VarreduraRequest`; aceita inicio com 202, ou 409 incompatibilidade |
| POST `/api/v1/enriquecimentos` | `EnriquecimentoRequest`; apenas pendentes, sem `forcar` interno do CLI |
| POST `/api/v1/operacoes/{execucao_id}/cancelamento` | Confirmacao estrita, identidade atual e varredura cancelavel; 202 |

Pydantic/OpenAPI gera TypeScript; payload extra e recusado. Autenticacao/origem
usam middleware e cookie HttpOnly existentes. 401/403/404/409/422/503 sao tratados.
GETs apenas consultam. Historico tem limite 1..100 (padrao 10). Latitude/longitude
devem ser validas, finitas e vir juntas, ou cidade deve existir na base local.
Centro manual explicito nao e sobrescrito por heuristica do formulario antigo.

Raio usa faixa atual do slider (1..25 km). Passo positivo tem faixa segura de
100..50000 m; enriquecimento exige limite positivo opcional e concorrencia 1..20.
Esses limites de entrada evitam passo zero e concorrencia invalida/excessiva;
nao mudam os valores de quota. Nao foi exposto modo forcado interno.

## 7. Tela React

`/app/operacoes` possui navegacao autenticada, estado/progresso, inicio e fim,
contagens, quota UTC, formularios, zonas recentes e historico/detalhe de varredura.
Layout operacional sem dashboards decorativos; campos agrupados, nao um card por
campo. Desktop/mobile revisados. Botoes possuem icones e pending junto a acao.

Categoria/cidade/raio/passo/centro manual equivalem aos parametros atuais. Limite
e concorrencia pertencem ao enriquecimento existente. Atalhos rapidos de categorias
e deslocamento de coordenadas permanecem no legado; centro manual cobre o parametro
real, sem adicionar geocodificador ou diagnostico. Configuracao/agendamento do
APScheduler permanece somente no painel antigo.

## 8. Polling, progresso e cancelamento

TanStack Query consulta a cada 1s durante operacao/monitor ativo e a cada 5s
ocioso para detectar inicios em outra aba/painel. Observador no layout autenticado
mantem sincronizacao tambem fora da pagina operacional. Sem WebSocket/SSE.
Queries sao interrompidas/desabilitadas ao encerrar sessao; POSTs nao tem retry
automatico. Falha ambigua exige verificar estado antes de repetir.

Estados reais: `idle`, `running`, `completed`, `failed`, `cancelled`,
`paused_quota`. `pending` pode existir no registro historico, nao representa fila
manual nova. Total zero ativo produz progresso indeterminado; total conhecido
mostra contadores/percentual. Subdivisao pode mudar denominador, sem ETA inventado.

Cancelamento aparece apenas quando backend informa `pode_cancelar` para varredura.
POST confirma pedido; status continua `running` com `cancelamento_solicitado` e
UI mostra Cancelando. A celula em andamento termina; somente `cancelled` do backend
produz Cancelado. Pedido usa UUID capturado, evitando cancelar outra execucao se
o estado mudou durante confirmacao. Enriquecimento nao oferece esse controle.

## 9. Refresh, login e restart

Refresh/acesso direto e logout/login reconstruem estado por GET enquanto o
processo permanece vivo. Operacao nao depende de estado local React. Login aceita
retorno seguro a `/operacoes`, alem dos destinos ja existentes.

Reinicio cria outro manager/processo ID e perde progresso/ultima operacao de
enriquecimento. SearchJob/GridLog/resultados permanecem. Registro `running` sem
correspondencia ativa e apresentado como **sem execucao ativa neste processo**;
sem percentual ficticio, reparo por GET ou recuperacao automatica.
Historico de varreduras nao vira historico de enriquecimento ou do monitor.

## 10. Sincronizacao

Backend publica revisao em memoria apenas para IDs realmente persistidos, inclusive
resultado parcial de falha/cancelamento/quota. Revisao individual de cada lead
permite `desde_revisao` + `processo_id` no GET; assim mudancas intermediarias nao
se perdem e IDs antigos nao precisam ser invalidados em todo ciclo. Processo
diferente invalida o cursor e devolve mudancas disponiveis no manager novo.

Observador invalida leads, dashboard (que inclui cidades), previa de exportacao,
zonas/configuracao e historico/detalhe de varredura. Detalhe/abordagem sao reconsultados
somente para IDs afetados. Block state somente para IDs cuja coleta atualizou
contatos; enriquecimento nao altera telefone/site. Notas nao sao invalidadas.
Hash/ancoragem existentes, nao React, decidem incompatibilidade da abordagem apos
mudanca de evidencia/email/rede. Sem reload global ou segunda copia do job.

## 11. Paridade

- **Migrado com paridade:** iniciar varredura/enriquecimento atuais, progresso,
  contadores, resultado/erro/quota, consulta de registro, cancelamento da varredura.
- **Melhorado na apresentacao/recuperacao:** area dedicada, historico persistido,
  quota, estados tipados, refresh/login e sincronizacao dos caches.
- **Ainda legado:** atalhos de formulario e configuracao/execucao manual das
  automacoes; todos os handlers/templates foram preservados.
- **Divergencias intencionais:** sem falso cancelamento do enriquecimento; origem
  e validacao REST estritas; falhas publicas sanitizadas; exclusao manual/monitor;
  centro explicito respeitado; auditoria por tentativa e retomada corrigidas.

## 12. Testes e checks

- Ruff e format --check aprovados; Mypy aprovado (73 arquivos).
- Pytest: 349 testes; 29 novos testes operacionais, sem Places real.
- ESLint, TypeScript, `types:check`, Vitest e build aprovados.
- Vitest: 105 testes, 13 arquivos; 21 novos casos operacionais.
- Playwright real Chrome: 16 E2E desktop/mobile, incluindo operacao completa,
  refresh/logout/login, resultados na base, cancelando/cancelado e enriquecimento.
  Capturas revisadas; sem overflow de pagina. Build JS aproximadamente 354 kB.

Cobertura inclui identidade e estado residual, restart simulado, GET sem escrita,
progresso, falha/inicio falho, resultados parciais, erros sanitizados, auth/origem,
quota zero/no limite, reserva concorrente, retries/falha final/transporte, retomada
de filhas, manual x monitor e liberacao em falha, lote aguardando requests irmas,
cache de abordagem invalidado por enriquecimento, status preservado e sincronizacao
incremental sem notas. Vitest inclui polling, pending, GET retry, estados/404,
401 GET/POST, refresh e cache privado nao reintroduzido apos sessao expirada.

Preview usa banco temporario, credenciais exclusivas e HTTP interceptado por respx;
runner/TaskManager/REST persistem de verdade no banco temporario. Enriquecimento
controlado usa dados de teste; nao chama sites. Nenhum teste consulta Places real.
Checks Python equivalentes aos alvos de `make check`, com dotenv desativado e sem
banco pessoal. Nenhum commit/push realizado nesta entrega.

## 13. Arquivos e riscos restantes

Principais: `collect/orcamento.py`, `collect/runner.py`, `sources/places_api.py`,
`db/repo.py`, `tasks/manager.py`, `tasks/scheduler.py`, `enrichment/service.py`,
`web/operacoes.py`, registro do router em `web/app.py`; frontend
`queries/operations.ts`, `pages/OperationsPage.tsx`, layout/login/rotas/estilos e
tipos gerados; `tests/test_operacoes.py`, testes de retomada, Vitest operacional,
E2E operacional e preview isolado.

Limitacoes: um worker para coordenacao operacional coerente; CLI/processos externos
nao compartilham exclusividade manual/monitor. Quota atomica depende do mesmo SQLite;
rate limit nao e global entre processos. Reservas indeterminadas contam no saldo,
e nao reconciliam cobranca real do Google. Paginas de celula incompleta podem ser
repetidas; nao ha checkpoint por pagina nem retomada automatica.

Revisoes/progresso/enriquecimento sao em memoria; restart perde esse estado.
Retomada exige mesmos parametros; historico nao persiste todos os parametros do
formulario para reconstruir automaticamente. Monitor ignorado espera proximo
agendamento normal. Grandes grids/lotes/bases podem consumir memoria; nao foi
criado processamento em filas. Upsert da coleta conserva suas regras existentes.
Deploy/Docker e navegadores alem de Chrome Windows nao foram validados. Aviso
Starlette/httpx permanece nos testes, sem falhas.

## 14. Proximo corte

Recomendacao: consulta read-only das automacoes existentes (estado/agendamentos e
historico em memoria disponivel), antes de migrar configuracao ou execucao manual.
Sem automacoes novas ou promessa de refresh Google inexistente. **Nao iniciado;
aguardando aprovacao desta entrega.**
