# Etapa A — Incremento 3: importação segura e preparação separada

Estado: implementação e validação focal concluídas para revisão. Branch
`codex/preparacao-deploy`, HEAD `b4f1bed`, preservados. Sem commit/push/pull.

## 1. Bloqueador original e decisão autorizada

A implementação foi inicialmente interrompida porque o Dockerfile iniciava Uvicorn
sem preparação prévia e o lifespan consultava lotes antes de iniciar o scheduler.
Retirar apenas a preparação global quebraria o primeiro startup em volume vazio.
A ampliação posterior autorizou adaptar o procedimento operacional: preparar por
comando separado, verificar cada retorno e só depois iniciar servidor.

Não houve acesso a qualquer volume para determinar seu estado. O bloqueador foi
identificado por leitura, não por execução de infraestrutura. O fluxo artificial
local usava lifespan=off, health constante e seed posterior ao up; não se afirmou
que ele necessariamente falhava. Sua ordem agora também é explícita antes do up.

## 2. Comportamento implementado

- `web.app` mantém app, engine, rotas e dependências, mas não chama preparar_banco.
- No modo normal, importar o módulo e obter OpenAPI não conecta nem escreve SQLite,
  mesmo com banco ausente, antigo ou já preparado.
- O lifespan chama validar_banco_preparado ANTES da reconciliação e do scheduler.
  Em SQLite arquivo, uma engine separada mode=ro inspeciona tabelas, colunas, PKs e
  FKs exigidas. Banco ausente é recusado antes de abrir conexão; banco incompatível
  é recusado sem correção e sem conectar a engine operacional.
- A reconciliação e o scheduler permanecem iguais depois dessa validação. Não foi
  implementado controle de ativação do scheduler. Nos testes, apenas as entradas
  do scheduler foram mockadas; nenhum agendador real foi iniciado.
- Nenhuma preparação foi transferida para lifespan, requisição HTTP ou entrypoint.
- A CLI recebeu apenas o entrypoint de módulo para permitir `python -m mapscout.cli`.
  Ele chama o mesmo main do Incremento 2. A imagem usa --no-install-project e não
  dispõe necessariamente do console script mapscout.

**Exceção intencional preservada:** nos modos consulta/qualificacao, o preflight do
piloto continua lendo o banco em mode=ro DURANTE a importação. Removê-lo mudaria a
política de isolamento, o que não foi autorizado. Dois testes importam realmente
nesses modos e comprovam preservação dos bytes e ausência de DDL/DML. Portanto,
zero conexões na importação é uma garantia do modo normal; não se faz essa afirmação
para o preflight restrito. Os modos restritos continuam exigindo lifespan=off.

## 3. Arquivos e justificativa individual

| Arquivo | Alteração neste incremento |
|---|---|
| src/mapscout/web/app.py | Remove preparação global e acrescenta validação de schema antes da reconciliação. |
| src/mapscout/db/readiness.py (novo) | Introspecção sem preparação; erro claro para banco ausente/incompatível e liberação da engine de leitura. |
| src/mapscout/cli.py | Adiciona somente `if __name__ == '__main__'` sobre o comando já existente, permitindo a invocação explícita na imagem. |
| tests/test_import_startup.py | Converte os três xfail em regressões normais; atualiza caracterizações antigas e prepara arquivos novos pela CLI; testa preview, módulo CLI e importação restrita. |
| tests/test_startup_readiness.py (novo) | Testa validação, ordem do lifecycle, HTTP sem preparo, seed artificial e fluxo operacional estático. |
| tests/conftest.py | Prepara fixture SQLite em tmp_path pela CLI. Mantém o nome histórico engine_memoria, mas agora usa arquivo. Alinha _engine global à fixture para evitar que o lifespan acesse outra engine sem schema. Acrescenta barreiras de rede nos testes. |
| tests/test_pilot_policy.py | Apenas troca as duas preparações de arquivos novos pela CLI. Assertions, permissões artificiais, allowlists e política de produção não mudam. |
| scripts/preview_frontend.py | Prepara arquivo exclusivo antes da importação e do seed; libera engine antes de remover o diretório temporário, inclusive em erro. |
| scripts/seed_deployment_validation.py | Exige schema preparado em vez de migrar dentro do seed. Mantém a restrição de destino e os dados artificiais existentes. |
| scripts/start_local_validation.ps1 | Ordem build → CLI explícita → seed → up, com recusa em cada retorno não zero. Sem serviço novo. |
| Dockerfile | Somente comentário apontando o procedimento explícito. CMD continua exclusivamente Uvicorn; nenhum preparo automático. |
| deploy/compose.yaml | Permite selecionar MAPSCOUT_SQLITE_FILE explicitamente; mantém o default histórico para volumes já preparados. Sem novo serviço, dependência ou alteração de isolamento. |
| deploy/config.example | Exemplo não secreto para um arquivo de instalação nova. Não foi criada configuração privada. |
| deploy/PREPARACAO_SQLITE.md (novo) | Procedimentos separados para desenvolvimento, instalação nova e atualização autorizada, sem executar nenhum deles. |
| docs/DEPLOY_LOCAL.md e frontend/README.md | Corrigem instruções ativas que dependiam da preparação implícita; registram os pré-requisitos e limites atuais. |
| Este relatório | Atualiza a decisão de bloqueio anterior com a autorização recebida e os resultados. |

Não foram alterados db.session, migrações, regras do Opportunity Engine,
reconciliação, scheduler, autenticação ou web.pilot_policy. Relatórios históricos
dos Incrementos 1/2 e demais documentos preservados não foram reescritos.

## 4. Novo fluxo explícito

Exemplo fictício, com diretório previamente existente:

```text
mapscout preparar-banco --arquivo /caminho/absoluto/dev/artificial.sqlite
```

Conferir sucesso e configurar DATABASE_URL para o mesmo arquivo antes de iniciar
o servidor por comando separado. Em container, usar a mesma imagem/projeto/volume
com `run --rm --no-deps backend python -m mapscout.cli preparar-banco --arquivo ...`,
conferir o retorno e só depois executar up em etapa autorizada.

Arquivo existente nunca recebe atualização automática. O procedimento exige
autorização específica, preservação independente prévia e confirmação canônica
exata com --atualizar-existente e --confirmar-arquivo. Nenhuma atualização de banco
existente foi executada nesta etapa; a preparação dos testes foi somente de arquivos
artificiais novos. Consulte [procedimento completo](../deploy/PREPARACAO_SQLITE.md).

## 5. Testes e checks executados

Rodada final focal: **167 PASS em 20,58s; zero falhas, skips ou xfail**.
Os três antigos xfail passaram como testes normais. Um aviso de depreciação
Starlette/httpx permanece; dependências não foram alteradas para eliminá-lo.

Arquivos executados:

- tests/test_import_startup.py;
- tests/test_startup_readiness.py;
- tests/test_auth.py;
- tests/test_web_security.py;
- tests/test_pilot_policy.py.

Cobertura confirmada: importação/OpenAPI sem banco; preservação de schema antigo
e bytes; ausência de conexão no modo normal; preflight restrito somente leitura;
CLI por módulo; preview com 61 empresas artificiais e uvicorn.run substituído por
inspeção em memória; banco ausente, vazio, ilegível, sem tabela/coluna/PK/FK; ordem
validação → reconciliação real → entrada mockada de scheduler; autenticação e
leituras HTTP sem DDL/DML; seed com 31 empresas artificiais após preparação;
ordem estática da preparação local e ausência de preparo automático no CMD/app.

Ruff check e format --check: PASS nos nove arquivos Python alterados/criados.
Mypy: PASS em oito arquivos de código/teste e PASS separado no preview. O preview
foi conferido com scripts no MYPYPATH para resolver seus imports irmãos; separar
as invocações evita atribuir dois nomes de módulo ao mesmo script de seed.
git diff --check: PASS.

Não foram executados make check/suite geral, Playwright, Docker build/Compose,
servidor Uvicorn, scheduler, crawler ou prospecção. Os testes de atualização de
banco antigo do Incremento 2 não foram reexecutados. Schemas incompatíveis foram
construídos/manipulados apenas como fixtures artificiais, nunca corrigidos pelo
startup. Nenhum banco real, backup ou volume operacional foi acessado.

### Ambiente e falhas intermediárias

Os casos usam tmp_path/TemporaryDirectory sob <DIRETORIO_PRIVADO>,
dotenv/bytecode/cache pytest desabilitados, ambiente de subprocessos por allowlist
e sentinelas de rede/serviços. As conexões dos probes são limitadas aos destinos
artificiais. Não há listener HTTP: TestClient usa ASGI e IPC local em memória.

O sandbox bloqueou send em socketpair local (PermissionError), impedindo o portal
do TestClient de avançar. As execuções travadas foram interrompidas. A rodada HTTP
foi então executada fora do sandbox com autorização da ferramenta, mantendo bancos
temporários, barreiras de rede externa e scheduler mockado. Não foi desabilitada a
política do piloto nem iniciado serviço para contornar o problema.

Fora do sandbox, surgiu uma sondagem IPv6 local de urllib3 durante importação de
requests/tldextract. O probe passou a desabilitar essa sondagem antes de importar
dependências, sem permitir bind externo. Houve também falhas intermediárias de
import no próprio probe e ajustes de Ruff/Mypy; todos foram corrigidos antes da
rodada final. Esses resultados intermediários não foram classificados como PASS.

Comando da rodada final, executado com permissão para o IPC local:

Os caminhos privados foram substituídos por `<DIRETORIO_PRIVADO>`. Esse placeholder não é literal; para reproduzir, use um diretório descartável novo e execute da raiz do repositório.

```bash
env -i PATH=/usr/bin:/bin \
  HOME=<DIRETORIO_PRIVADO> \
  PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
  PYTHON_DOTENV_DISABLED=1 DATABASE_URL=sqlite:///:memory: \
  PYTHONPATH=src \
  TMPDIR=<DIRETORIO_PRIVADO> \
  timeout --signal=INT --kill-after=5 90 \
  .venv/bin/python -B -m pytest \
  -p no:cacheprovider -c /dev/null \
  --basetemp=<DIRETORIO_PRIVADO>/focal4 \
  tests/test_import_startup.py \
  tests/test_startup_readiness.py \
  tests/test_auth.py \
  tests/test_web_security.py \
  tests/test_pilot_policy.py -q --tb=short
```

Usar diretório exclusivo em nova reprodução; pytest gerencia basetemp. Não instalar
dependências ou reaproveitar diretórios de outra execução implicitamente.

## 6. Riscos e limites pendentes

- Linux/Fedora: testes locais acima aprovados; imagem e deploy real não validados.
- Windows: não executado. Path.as_uri/paths nativos foram usados, mas locks,
  permissões, filesystem e comportamento do script PowerShell continuam pendentes.
  O helper ainda usa Get-NetTCPConnection; não é um helper Fedora certificado.
- O validador compara shape/PK/FK, não tipos/defaults/CHECKs/índices completos,
  histórico de versões ou qualidade dos dados. Não substitui ensaio de migração.
- Reconciliação e scheduler ainda têm efeitos após o schema ser aceito. Importação
  segura não significa startup ou aplicação normal somente leitura.
- lifespan=off ignora a validação normal. O preflight do piloto é preservado; o
  health constante isoladamente não comprova schema pronto em outros ambientes.
- A fixture engine_memoria passou a usar arquivo temporário. Interfaces foram
  mantidas e os consumidores focais aprovados; o restante da suite não foi executado.
- Compatibilidade de ambientes antigos não foi certificada. Instalação com schema
  incompatível deve parar e solicitar procedimento autorizado, sem recuperação
  automática. Preservação e restauração reais continuam fora desta validação.

## 7. Estado Git e critérios de aceite

Branch/HEAD preservados; nenhum staged, commit, push, pull, checkout ou reset.
Há 12 arquivos rastreados modificados no estado local, incluindo cli.py que já
continha o Incremento 2. Há 56 arquivos não rastreados: os 53 anteriores e três
novos (readiness.py, test_startup_readiness.py e o guia de preparação).
Dos anteriores, somente test_import_startup.py e este relatório recebem mudanças
autorizadas. Os outros 51 têm preservação conferida por SHA256. Nenhum foi apagado.

| Critério | Estado |
|---|---|
| Três xfail convertidos e aprovados | Atendido. |
| Importação normal/OpenAPI sem conexão ou escrita SQLite | Atendido com probes de arquivo ausente, antigo e preparado. |
| Preservação dos modos restritos | Atendido; leituras do preflight intencionalmente mantidas. |
| Preparação explícita antes do servidor | Implementado e verificado estaticamente; CLI/fixtures exercitadas artificialmente. |
| Ausente/incompatível recusa antes de reconciliar/agendar | Atendido nos testes de lifecycle, sem correção automática. |
| Consumidores ajustados e justificados | Atendido no escopo focal; preview e seed testados sem servidor. |
| Regras, migrações, scheduler e política preservados | Fontes desses mecanismos sem alterações. |
| Ruff, formatação e Mypy dos Python alterados | Atendido. |
| Execução de Compose/imagem/procedimento operacional | Não realizada, por restrição; não declarada validada. |
| Execução em Windows e suite completa | Não realizadas; permanecem limites explícitos. |

Incremento 3 encerrado para revisão. Nenhum incremento de controle do scheduler ou
trabalho posterior foi iniciado; aguardar nova autorização.
