# Abordagem e exportacao existentes no React

Entrega de 06/10/2026. Escopo aprovado: evidencias -> abordagem -> copiar ->
WhatsApp manual; lista filtrada -> previa -> consentimento quando necessario ->
download. Nenhum Opportunity Engine, novo score, diagnostico, CRM, follow-up,
Kanban, automacao ou modelo comercial novo foi implementado.

## 1. Investigacao e comportamento preservado

O gerador existente usa templates deterministas por nivel de presenca; nao chama
provedor de IA nem rede. `AiCache` armazena JSON por place/hash. A abertura do
modal legado e o download GET antigo geravam/cacheavam implicitamente, e o
download utilizava um caminho compartilhado. O exportador tratava zero como
ausencia de score. Essas fragilidades foram corrigidas neste corte.

FastAPI/banco continuam autoritativos. Cookie HttpOnly, validacao de origem em
mutacoes, React Router e TanStack Query foram mantidos. Templates, handlers e
rotas legados continuam presentes; nao houve migracao destrutiva.

## 2. Contratos REST

| Metodo / rota | Contrato / comportamento |
| --- | --- |
| GET `/api/v1/leads/{place_id}/abordagem` | `AbordagemResponse`: `cache_valido`, `ausente` ou `cache_invalido`; texto apenas quando valido; link WhatsApp derivado no backend |
| POST mesma rota | `AbordagemRequest`, `confirmar: true` estrito; retorna `cache_valido` ou `gerada` |
| GET `/api/v1/exportacoes/previa` | `ExportacaoFiltros` por query; `ExportacaoPreviaResponse` com filtros efetivos, elegiveis, bloqueados, com/sem abordagem valida |
| POST `/api/v1/exportacoes` | `ExportacaoRequest`: filtros, CSV/JSON, consentimento estrito e teto `max_geracoes`; resposta binaria com nome fixo e contagem |

Erros: 401 sem sessao, 403 origem recusada, 404 lead inexistente, 422 contrato
invalido. `FalhaComercialResponse` distingue 409 `consentimento_necessario`,
409 `falha_ancoragem` e 503 `falha_geracao`. Falhas nao expoem excecoes/caminhos.
Campos extras, consentimento falso na abordagem e formatos desconhecidos sao
recusados. OpenAPI descreve JSON/CSV binarios; os tipos TS foram regenerados.
GETs nao geram texto, gravam cache, enriquecem, classificam ou chamam rede.

## 3. Cache e ancoragem

Hash SHA-256 de JSON estruturado versionado (`versao: 2`) com place ID, nome,
site, nivel, evidencia, avaliacao, quantidade de avaliacoes, cidade, emails,
Instagram e Facebook. Sao os campos utilizados pela geracao/validacao atual.
O hash le atributos ORM mesmo apos expiracao por commit; nao depende de
`model_dump()` de uma instancia expirada.

Cache antigo/incompativel, JSON corrompido ou ancoragem recusada resulta em
`cache_invalido`, nunca em reutilizacao silenciosa. O registro mais recente
compativel e validado por Pydantic e novamente por `validar_ancoragem`. GET nao
apaga nem repara cache; POST gera e persiste apenas apos validacao positiva.

Templates comerciais foram preservados. Correcao pontual: site cadastrado sem
diagnostico nao recebe fallback dizendo ausencia de site; usa o ramo generico
existente e referencia ao cadastro real. Nao foram criados textos/modelos novos.

## 4. Frontend e cache de server state

`ApproachSection` fica no detalhe existente `/app/leads/:id`, apos a auditoria.
Exibe gancho, justificativa, WhatsApp e email opcional como texto React escapado;
nao usa HTML interpretado. Possui estados de consulta/ausencia/cache invalido,
geracao pendente, sucesso e erros. Clipboard falho permite copia manual. Link
WhatsApp exige telefone normalizado valido, HTTPS/host `wa.me` seguro e abertura
manual; nao envia mensagens nem altera status automaticamente.

`ExportControl` abre previa somente ao solicitar exportacao. Mostra contagens,
filtros aplicados, escopo de todas as paginas, ordenacao por score e formato.
Consentimento inicia desmarcado e fica vinculado a versao consultada da previa.
Reconsulta/falha exige nova confirmacao. Sem elegiveis, UI nao inicia download.

Hooks `useApproach`, `useGenerateApproach`, `useExportPreview`, `useExport` usam
TanStack Query. POST de abordagem confirma cache autoritativo do lead e invalida
previas. Exportacao pode gerar outros leads, portanto revalida familias de
abordagem/previa. Status/bloqueio invalidam previas afetadas. Sem reload, segunda
copia global dos dados, optimistic update ou retry automatico de mutacoes.
Falha ambigua exige verificar estado/previa antes de repetir. Sessao expirada
limpa dados privados e retorna ao login; resultados tardios nao reintroduzem
cache de outra sessao. Filtros/pagina continuam na URL, inclusive apos refresh.

## 5. Filtros e escopo do arquivo

Lista e exportacao REST usam a mesma `filtrar_leads`; TypeScript nao replica
regras de selecao/score/blocklist. Espacos externos de busca/cidade sao
normalizados no contrato; previa devolve filtros efetivos usados pelo POST.

| Parametro | Exportacao REST | Paridade |
| --- | --- | --- |
| busca (nome/endereco), cidade, nivel, status_lead, min_score | Todos suportados, mesma consulta da lista | Busca, nivel e status passam a ser suportados pela exportacao web nova; cidade/min_score ja existiam na biblioteca |
| pagina / limite | Aceitos no contrato como contexto, nao restringem o arquivo | Todos os resultados filtrados, nunca apenas a pagina |
| ordenacao | Mantida no contexto; arquivo sempre `score_desc`, explicitado na previa | Ordem decrescente do exportador preservada |
| parametros desconhecidos | 422 | Nao ignorados silenciosamente |
| categoria opcional da biblioteca Python | Continua na biblioteca, nao criada como filtro React | Fora do contrato web pois nao e filtro atual da lista |

Nao existe filtro atual de selecao de leads na tela ignorado pela exportacao
REST. Ordenacao/paginacao nao mudam elegibilidade e sua diferenca e explicitada.
GET legado `/exportar` continua sem filtros da tela antiga, como antes; usar o
painel React para exportacao filtrada. Nao foi apresentada falsa paridade ali.

## 6. Consentimento e exclusao autoritativa

Previa exclui blocklist antes de consultar cache e conta bloqueados entre os
resultados filtrados. POST reconsulta selecao/cache/blocklist. Abordagens ausentes
exigem `gerar_abordagens: true` e quantidade atual menor/igual a `max_geracoes`;
caso contrario 409 antes de qualquer geracao. O montador tambem revalida bloqueio
antes de ler/gerar abordagem e respeita o teto durante o processamento.

Clique em Exportar abre apenas previa; nao autoriza geracao. A checkbox informa
quantos leads exigem geracao e gravacao de cache. Download com cache completo
funciona sem consentimento para gerar e sem escrita. Essa e a alternativa util
sem geracao, preservando o arquivo completo e todas as colunas. Nao se exporta
silenciosamente apenas um subconjunto nem se inventam abordagens vazias.

O modal GET legado consulta apenas cache valido; quando ausente/invalido oferece
link para geracao explicita no React. GET `/exportar` retorna 409 com link para
previa se faltar cache, ou entrega CSV existente sem escrita. Helpers de preview
GET tambem sao leitura; testes preparam cache via POST explicitamente consentido.
CLI continua com sua acao explicita de exportacao/geracao existente.

## 7. Arquivos e seguranca

Respostas sao bytes em memoria isolados por requisicao, sem arquivo global ou
caminho interno. Download browser usa Blob temporario e revoga object URL.
`Content-Disposition` tem nome fixo, tipos corretos, `nosniff` e `no-store`.
CSV mantem UTF-8 BOM, ponto e virgula e colunas atuais; JSON mantem estrutura.
Score zero permanece zero; score NULL usa a regra existente, nao scoring novo.

Colunas: Nome, Cidade, Telefone, Nivel_Presenca, Diagnostico, Score, Site,
Avaliacao, Qtd_Avaliacoes, Emails, Instagram, Gancho_Comercial,
Abordagem_WhatsApp, Link_WhatsApp_Direto.

Correcao necessaria em CSV: texto potencialmente interpretado como formula
(`=`, `+`, `-`, `@`, inclusive apos espacos) recebe apostrofo inicial. Isso inclui
telefone textual com `+`; previne execucao em planilha. JSON preserva texto bruto.
Conteudo HTML permanece texto, nao e executado no React. URLs externas inseguras
sao recusadas; nenhuma mensagem WhatsApp e enviada automaticamente.

## 8. Paridade

- **Migrado com paridade:** gerador atual, gancho/justificativa/mensagens, cache,
  copia, WhatsApp manual, CSV/JSON, colunas, score e blocklist compartilhados.
- **Melhorado apenas na apresentacao:** hierarquia ao lado de evidencias,
  estados/retry, previa com filtros/contagens e contexto persistente da lista.
- **Ainda legado:** presets rapidos manuais de pitch, Kanban, coleta/jobs,
  automacoes e demais fluxos nao aprovados neste corte; templates mantidos.
- **Divergencias conhecidas/intencionais:** GET legado nao gera mais; arquivo
  React respeita filtros que GET legado nao recebia; React nao muda status ao
  abrir WhatsApp (legado tem handler de status no clique); CSV neutraliza formulas;
  fallback nao infere ausencia de site quando ha site cadastrado.

## 9. Verificacao executada

- Ruff e format --check: aprovados.
- Mypy: aprovado, 70 arquivos-fonte. Pytest: 320 testes aprovados.
- ESLint, TypeScript e `types:check`: aprovados, tipos regenerados por OpenAPI.
- Vitest: 84 testes aprovados, 12 arquivos.
- Build Vite: aprovado; JS 342,74 kB (105,96 kB gzip).
- Playwright real Chrome: 14 E2E aprovados, desktop/mobile, API/banco temporarios.
  Login, contexto filtrado/paginado, geracao/copiar, previa/consentimento/download,
  persistencia apos refresh, bloqueio e retorno. Capturas revisadas sem overflow.
- Checks Python equivalentes aos alvos de `make check`, sem commit/push.
  Validacao final usa dotenv desativado e bancos isolados; nao chama Places/IA.

Testes especificos incluem mudanca de email/redes/evidencia invalidando cache,
schema antigo/corrompido, ancoragem em cache hit, ausencia de escrita/geracao em
GET/previa (inclusive legado), autenticacao/origem, score zero/NULL, filtros
individuais e todas as paginas, blocklist por ID/telefone/dominio/plataforma,
consentimento/teto, arquivos concorrentes sobre sessoes independentes, HTML,
formula CSV, falhas 409/503, links, clipboard, cache e sessoes expiradas.

## 10. Arquivos principais

Backend: `ai/cache.py`, `ai/client.py`, `export.py`, `web/api.py`, `web/schemas.py`,
`web/exportacao.py`, `web/queries.py`, `web/app.py`, modal legado.
Frontend: `ApproachSection.tsx`, `ExportControl.tsx`, `queries/index.ts`,
`api/client.ts`, `api/links.ts`, `api/download.ts`, `ConfirmDialog.tsx`, paginas
de lista/detalhe, estilos e tipos gerados. Testes: `test_api_comercial.py`,
testes de componentes/download e `e2e/approach-export.spec.ts`.
Ferramentas: preview isolado, protecao de ambiente em `tests/conftest.py`.

## 11. Riscos restantes e proximo corte

`validar_ancoragem` continua sendo a heuristica existente, nao uma prova semantica
de todas as afirmacoes de todos os templates. Revisao humana segue obrigatoria.
Cache antigo e retido e nao tem unicidade/idempotencia forte: POSTs simultaneos
podem gerar registros equivalentes; arquivos concorrentes sao independentes.
Falha de exportacao apos algumas geracoes pode deixar cache parcial persistido,
sem entregar arquivo; reconsultar previa antes de repetir permite reconciliar.

Previa nao congela a base: filtros e teto sao reavaliados no POST, mas nao existe
snapshot global nem lock contra alteracoes simultaneas de elegibilidade/bloqueio.
Exportacao carrega resultados em memoria e escreve cache por lead; grandes bases
podem exigir tratamento futuro, nao foram criados jobs novos nesta entrega.
Bloqueio de exportacao nao foi expandido para uma nova regra de contato manual.
Deploy/Docker nao foram executados; E2E validados com Chrome Windows, nao todos
os browsers. Aviso de depreciacao Starlette/httpx continua sem falha de testes.

Proximo corte recomendado: consulta read-only do estado/historico dos jobs ja
existentes, apos aprovar esta entrega e confirmar sua prioridade. Sem criar
crawlers/diagnosticos/automacoes novos. Nao iniciado neste corte.
