# Etapa A — Incremento 4: controle explícito do scheduler

Estado: implementado e validado focalmente para revisão. Branch
`codex/preparacao-deploy`, HEAD `b4f1bed`, preservados. Nenhum incremento posterior
foi iniciado. Nenhum commit, push, pull, checkout ou reset.

## 1. Alterações implementadas

`config.scheduler_ativado()` aceita apenas MAPSCOUT_SCHEDULER=ativado ou
MAPSCOUT_SCHEDULER=desativado. Ausência equivale a desativado. Valores vazios,
booleanos textuais, capitalização diferente ou espaços adicionais são erros.
A mensagem identifica a variável sem reproduzir o valor recebido.

`web.app` lê a configuração depois de dotenv e antes de criar a engine. Não há
hot reload dessa flag; alterações exigem nova inicialização do processo. No modo
normal, configuração inválida recusa importação/inicialização antes de conectar
SQLite. A importação continua sem preparar schema ou iniciar scheduler, mesmo com
ativado explícito.

No lifespan normal, a sequência é:

1. Preservar a recusa de lifespan nos modos restritos.
2. Validar schema já preparado, conforme Incremento 3.
3. Reconciliar lotes de outro processo, independentemente da flag.
4. Iniciar o scheduler somente se SCHEDULER_ATIVADO for verdadeiro.
5. Na saída, manter parar_agendador e cancelamento/espera da avaliação local ativa.

Não foram alterados os intervalos, as funções das rotinas, o TaskManager ou a
reconciliação. Não foram acrescentados agendamentos, fila, serviço ou controle UI.
Desativado não chama obter_agendador nem configurar_tarefas_padrao.

## 2. Antes e depois

| Configuração | Antes | Agora |
|---|---|---|
| Variável ausente | Lifespan normal iniciava scheduler | Sem instância/jobs |
| desativado | Variável não controlava o scheduler | Sem instância/jobs |
| ativado | Scheduler iniciava independentemente da variável | Opt-in explícito inicia as duas rotinas |
| Valor desconhecido/vazio | Variável ignorada | ValueError explícito, sem fallback |
| Reconciliação de lotes | Executada no lifespan normal | Mantida com qualquer estado válido da flag |
| Cleanup | Parada do scheduler e cancelamento de avaliação local | Mantido |
| consulta/qualificacao | Preflight próprio e lifespan=off | Mesmas proteções, mesmo se a flag for ativado |

Os endpoints existentes já exigiam rotina registrada. Sem scheduler, GET de
automações informa parado/rotinas não registradas; POST válido de execução manual
retorna 503 em HTML e REST, sem criar jobs. ID desconhecido continua 404, e
autenticação/origem/processo/consentimento mantêm seus contratos. A flag não
bloqueia chamadas Python deliberadas às funções internas nem torna o modo normal
somente leitura; ela controla o agendamento no lifespan.

## 3. Classificação operacional anterior às alterações de deploy

Inspeção exclusivamente local. Intenção do arquivo não comprova implantação real.
Nenhuma conta, volume ou serviço operacional foi consultado.

| Configuração/procedimento | Classificação e decisão |
|---|---|
| deploy/compose.yaml | Base do procedimento operacional, também reutilizada pela validação. Apenas encaminha a variável, padrão desativado; nunca fixa ativado. |
| deploy/compose.validation.yaml | Override explicitamente descartável/artificial. Fixa desativado para não herdar opt-in operacional. |
| deploy/compose.local-validation.yaml | Demonstração artificial, lifespan=off. Fixa desativado. |
| deploy/compose.restore.yaml | Seleciona cópia para restauração/validação. Fixa desativado; eventual retorno real às rotinas exige decisão posterior explícita. |
| deploy/compose.piloto.yaml e Dockerfile.piloto | Piloto restrito, lifespan=off e política própria. Nenhuma alteração ou ativação. |
| Dockerfile | Imagem compartilhada. Nenhuma alteração neste incremento e nenhum default ativado. |
| deploy/config.example | Exemplo compartilhado, desativado explícito. Não serve como autorização de rotinas. |
| render.yaml | Configuração legada; existência de destino real não verificada. Não foi habilitada. |
| scripts/preview_frontend.py | Preview artificial. Força desativado mesmo se o operador exportou ativado. |
| scripts/start_local_validation.ps1 | Usa Compose artificial, que fixa desativado. Nenhuma ativação adicionada ao script. |

O encaminhamento usa `${MAPSCOUT_SCHEDULER-desativado}`, sem dois-pontos: somente
variável ausente recebe padrão. Um valor vazio chega à validação estrita da app e
não é normalizado silenciosamente. Os overrides artificiais prevalecem sobre o
encaminhamento da base.

Não houve ambiguidade resolvida mediante ativação automática: nenhum arquivo de
deploy passou a fixar ativado. Destinos reais não identificados, inclusive eventual
Render, ficam sem decisão de ativação. Essa decisão pertence ao operador; nenhuma
alteração foi feita em ambiente remoto para presumir autorização.

## 4. Arquivos modificados neste incremento

| Arquivo | Motivo |
|---|---|
| src/mapscout/config.py | Getter estrito com default desativado. |
| src/mapscout/web/app.py | Leitura da flag e condição apenas no início do scheduler. |
| tests/test_scheduler_control.py (novo) | Configuração, reconciliação real nos três casos, intervalos, ausência de jobs, HTTP indisponível, cleanup e isolamento restrito. |
| tests/test_automacoes.py | Fixture ativa explicitamente apenas o contrato sob teste, com SQLite artificial e operações externas mockadas. |
| tests/test_startup_readiness.py | Opt-in explícito no caso que verifica a ordem do agendamento; os demais continuam desativados. |
| tests/test_import_startup.py | Imports ativado/inválido, revisão restrita com ambas as flags e preview que recusa herdar ativação. |
| tests/conftest.py | Fixa desativado antes da coleta para não herdar opt-in do ambiente do desenvolvedor. |
| scripts/preview_frontend.py | Default artificial forçado; mutação de contexto restrita a duas fixtures conhecidas para retirar a dependência de scheduler no teste de histórico. |
| deploy/compose.yaml | Encaminhamento explícito e estrito, sem ativação automática. |
| deploy/compose.validation.yaml, compose.local-validation.yaml, compose.restore.yaml | Fixa desativado nos ambientes não operacionais. |
| deploy/config.example | Exemplo desativado. |
| deploy/PREPARACAO_SQLITE.md | Orienta opt-in exclusivamente no ambiente operacional autorizado e inventaria os overrides. |
| docs/DEPLOY_LOCAL.md e frontend/README.md | Documentam default desativado e diferença entre flag do backend e expectativa dos testes. |
| frontend/e2e/settings.spec.ts | Passa a verificar controles indisponíveis, refresh/login e recusa REST em vez de exigir scheduler ativo no preview. |
| frontend/e2e/opportunity-history.spec.ts | Usa mutação explícita de fixture de contexto, sem disparar a rotina de monitoramento. |
| frontend/infra-e2e/deployment.spec.ts | Expectativa padrão passa a off; apenas MAPSCOUT_INFRA_SCHEDULER=on pede verificação de ambiente previamente ativado. A expectativa não ativa o backend. |
| Este relatório (novo) | Registra contrato, evidências e limites. |

A rota de contexto existe somente no script de preview, fora do contrato OpenAPI
de produção. Aceita apenas preview-32/preview-42, mantém autenticação/origem do app,
altera o timestamp artificial e publica a revisão de dados já existente. Não
classifica, coleta, enriquece ou muda regras do Opportunity Engine. Seu comportamento
e a recusa de ID desconhecido foram testados sem servidor.

Os dois E2E de configurações antes centrados em execução ativa/resposta perdida
foram adaptados ao novo contrato off. Isso não certifica essas jornadas ativas no
navegador: a cobertura backend ativa foi executada, e os testes unitários React
existentes continuam separados, sem nova execução aqui. Não houve ativação do
preview apenas para manter expectativas históricas.

## 5. Testes e resultados

Rodada focal: **210 PASS, zero falhas/skips/xfail, em 28,52s**. Permanece um aviso
preexistente de depreciação Starlette/httpx; dependências não foram alteradas.

Arquivos executados:

- tests/test_scheduler_control.py;
- tests/test_automacoes.py;
- tests/test_import_startup.py;
- tests/test_startup_readiness.py;
- tests/test_auth.py;
- tests/test_web_security.py;
- tests/test_pilot_policy.py.

Os testes novos comprovam:

- ausente/desativado não instanciam scheduler, não registram nem executam jobs;
- ativado registra as rotinas existentes com 86400 e 43200 segundos;
- lote artificial de outro processo passa realmente a interrompido nos três casos;
- POST manual HTML/REST retorna 503 sem chegar ao executor quando indisponível;
- a avaliação local ativa é cancelada/aguardada na saída com ativado e desativado;
- ativado não elimina a recusa de lifespan em consulta/qualificacao;
- valor inválido recusa importação antes de conectar/criar banco;
- ativado na importação não inicia scheduler nem conecta SQLite;
- preview permanece off e oferece a fixture de contexto sem serviço;
- configuração compartilhada não habilita validação/restore/piloto.

APScheduler real foi usado apenas nos casos de contrato explicitamente ativados,
em loops de teste encerrados ao sair. Nos casos novos, os callbacks periódicos
foram substituídos por sentinelas e não executaram. Nos casos manuais existentes,
as operações de enriquecimento foram mocks controlados sobre fixtures, sem acesso
a sites ou Places. Não houve Uvicorn, serviço externo ou prospecção real.

Qualidade:

- Ruff check e format --check: PASS nos oito arquivos Python alterados/criados.
- Mypy: PASS em sete arquivos e no preview separadamente, com seus imports irmãos
  disponíveis em MYPYPATH.
- TypeScript: PASS com --noEmit --incremental false; nenhum build emitido.
- ESLint: PASS nos três arquivos TypeScript de E2E modificados.
- git diff --check: PASS.

Os primeiros apontamentos de Ruff foram linhas longas nos testes; corrigidos
antes da rodada. Não houve falha funcional na rodada focal. Não foram executados
Playwright, build Docker, Docker Compose, suite completa ou testes contra bases
operacionais. Os E2E foram apenas ajustados, tipados e lintados.

### Reprodução da rodada focal

SQLite e artefatos exclusivos sob <DIRETORIO_PRIVADO>. Bytecode/cache
pytest desativados; subprocessos com ambiente por allowlist; barreiras de rede
externa preservadas. O IPC local do TestClient exige a execução fora do sandbox,
autorizada pela ferramenta como no incremento anterior. Isso não certifica
isolamento de rede do sistema operacional ou de produção.

Os caminhos privados foram substituídos por `<DIRETORIO_PRIVADO>`. Esse placeholder não é literal; para reproduzir, use um diretório descartável novo e execute da raiz do repositório.

```bash
env -i PATH=/usr/bin:/bin \
  HOME=<DIRETORIO_PRIVADO> \
  PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
  PYTHON_DOTENV_DISABLED=1 DATABASE_URL=sqlite:///:memory: \
  PYTHONPATH=src \
  TMPDIR=<DIRETORIO_PRIVADO> \
  timeout --signal=INT --kill-after=5 120 \
  .venv/bin/python -B -m pytest \
  -p no:cacheprovider -p pytest_asyncio.plugin -o asyncio_mode=auto -c /dev/null \
  --basetemp=<DIRETORIO_PRIVADO>/focal1 \
  tests/test_scheduler_control.py \
  tests/test_automacoes.py \
  tests/test_import_startup.py \
  tests/test_startup_readiness.py \
  tests/test_auth.py \
  tests/test_web_security.py \
  tests/test_pilot_policy.py -q --tb=short
```

Em nova reprodução, usar diretório exclusivo; pytest gerencia basetemp. Os caches
Mypy também ficaram nesse diretório. Nenhum download/upgrade foi feito.

## 6. Efeitos operacionais e desenvolvimento Fedora

Desenvolvimento não precisa definir a flag: o default é desativado. A preparação
explícita do SQLite continua obrigatória antes do servidor. Reconciliar lotes no
startup continua tendo efeitos, mesmo sem automações periódicas; não usar banco
operacional para testar esse fluxo.

Instalação operacional previamente autorizada que depende das duas rotinas precisa
de `MAPSCOUT_SCHEDULER=ativado` no ambiente privado daquele projeto antes do restart
aprovado. Não copiar essa configuração para exemplos, preview, validação ou piloto.
Depois do restart, conferir estado/registro/intervalos pela API existente. Nenhum
destino real foi alterado, reiniciado ou certificado aqui.

## 7. Riscos pendentes: Windows, Docker e cobertura

- Windows não executado: configuração estrita é portátil, mas processos, locks,
  loop/scheduler e helper PowerShell precisam de validação própria.
- Docker/Compose não executados: encaminhamento e overrides verificados apenas
  estaticamente. Não se confirmou a configuração de nenhuma instalação existente.
- Sem ativação explícita, uma instalação operacional antiga perde as rotinas no
  próximo startup. Isso é a mudança deliberada do default e exige comunicação e
  ajuste do ambiente privado antes de atualizar; não há ativação automática.
- A flag é lida na importação e pode vir de dotenv no modo normal. Por isso,
  desenvolvimento/testes devem manter dotenv desabilitado quando necessário;
  fixtures e preview desta entrega já têm proteção explícita.
- Suite completa, browser e teste de longos períodos/relógio real não realizados.
  Não há certificação de execução periódica em produção ou de restart do host.
- Os modos restritos mantêm o preflight somente leitura durante a importação;
  zero conexões na importação é a garantia do modo normal, não desse preflight.

## 8. Git e critérios de aceite

Branch/HEAD inalterados e nenhum staged. O estado acumulado tem 20 arquivos
rastreados modificados (incluindo incrementos anteriores) e 58 não rastreados.
Os 56 anteriores permanecem presentes: 53 com hashes SHA256 idênticos e três
atualizados neste escopo (guia de preparação, testes de importação e readiness).
Novos: tests/test_scheduler_control.py e este relatório. Nenhum relatório anterior,
banco original, backup ou volume operacional foi alterado.

| Critério | Estado |
|---|---|
| Flag estrita, default off, erro para desconhecidos | Atendido e testado. |
| Off sem instância/jobs/execução automática | Atendido com sentinelas. |
| On mantém os dois intervalos | Atendido em SQLite artificial. |
| Reconciliação independente da flag | Atendido com transição real de lote artificial. |
| Cleanup preservado | Atendido com cancelamento/espera de tarefa local nos dois modos. |
| API indisponível sem ativação implícita | Atendido; 503 HTML/REST e demais contratos preservados. |
| Importação normal segura e piloto protegido | Atendido; regressões aprovadas e política não modificada. |
| Classificação operacional antes de editar deploy | Atendido; nenhum default ativado em arquivos compartilhados. |
| Ruff/formatação/Mypy e regressões focais | Atendido, além de TypeScript/ESLint. |
| Windows/Docker/browser/instalação real | Pendentes; não executados nem declarados aprovados. |

Incremento 4 encerrado para revisão. Nenhum trabalho dos Incrementos 5, 6 ou 7 foi
iniciado; aguardar nova autorização.
