# Etapa A — Incremento 1: caracterizacao da importacao

Data: 23/10/2026. Branch observada: `codex/preparacao-deploy`; HEAD `b4f1bed`.
Escopo: somente novos testes e este registro. Nenhum comportamento de producao
foi modificado. Incrementos seguintes continuam dependendo de nova autorizacao.

## Resultado

Execucao isolada final no Fedora/Python 3.12: **9 passed, 3 xfailed em 11,89s**.
Sem falhas inesperadas remanescentes. Ruff check/format e Mypy do arquivo novo
tambem passaram. Nao foram executados make check, suite geral, testes existentes,
Playwright, servidor, lifespan, scheduler ou Docker Compose.

Os tres xfails sao estritos e limitados a AssertionError. Representam requisitos
futuros ainda violados; nao sao funcionalidades aprovadas nem casos ignorados.
Erro no subprocesso ou violacao de isolamento usa pytest.fail, nao e absorvido
pelos xfails. Quando a implementacao corrigir o comportamento, XPASS estrito
exigira retirar a marcacao e atualizar os testes do comportamento antigo.

## Testes criados

Arquivo: [tests/test_import_startup.py](../tests/test_import_startup.py).

| Teste/casos | Objetivo e resultado final |
|---|---|
| `test_import_cria_sqlite_e_tabelas` | PASS: importacao cria arquivo e tabelas, inclusive places, assessments e search_jobs. OpenAPI disponivel; scheduler ausente; manager idle. |
| `test_import_migra_schema_e_normaliza_dados` | PASS: schema artificial antigo recebe colunas e outras tabelas; bytes mudam; UPDATE converte nivel NULL para 0 apenas quando URL e NULL/vazia. Nivel existente, score zero, status e tabela sentinela preservados. |
| `test_import_reemite_update_em_banco_ja_preparado` | PASS: apos preparacao explicita em subprocesso separado, nova importacao abre conexao e emite UPDATE, mesmo sem CREATE/ALTER pendentes. Nao implica alteracao efetiva de linhas quando nao ha candidatos. |
| `test_dotenv_desabilitado_nao_e_lido` | PASS: .env exclusivamente artificial nao e lido; tentativa de leitura seria recusada pelo audit hook. |
| `test_interface_invalida_recusa_antes_de_abrir_sqlite` | PASS: configuracao invalida falha antes de conectar/criar SQLite. |
| `test_sentinelas_barram_efeitos_antes_da_execucao` (4 casos) | PASS: verificacao das barreiras de rede, escrita externa ao diretorio, destino SQLite alternativo e inicio de servico. |
| `test_contrato_import_nao_cria_banco` | XFAIL esperado: importacao atual cria o arquivo. |
| `test_contrato_import_preserva_banco_antigo` | XFAIL esperado: importacao atual altera bytes/schema/dados do banco artificial antigo. |
| `test_contrato_import_nao_conecta_banco_preparado` | XFAIL esperado: mesmo com schema preparado explicitamente, importacao atual abre conexao SQLite. |

Todas as importacoes normais bem-sucedidas verificam tambem ausencia de scheduler
e TaskManager ocioso. Esses controles nao dependem de aguardar intervalos de jobs.

## Isolamento aplicado

- Cada caso usa tmp_path; cada probe usa um novo interpretador, cwd descartavel
  e ambiente construido por allowlist, sem secrets do ambiente do operador.
- DATABASE_URL absoluto aponta exclusivamente para artificial.sqlite do caso.
  Nao ha fallback usado nos testes nem abertura do banco original.
- Dotenv e bytecode desabilitados; HOME, caches e temporarios apontam para o caso.
- Audit hook instalado antes das dependencias: limita conexoes SQLite ao destino
  autorizado, recusa leitura de dotenv, escrita fora do caso e operacoes de rede
  ou criacao de subprocessos pelo probe. ATTACH SQLite tambem e recusado.
- Sentinelas barram criacao de scheduler, inicio de threads/tasks, Uvicorn e
  entradas de coleta, enriquecimento e operacoes do TaskManager.
- Conexoes SQLite reais recebem trace callback depois de connect retornar.
  DDL/DML observado e real; nao foi mockado preparar_banco.
- Nao se usa TestClient nem lifespan. O processo pai nao importa web.app.
- A execucao usa --noconftest. A fixture local api_key_falsa tambem substitui a
  fixture global homonima para evitar importacao nao protegida se este arquivo
  for executado futuramente com o conftest compartilhado.
- A barreira de rede e autoavaliada emitindo o evento sys.audit socket.connect,
  sem criar socket ou tentar uma conexao real. Isto nao certifica firewall do SO.

O isolamento e uma protecao de teste para os caminhos Python exercitados, nao
certificacao de confinamento contra codigo nativo arbitrario. A execucao em
Windows nao foi realizada; caminhos sao construidos com pathlib e sys.executable.

Durante o desenvolvimento do harness houve falhas inesperadas corrigidas somente
nos testes: instalacao prematura do trace no evento sqlite3.connect/handle
(Connection ainda nao inicializada no Python 3.12), bloqueio excessivo da alocacao
de sockets e comparacao de SQL sem remover whitespace inicial. Um autoprobe de
socket tambem encontrou PermissionError do sandbox antes do evento connect;
foi substituido pelo evento sintetico, sem flexibilizar bloqueios de conexao.
As rodadas intermediarias nao sao resultado de aceitacao do produto.

## Dependencias e atualizacoes conjuntas

Inventario abaixo obtido por leitura; os consumidores nao foram executados.

| Consumidor | Dependencia confirmada e acao futura |
|---|---|
| [web/app.py:111](../src/mapscout/web/app.py#L111) | cria engine e prepara banco no import. Lifespan reconcilia lotes e pode gravar antes do scheduler; nao confundir desativar scheduler com tornar startup read-only. |
| [tests/conftest.py:19](../tests/conftest.py#L19) e fixture api_key_falsa | definem SQLite em memoria para a engine global e importam app na fixture autouse. Remover preparacao implicita pode deixar essa engine global sem tabelas. A fixture engine_memoria ja cria tabelas explicitamente e deve ser preservada. |
| [test_api_v1.py:29](../tests/test_api_v1.py#L29), [test_entrada.py:18](../tests/test_entrada.py#L18) | entram em TestClient com lifespan e substituem obter_sessao, mas nao _engine. O startup pode acessar outra engine sem schema; alinhar engine preparada e dependencia na mesma mudanca. |
| [test_automacoes.py:35](../tests/test_automacoes.py#L35) | substitui _engine por engine preparada. Futuro scheduler opt-in exige habilitacao explicita nos casos que verificam registro, intervalos e execucao manual. |
| [test_operacoes.py:53](../tests/test_operacoes.py#L53), [test_web_jobs.py:18](../tests/test_web_jobs.py#L18) | possuem banco preparado/override de _engine. Preservar alinhamento e revisar expectativa do scheduler nos casos com lifespan. Nao dependem todos de DDL implicito. |
| [test_web.py:13](../tests/test_web.py#L13) | usa TestClient fora de context manager e override de sessao. Nao presumir que exercita o startup; nao adicionar lifespan automaticamente. |
| [test_opportunity_batch_admission.py:186](../tests/test_opportunity_batch_admission.py#L186) | prepara SQLite e testa restart em subprocesso com lifespan real. Preservar reconciliacao independente do scheduler e banco preparado explicitamente. |
| [test_pilot_policy.py:228](../tests/test_pilot_policy.py#L228) | prepara schema explicitamente para preflight. Preservar recusa sem escrita, referencias, estados residuais e lifespan=off; nenhuma mudanca de politica necessaria. |
| [preview_frontend.py:23](../scripts/preview_frontend.py#L23) | cria diretorio temporario, importa app e insere fixtures via _engine antes do servidor. Precisa preparar explicitamente antes do seed; habilitar scheduler simulado para jornadas que dependem de rotinas. Playwright depende desse preview. |
| scripts/preview_catalog.py, preview_batches.py e preview_processes.py | registram rotas de fixtures usadas pelo preview principal. Receber banco preparado continua responsabilidade do chamador; revisar sequencia junto com preview_frontend. |
| [generate-types.mjs:9](../frontend/scripts/generate-types.mjs#L9) | importa app para OpenAPI em SQLite em memoria, sem lifespan. Nao precisa de schema para gerar tipos; deve continuar funcionando sem migracao. Nao reintroduzir preparacao para satisfazer esse consumidor. |
| [Dockerfile:44](../Dockerfile#L44), deploy/compose.yaml e compose.validation.yaml | iniciam Uvicorn sem etapa explicita de preparacao. Em volume vazio dependem do import atual; procedimento de preparacao e futura habilitacao operacional do scheduler precisam acompanhar a remocao. Restore tambem precisa de verificacao de schema, sem atualizar implicitamente a copia restaurada. |
| [start_local_validation.ps1:47](../scripts/start_local_validation.ps1#L47), deploy/compose.local-validation.yaml | sobem backend/healthcheck antes de executar seed, com lifespan=off. Seed ja prepara explicitamente, mas sua ordem devera ser revista se startup passar a recusar banco ausente. Hoje /health retorna constante e nao valida schema. |
| [seed_deployment_validation.py:16](../scripts/seed_deployment_validation.py#L16) | prepara explicitamente o banco autorizado. Preservar sua verificacao de destino; nao generalizar para banco pessoal. |
| [seed_piloto_artificial.py:48](../scripts/seed_piloto_artificial.py#L48), piloto_runtime.py, compose.piloto.yaml | seed offline prepara antes do up; app restrita valida banco existente e usa lifespan=off. Ordem e politicas devem permanecer intactas. |
| [cli.py:108](../src/mapscout/cli.py#L108), tests/test_prontidao.py e testes de migracao | CLI possui chamadas explicitas de preparacao/criacao. Nao dependem da importacao de web.app para isso; preservar essas chamadas no incremento futuro. |
| Makefile api, frontend/README.md e docs/DEPLOY_LOCAL.md | comandos de desenvolvimento/procedimentos precisam orientar preparacao explicita e scheduler desativado. Atualizar instrucoes ativas sem reescrever relatorios historicos preservados. |

## Reproducao isolada

Executar somente em etapa autorizada, com dependencias ja instaladas. Comando da
rodada final Linux (o diretorio foi exclusivo; nao reutilizar o basetemp de outra
execucao, pois pytest gerencia seu conteudo):

As ocorrências de `<DIRETORIO_PRIVADO>` abaixo são placeholders editoriais, não caminhos literais. Para reproduzir, execute da raiz do repositório e substitua o placeholder por um diretório descartável novo.

```bash
env -i PATH=/usr/bin:/bin \
  HOME=<DIRETORIO_PRIVADO> \
  PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
  TMPDIR=<DIRETORIO_PRIVADO> \
  .venv/bin/python -B -m pytest \
  --noconftest -p no:cacheprovider -c /dev/null \
  --basetemp=<DIRETORIO_PRIVADO>/round3 \
  tests/test_import_startup.py \
  -q -r xX --tb=short
```

Sem uv sync, downloads ou plugins automaticos. Mypy recebeu cache-dir exclusivo
dentro do mesmo diretorio temporario; Ruff foi executado sem cache e somente no
arquivo de teste novo. Artefatos descartaveis permanecem em /tmp; nenhum cleanup
ou exclusao de arquivos existentes foi executado nesta etapa.

## Proximo incremento e limites

Ha base tecnica para propor o Incremento 2 (preparacao explicita), somente apos
nova autorizacao. Riscos principais: aceitar destino ambiguo/existente, criacao
nao exclusiva, construcao de URL Windows, liberacao de conexoes e importacao
acidental de web.app pela nova CLI. Deve ter caminho obrigatorio e testes de
recusa sem escrita. Nao remover ainda a preparacao global apenas para tornar os
xfails verdes: preview, fixtures com lifespan e entrada operacional precisam de
atualizacao conjunta em incremento proprio.

Arquivos criados nesta etapa: tests/test_import_startup.py e este documento.
Nenhum arquivo preexistente foi editado; documentos preservados, banco original,
codigo de producao e politicas do piloto ficaram fora das alteracoes.
