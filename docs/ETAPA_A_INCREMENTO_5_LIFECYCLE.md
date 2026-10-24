# Etapa A — Incremento 5: segurança do ciclo de vida

Data: 23/10/2026. Implementação concluída exclusivamente neste incremento.
Branch `codex/preparacao-deploy`, HEAD `b4f1bed`, preservados. A restrição específica
desta tarefa de não executar pull prevaleceu sobre a orientação geral de AGENTS.md.
Não houve commit, push, pull, checkout ou reset.

## Falhas identificadas e correção

O código anterior executava cleanup somente depois de um yield bem-sucedido.
Uma exceção ou CancelledError durante o lifespan pulava tanto a parada do scheduler
quanto o cancelamento/espera da avaliação local. Uma falha em iniciar_agendador
podia deixar instância/jobs parciais ou scheduler já iniciado sem cleanup. Uma
falha na reconciliação não passava pelo cancelamento local. Uma exceção em
parar_agendador também impedia esse cancelamento.

O lifespan agora usa try/finally envolvendo reconciliação, inicialização e yield.
Uma flag local marca a tentativa de inicialização ANTES da chamada: a parada
existente é invocada inclusive quando a inicialização falha parcialmente. Sem
opt-in ou se a reconciliação falha antes dessa tentativa, não se chama a parada.
O helper existente já descarta instâncias não iniciadas e pede shutdown das ativas.
Um segundo finally garante o cancelamento e a espera da avaliação local mesmo
quando parar_agendador lança erro. Continua sendo suprimido apenas o CancelledError
da avaliação aguardada; erros não são convertidos em sucesso.

A recusa dos modos consulta/qualificacao e a validação do banco continuam ANTES
do bloco operacional. Banco ausente/incompatível não chega à reconciliação nem ao
scheduler. A reconciliação continua independente de MAPSCOUT_SCHEDULER. A sessão
continua protegida pelo context manager existente. A engine global continua com
seu ciclo de vida compartilhado anterior; não foi acrescentado dispose global.

Não mudaram scheduler.py, TaskManager, reconciliação, intervalos, regras do Engine,
autenticação, política do piloto ou configurações operacionais. Não há fila,
serviço, timeout ou política de recuperação novos.

## Arquivos desta entrega

- Modificado: `src/mapscout/web/app.py`, somente proteção do lifespan.
- Criado: `tests/test_lifecycle.py`, 14 casos parametrizados.
- Criado: `docs/ETAPA_A_INCREMENTO_5_LIFECYCLE.md`, este relatório.

Todos os demais arquivos com alterações acumuladas e todos os não rastreados
preexistentes foram preservados. O inventário SHA256 anterior à edição e a
comparação final identificaram somente app.py como arquivo preexistente alterado.
Os relatórios dos Incrementos 1 a 4 permanecem intactos.

## Testes e resultados finais

**224 PASS**, zero falhas/skips/xfail, em 29,65s: os 210 testes focais do Incremento
4 e os 14 novos. Permanece um aviso de depreciação Starlette/httpx preexistente.
Separadamente, **33 PASS**, zero falhas/skips/xfail, em 2,36s, do Incremento 2.
Total das duas rodadas finais: **257 aprovados**.

Bateria focal: test_lifecycle.py, test_scheduler_control.py, test_automacoes.py,
test_import_startup.py, test_startup_readiness.py, test_auth.py,
test_web_security.py e test_pilot_policy.py. Preparação: test_sqlite_preparation.py.

Os novos testes verificam saída normal, falha de reconciliação, falha após início
simulado do scheduler, exceção no corpo, CancelledError no corpo e falha na parada,
com opt-in ativado/desativado. Uma avaliação sentinela ativa executa finalização
assíncrona: comprova-se que foi cancelada E aguardada, inclusive nas falhas de
startup e parada. O pool real do SQLite descartável termina com zero conexões
emprestadas. Outros dois casos exercitam os helpers reais com scheduler mockado,
falhando no registro dos jobs ou depois de start marcar running: a referência
global é limpa e shutdown é solicitado somente para a instância iniciada.

As regressões anteriores comprovam startup/saída real do APScheduler sem executar
callbacks externos, reconciliação real com flag ausente/off/on, recusa antecipada
de bancos e modos restritos, além da importação/OpenAPI sem conexão/escrita SQLite
no modo normal. Não se afirma ausência de leitura no preflight restrito.

Ruff check --no-cache, Ruff format --check e Mypy: aprovados nos dois arquivos
Python desta entrega. git diff --check: aprovado. Não foram executados make check,
suite completa, TypeScript/ESLint (nenhum frontend alterado), browser, Docker,
Compose, Uvicorn ou serviços externos.

### Ambiente e intercorrências

Artefatos exclusivos em `<EVIDENCIAS_LOCAIS>`. Ambiente por allowlist:
PATH=/usr/bin:/bin; HOME/TMPDIR nesse diretório; PYTHONDONTWRITEBYTECODE=1;
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1; PYTHON_DOTENV_DISABLED=1;
DATABASE_URL=sqlite:///:memory:; PYTHONPATH apontando para src do projeto.
Usado `.venv/bin/python -B -m pytest -p no:cacheprovider
-p pytest_asyncio.plugin -o asyncio_mode=auto -c /dev/null`, com basetemp exclusivo,
`-q --tb=short` e timeout de 120s (INT, seguido de KILL após 5s).
A rodada focal final usou basetemp focal3; preparação usou prep.

A primeira rodada no sandbox bloqueou no TestClient, terminando pelo timeout
(código 137); não foi considerada aprovada. A rodada ampliada fora do sandbox
teve 255 PASS e duas falhas de probes do Incremento 2 por sentinela socket.bind.
Esse harness antigo detecta a sondagem IPv6 transitiva nesse ambiente; nenhum
bloqueio foi retirado para fazê-lo passar. Os 33 testes de preparação foram então
reexecutados no sandbox e passaram. A bateria de 224 foi executada separadamente
fora do sandbox com autorização da ferramenta para IPC local do TestClient.
Não houve regressão funcional remanescente nas rodadas finais; a incompatibilidade
do harness de preparação fora do sandbox fica registrada, sem alteração fora do
escopo. Ruff apontou inicialmente formatação e acesso getattr; corrigidos antes
das validações finais.

Somente SQLite descartável, mocks e sentinelas; callbacks periódicos proibidos,
barreiras de rede preservadas. Nenhum acesso ao mapscout.db original, backup ou
volume operacional. Isso não certifica confinamento do sistema operacional.

## Limites e Git final

APScheduler mantém shutdown(wait=False) e seu comportamento assíncrono anterior;
não foi criada espera nova para jobs periódicos. O cancelamento local continua
cooperativo, sem timeout novo. Se mais de uma etapa falhar, vale o encadeamento
normal de exceções do Python (o erro de cleanup pode ser o propagado). Não há
promessa de recuperação de uma implementação de shutdown que falhe internamente.
Windows, deploy real e execução prolongada não foram certificados.

Estado final acumulado: 20 arquivos rastreados modificados, 60 não rastreados,
nenhum staged; branch/HEAD inalterados. Dos 58 não rastreados iniciais, todos
permanecem presentes e com hashes idênticos. Apenas dois novos arquivos desta
entrega foram adicionados ao diretório, sem git add. Nenhum incremento 6 ou 7
foi iniciado; aguardar nova autorização.
