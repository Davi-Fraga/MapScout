# Google Places — gate público de dados reais

**Consulta: 02/12/2026. Resultado: NO-GO operacional para coleta real; R$ 0 estrito.**
Investigação pública da fase 5, não parecer jurídico conclusivo. Nenhum direito
de uso é inferido de disponibilidade técnica, gratuidade, chave ou aceite humano.
Teto liberado por esta investigação: **0 chamadas e 0 estabelecimentos**.
Recomenda-se manter quota MapScout 0; configuração efetiva não foi inspecionada.

## Escopo e evidência local

`git pull` foi a primeira operação: falhou por ausência de upstream na branch
`codex/preparacao-deploy`; `git pull origin main` concluiu `Already up to date`.
HEAD: `b4f1bed70c958ff21b2e993771bb4a6a66bdb623`. Havia amplo diff preexistente;
a leitura considera o working tree, inclusive o coletor modificado, não só o HEAD.

Lidos `src/mapscout/sources/places_api.py`,
`docs/DEPLOY_RENDER_SUPABASE_VIABILIDADE_E_PLANO.md` e a fase 5 de
`docs/superpowers/plans/2026-12-02-prontidao-render-e-dados-reais.md`.
Web limitada a documentação e termos oficiais Google. Sem requisições à API,
contas, billing real, .env, valores de chaves, bancos, empresas ou contato.
Única criação desta tarefa: este documento; sem alterações de core, importador,
feature, commit, push ou deploy. Guia do operador/skill consultados no Notion
em leitura; resultado mantido apenas no destino de repositório solicitado.

**Certeza:** A = texto oficial ou código observado; I = implicação operacional
conservadora para o fluxo pretendido; D = desconhecido, bloqueia liberação.
Data de consulta de todas as fontes abaixo: 02/12/2026. Não houve auditoria
completa de persistência, telas, exportadores ou infraestrutura.

## Matriz de dados, uso e ciclo de vida

Todos os campos Places abaixo vêm de **Text Search (New)**, não de coleta
independente no site do estabelecimento. Os usos são os pretendidos para o gate;
o cliente isolado prova solicitação/parse, não prova cada destino no aplicativo.

Regras comuns: **R** = sem permissão expressa de cache identificada para esse
campo, bloquear persistência. **Atribuição G** = Google Maps visível junto ao
conteúdo, distinguido de outras fontes; incluir atribuições de terceiros quando
fornecidas. Fonte: [políticas][P]. **B/H** = exportação, backup e histórico.

| Dados solicitados / SKU Text Search | Uso pretendido | Retenção / descarte | Atribuição | B/H e certeza / fonte |
|---|---|---|---|---|
| `id` / Essentials IDs Only | Identificar/reconsultar lugar | ID pode ser guardado indefinidamente; revisão recomendada após 12 meses | Não autoriza remover atribuição de conteúdo exibido | Exceção de armazenamento do ID não concede redistribuição geral nem libera o registro completo; histórico só de IDs exige avaliar finalidade. A/I: [P], [ID], [S] |
| `displayName` (texto/idioma), `formattedAddress` / Pro | Catálogo e detalhe | R | G | Bloquear cópia persistente em B/H. A/I: [T], [P], [F] |
| `location.latitude`, `location.longitude` / Pro | Localização | Cache até 30 dias corridos; excluir depois | G | B/H não pode prolongar prazo; sem arquivo histórico permanente. A/I: [S], [F] |
| `nationalPhoneNumber`, `websiteUri` / Enterprise | Contato/link no detalhe | R | G | Bloquear B/H; URI retornado não é licença para conteúdo do site. A/I: [T], [F] |
| `rating`, `userRatingCount` / Enterprise | Indicadores de avaliação | R | G | Bloquear séries históricas/snapshots em B/H. A/I: [T], [F] |
| `businessStatus`, `types`, `primaryTypeDisplayName` (texto/idioma) / Pro | Estado/categorização | R | G | Bloquear B/H persistentes. A/I: [T], [F] |
| `googleMapsUri` / Pro | Link para Maps | R; não confundir URI com `id` | G ao exibir conteúdo | Nenhuma exceção específica de B/H identificada. A/D: [P], [F] |
| `nextPageToken` / Essentials IDs Only | Paginação transitória | Sem exceção de armazenamento identificada; não arquivar | Não é conteúdo de apresentação | Não tratar como Place ID. A/D: [Q], [F] |
| `RegistroChamada`: endpoint, timestamp, contagem, field mask, status HTTP | Auditoria local de tentativas | Metadados gerados pelo cliente; prazo interno não definido | Não confundir com conteúdo Google | D: avaliar contagens/associações derivadas; não declarar livre retenção de todos os metadados. Código; [T] |
| Scores, oportunidades, fingerprints, snapshots, cópias e diferenças temporais | Qualificação/histórico pretendidos | Não são campos da resposta; não recebem exceção por serem derivados | Proveniência precisa ser preservada | D/I: não aprovar sem mapa de dependências e base aplicável; [T] restringe criação de conteúdo derivado |

**Uso:** os [termos gerais, §3.2.3][T] restringem extração/exportação, cache e
conteúdo derivado; mencionam diretórios/listagens e criação/ampliação de produtos
publicitários. Isso é bloqueador material para catálogo comercial persistente e
qualificação baseada em Places (I), sem afirmar enquadramento jurídico definitivo.
Atribuição ou refresh de 60 dias não corrigem falta de permissão.

Os [termos específicos, §§15.1–15.3][S] permitem uso sem mapa, vedam combinação
com mapa não Google e delimitam o cache de coordenadas. A exceção de latitude/
longitude não abrange endereço ou todo o objeto `location` por associação.

**Descarte e recuperação (I):** antes de qualquer liberação, demonstrar alcance
sobre banco, snapshots, logs com payload, dumps, réplicas e backups. Restore não
pode ressuscitar conteúdo expirado; reconsulta não autoriza preservar versões
antigas. Não se identificou exceção geral de backup. Nenhum descarte foi executado.

**Lacuna de atribuição (A/D):** o mask/modelo observados não incluem
`places.attributions`; adequação das telas e captura de terceiros não comprovadas.
O mask não solicita fotos nem texto de reviews; não confundir `rating` com review.

## Field mask, SKUs e orçamento

`montar_field_mask()` prefixa os 12 campos com `places.` e acrescenta
`nextPageToken`, sem wildcard. `displayName` é nome legível; `name`, que não é
solicitado, é nome de recurso. A coluna relevante é **Text Search**, não Place
Details. Classificações por campo na matriz: [tabela oficial][F].

O maior SKU pedido determina a cobrança: o mask atual aciona **Text Search
Enterprise**, inclusive se um campo vier ausente. Não soma tarifas Pro e
Enterprise por campo. Fontes: [billing][U] e [gatilhos do SKU][K].

| SKU global Text Search | Free usage cap mensal publicado | Primeiro nível pago, USD por 1.000 eventos |
|---|---:|---:|
| Essentials (IDs Only) | Unlimited | Sem tarifa na tabela |
| Pro | 5.000 | US$ 32 |
| Enterprise — mask atual, `E967-44BC-B44D` | 1.000 | US$ 35 |

Fonte: [lista global][C]. Valores públicos, não saldo da conta e não quantidade
garantida de empresas. IDs Only é distinção documental; não proposta de alteração
do coletor nem forma de contornar licença. `PlaceResposta.nome` é obrigatório:
trocar só o mask para IDs não comprovaria compatibilidade do cliente atual.

O evento do SKU é uma requisição bem-sucedida com campos Enterprise ([K]).
O cliente usa até 3 páginas de 20 e até 3 tentativas por página em 429/5xx:
até **9 tentativas HTTP por busca**, se a execução alcançar todos esses limites.
Cada página é outra requisição; tentativas não equivalem automaticamente a eventos
faturados. Não presumir retries gratuitos nem multiplicar 1.000 por 60 para
prometer amostra. Resultados podem repetir/variar. [Paginação][Q].

[Billing Places][U] exige faturamento habilitado e autenticação; quota por minuto
é por método/projeto. RPM não é saldo gratuito mensal. [Visão de preços][O]
agrega consumo dos projetos ligados à mesma conta. O crédito mensal de US$ 200
descrito como válido até 28/02/2025 não é benefício atual a presumir.

[Controle de custos][M]: alertas não interrompem cobrança; quota e billing podem
divergir, e billing pode atrasar até 48h. O exemplo público 1.000/31 → 32/dia
não é teto aprovado aqui: faltam saldo inicial, consumo compartilhado, quotas
aplicáveis, unidade, margens e controle de todos os emissores. Teto diário local
isolado não garante R$ 0. Sem comprovação desses controles, **quota liberada 0**.

## Dependências dos operadores e desconhecidos bloqueantes

| Responsável / requisito | Evidência ainda necessária; nenhuma ação autorizada nesta etapa |
|---|---|
| Operador contratual | Titular, endereço de billing e termos efetivamente aplicáveis; país dos lugares não define regime. [S] é não EEA; EEA tem termos próprios. Eventual contrato especial não verificado |
| Responsável pelo produto/licenciamento | Finalidade de catálogo/qualificação, derivados e histórico; cobertura expressa para cada uso. Aceite humano não cria exceção |
| Operador Google autorizado | Projeto/API, vínculo de billing, regime de preços e consumo de todos os projetos/rotas que compartilham SKU; saldo restante e janela mensal |
| Operador técnico autorizado | Restrições de chave sem expor seu valor; quotas efetivas disponíveis, paginação/retries e emissores concorrentes; bloqueio antes de ultrapassar envelope comprovado |
| Operador de dados/produto | Proveniência por campo, atribuição real e tratamento de terceiros; descarte verificável em histórico/exportações/backups e restore |

**Decisão:** concluída a investigação pública; fase 5 integral permanece bloqueada
nas evidências acima. Fonte incompatível deve ser recusada para o fluxo proposto.
Não recomendar scraping, coleta experimental, rotação de contas/projetos, troca
de banco, cópia manual ou remoção de atribuição como contorno. Eventual escolha
de fonte com licença compatível ou mudança de escopo exige decisão posterior;
nenhuma fonte substituta foi pesquisada ou implementada.

## Fontes primárias e datas

Todas acessadas publicamente em 02/12/2026; certeza A sobre o texto consultado,
sem prova de contrato, saldo ou configuração particulares. Datas abaixo são as
de atualização exibidas, quando verificadas; não representam aceite contratual.

| Ref. | Fonte e seção consultada | Atualização verificada |
|---|---|---|
| P | [Policies and attributions][P]: armazenamento, exceções, atribuição | 09/11/2026 UTC |
| T | [Maps Platform Terms][T]: §§3.2.2–3.2.3 | Página Current; data de revisão não confirmada |
| S | [Service Specific Terms][S]: Google IDs §3; Places §15 | Página Current; data de revisão não confirmada |
| ID | [Place IDs][ID]: guardar/atualizar identificadores | Não registrada |
| F | [Place Data Fields][F]: coluna Text Search | 09/11/2026 UTC |
| Q | [Text Search][Q]: FieldMask e paginação | Não registrada |
| U | [Usage and Billing][U]: maior SKU, billing e quotas | 09/11/2026 UTC |
| K | [Places SKU details][K]: Text Search Enterprise | 11/11/2026 UTC |
| C | [Global pricing list][C]: Places New | 17/11/2026 UTC |
| O | [Pricing overview][O]: free usage e agregação | Não registrada |
| M | [Manage costs][M]: quotas versus billing, budgets | Não registrada |

## Verificação da entrega

Revisão documental e do field mask estático, sem importar/executar o coletor.
Sem testes de aplicação ou `make check`: não houve implementação nem commit/push;
este documento não certifica os checks do diff preexistente. Subagentes: nenhum.
Releitura e comparação final do status Git restritas à entrega documental.

[P]: https://developers.google.com/maps/documentation/places/web-service/policies
[T]: https://cloud.google.com/maps-platform/terms
[S]: https://cloud.google.com/maps-platform/terms/maps-service-terms
[ID]: https://developers.google.com/maps/documentation/places/web-service/place-id
[F]: https://developers.google.com/maps/documentation/places/web-service/data-fields
[Q]: https://developers.google.com/maps/documentation/places/web-service/text-search
[U]: https://developers.google.com/maps/documentation/places/web-service/usage-and-billing
[K]: https://developers.google.com/maps/billing-and-pricing/sku-details/places
[C]: https://developers.google.com/maps/billing-and-pricing/pricing
[O]: https://developers.google.com/maps/billing-and-pricing/overview
[M]: https://developers.google.com/maps/billing-and-pricing/manage-costs
