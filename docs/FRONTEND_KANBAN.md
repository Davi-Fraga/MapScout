# Kanban React: implementacao e paridade

## Escopo

Migracao do quadro existente, sem expandir o CRM. FastAPI/banco continuam
autoritativos, contratos Pydantic/OpenAPI geram TypeScript, cookie HttpOnly e
TanStack Query preservados. Nenhum status, transicao, scoring, diagnostico,
follow-up, tarefa, automacao ou Opportunity Engine foi criado. Sem drag-and-drop.

## Legado investigado

`web/app.py`, `templates/index.html` e `partials/kanban.html`:

- Seis etapas, na ordem novo, contatado, em_conversa, proposta, fechado, perdido.
- Consulta compartilhada chamada por etapa; score efetivo decrescente.
- Primeiros 25 por etapa, total descartado, sem paginacao. Badge mede carregados.
- Busca/nome/endereco, cidade, nivel e score minimo funcionam; filtro status da
  interface nao e aplicado pelo endpoint do quadro. Nao suporta ordenar por nome
  ou recentes.
- Seletor persiste imediatamente por POST HTMX; WhatsApp tambem marca contatado.
- Modal concentra detalhe e notas; GET de abordagem ja foi tornado read-only
  no corte anterior. Kanban nao tem notas inline ou drag-and-drop.
- Card usa fallback 9 para site com nivel NULL; rating zero fica oculto.
- Handlers/templates/modal permanecem intactos, inclusive suas limitacoes.

## Contratos

GET autenticado `/api/v1/kanban`. Sem escrita, jobs, geracao de abordagem/cache
ou rede. Reutiliza `filtrar_leads`, `resolver_nivel_presenca`, score efetivo,
`LeadResponse`, verificacao de blocklist e `StatusLead` existentes.

Schemas novos: `KanbanFiltros`, `KanbanPaginaResponse`, `KanbanColunaResponse`,
`KanbanResponse`. A projecao `_resposta_lead` e compartilhada com a lista REST.

Parametros: busca, cidade, nivel, status_lead, min_score, ordenacao, limite,
pagina_novo, pagina_contatado, pagina_em_conversa, pagina_proposta,
pagina_fechado, pagina_perdido, pagina_inconsistentes.

- Limite por conjunto: 25 padrao, intervalo 1..100. Paginas >=1.
- Ordenacao: score_desc (padrao), nome_asc, recentes, todas do seletor existente.
- Filtros de texto normalizados; nivel 0..9; score minimo finito >=0;
  status restrito ao enum. Parametros extras/invalidos recebem 422 na API.
- Selecao ocorre UMA vez, sem limite; distribuicao por status no backend.
- Cada coluna retorna status/items/total/pagina/total_paginas; resposta inclui
  total filtrado, limite e ordenacao. Todas as seis colunas sempre existem.
- Totais contam todos os elegiveis; apenas items sao paginados. Backend ajusta
  paginas alem do fim para a ultima valida (1 em vazio), sem deixar pagina morta.
- Filtro status seleciona apenas essa etapa: as outras continuam visiveis e vazias.
- Lead bloqueado permanece no quadro/contagens, com marca; somente exportacao
  o exclui. Nenhuma regra de blocklist foi alterada.

O modelo Place armazena status em string, nao em restricao SQL de enum. Valores
historicos desconhecidos ou vazios pertencem a `inconsistencias`, com items,
total e paginacao propria. `total = soma dos totais das seis colunas + total de
inconsistencias`. Nao ha setima etapa; o valor original fica visivel e o detalhe
permite confirmar um dos seis status existentes. Filtro por status valido exclui
inconsistencias, conforme a mesma selecao da lista. Nenhuma base pessoal foi
consultada ou migrada: o comportamento e coberto com registros SQLite isolados.

PATCH `/api/v1/leads/{place_id}/status` reutilizado, sem novo contrato de mutacao.
Autenticacao/origem/404/422 e persistencia pelo repositorio permanecem iguais.

## React e navegacao

`/app/kanban`: `KanbanPage`, `KanbanCard`, `useKanban`, `Filters`, `StatusControl`
e `useChangeStatus`. Nome, cidade, score efetivo, presenca resolvida, rating/
quantidade (incluindo zero), bloqueio e controle explicito de status. Dados
ausentes permanecem ausentes; site nao analisado nao vira nivel 9.

Desktop: colunas de 300px em rolagem contida, setas e navegacao por teclado.
Mobile: seis secoes empilhadas, seletor para ir diretamente a coluna; sem
overflow horizontal do documento, controles de status e paginas acessiveis.
Loading, vazio por etapa, erros e retry reutilizam os componentes atuais.

Filtros/ordenacao/limite/paginas independentes ficam na URL. Card acrescenta
`origem=kanban` ao detalhe. Retorno aceita somente essa origem conhecida,
reconstroi `/kanban` com parametros normalizados e nao aceita URL arbitraria.
Origem da lista continua retornando a lista com seu contexto anterior.
Refresh direto e login usam as rotas reais da SPA, sem depender de estado anterior.

Normalizacao no React e apenas sintatica (campos conhecidos, tamanhos, valores
finitos e paginas inteiras seguras). A API continua validando e selecionando os
dados. Valores invalidos sao removidos da URL; defaults sao do contrato. Aplicar
filtros/ordenacao reinicia paginas; paginar uma coluna preserva as demais.
Pagina efetiva retornada pelo backend substitui pagina fora do intervalo na URL.
Link Lista conserva filtros/ordenacao/limite, sem enviar paginas do quadro ao
endpoint de lista. Abordagem/notas/WhatsApp ficam no detalhe existente.

## Status e cache

Sem optimistic update, estado global duplicado ou reload. Selecionar apenas
edita o formulario; Salvar status confirma pelo PATCH. Enquanto pending o lead
permanece na coluna confirmada. Sucesso atualiza o DTO de detalhe e reconsulta
familias kanban/leads/dashboard/export-preview, inclusive variantes inativas.
Leituras antigas sao canceladas; respostas tardias de outra sessao sao ignoradas.
Pagina que perdeu seu ultimo registro e reconciliada pelo backend e pela URL.

Erros 403/404/422 nao apresentam status nao persistidos. Rede/5xx tambem
reconsultam para esclarecer resultado ambiguo; nao ha retry automatico de PATCH.
401 limpa dados privados e retorna ao login, conservando a rota contextual.
Falha de refetch mostra erro/retry, nao um quadro presumidamente atualizado.

Blocklist invalida todas as variantes do Kanban, pois telefone/dominio podem
afetar outros leads. OperationsSync inclui Kanban quando revisao de dados muda;
nao depende de voltar ao quadro ou de recarregar. Notas nao sao invalidadas.
Caches nao sao replica persistente nem sincronizacao em tempo real entre
navegadores/processos: mudancas externas exigem reconsulta/foco, como na lista.

## Paridade

- **Migrado com paridade:** seis etapas/ordem, dados existentes, filtros comuns,
  score/ordenacao padrao, consulta do detalhe/notas e persistencia de status.
- **Melhorado na apresentacao:** cards compactos, controles acessiveis, layout
  mobile, rating zero visivel e contexto identificavel no retorno.
- **Correcoes funcionais documentadas:** contagens reais, paginacao independente,
  filtro status respeitado, ordenacoes adicionais ja existentes na lista,
  NULL de presenca preservado e registros inconsistentes consultaveis.
- **Divergencias intencionais:** status precisa de Salvar; WhatsApp nao altera
  status e fica no detalhe com abordagem existente. Sem notas inline, como antes.
- **Ainda legado:** painel HTMX completo e configuracoes/presets nao migrados.
  Nenhum handler ou template antigo foi removido.

## Performance e riscos

N = candidatos apos filtros SQL, antes do score minimo. A selecao atual carrega
Place em memoria, calcula score apenas quando NULL, prepara links existentes e
ordena em Python. Memoria O(N), distribuicao O(N), ordenacao score/nome O(N log N).
Recentes reaproveita ordenacao SQL. Cada mudanca de pagina refaz essa selecao,
mas nao seis selecoes independentes como no legado.

Resposta limitada a 6 paginas + pagina de inconsistencias: ate 700 leads no
limite 100. Projecao/consultas de blocklist ocorrem apenas para os items dessas
paginas, ainda com consultas por lead. Paginacao limita trafego/renderizacao,
NAO o custo de selecionar/calcular/ordenar todos os candidatos.

Bases maiores podem elevar latencia/memoria, sobretudo filtros amplos, muitos
scores NULL e reconsultas frequentes durante jobs. Nao foram feitos benchmark
de producao ou alteracoes preventivas em scoring/banco/classificacao. Medir N,
latencia p95, memoria e consultas antes de decidir otimizar; demora perceptivel
na navegacao, pressao de memoria ou consultas de blocklist dominantes justificam
um corte separado. Otimizacao deve manter paridade do score efetivo e filtros.

Nao adiciona travas/versionamento de edicao: duas alteracoes concorrentes usam
a semantica existente de ultima escrita. Nao estabelece snapshot entre pedidos
de paginas separados. Docker/deploy e volumes reais nao foram validados.

## Testes

Backend cobre 51 leads em cada uma de duas colunas, percorrimento sem perda ou
duplicacao, filtros combinados/paridade com lista, ordenacoes, zero/NULL,
presenca nao analisada, bloqueio, 26 historicos invalidos paginados, paginas
ajustadas apos PATCH, 401/403/404/422, parametros extras e interceptacao SQL
provando GET sem escrita.

Vitest cobre seis colunas, distribuicao, campos ausentes, texto HTML escapado,
ausencia de links inseguros, pending, erros/retry/rede/sessao, paginas/retorno,
filtros e invalidacao de Kanban nas mutacoes e no observador de Operacoes.

Playwright desktop/mobile: login com URL filtrada, >25 leads, paginas,
detalhe/refresh/retorno, mudanca confirmada, contagens, pagina esvaziada,
blocklist, chegada de lead por runner real com HTTP simulado, capturas e
checagem de overflow. SQLite temporario, nenhum Places/site externo real.

Resultado final (07/10/2026): Ruff check e format check aprovados, Mypy sem
erros em 74 arquivos, **364 Pytest**, **121 Vitest**, ESLint, TypeScript,
types:check e build aprovados; **20 Playwright** (10 desktop, 10 mobile).
Capturas desktop/mobile revisadas. Mantido o aviso preexistente de deprecacao
Starlette/TestClient/httpx; nenhum teste falhou. `git diff --check` aprovado.

Arquivos principais: `src/mapscout/web/api.py`, `web/schemas.py`,
`frontend/src/pages/KanbanPage.tsx`, `features/leads/KanbanCard.tsx`,
`queries/kanban.ts`, `queries/index.ts`, `queries/operations.ts`, rotas/layout,
retorno do detalhe/login, filtros, estilos e contratos gerados. Testes novos
em `tests/test_kanban.py`, `pages/KanbanPage.test.tsx`, `e2e/kanban.spec.ts`;
testes de status/blocklist/OperationsSync ampliados. README e ROADMAP atualizados.

## Proximo corte recomendado

Inventariar e migrar a consulta das configuracoes existentes ainda restritas
ao painel legado, inicialmente read-only. Sem novas automacoes ou capacidades
comerciais. Nao iniciado; depende de aprovacao.
