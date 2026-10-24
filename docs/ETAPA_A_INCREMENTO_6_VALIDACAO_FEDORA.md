# Etapa A — Incremento 6: integração e validação local no Fedora

Data: 23/10/2026. Branch `codex/preparacao-deploy`; HEAD `b4f1bed`.
**Estado atualizado: validação gráfica e demonstração local aprovadas (seção 9).
Firefox abriu o React, login artificial e consultas básicas funcionaram; servidor
e navegador foram encerrados normalmente. Scheduler desativado; SQLite artificial
íntegro e sem alteração após a execução.**

As seções 1 a 8 preservam as rodadas anteriores e seus bloqueadores históricos.
A seção 9 registra a execução posteriormente autorizada, com `--lifespan off`.
Nenhum código de produção foi alterado.


## 1. Inspeção e ambiente

Lidos os relatórios dos Incrementos 1 a 5 e inspecionados preparação, readiness,
lifespan, configuração, autenticação, rotas, cliente React e preview artificial.
O Git foi consultado antes das alterações. A proibição específica desta tarefa
de sincronizar prevaleceu sobre a regra geral de pull em AGENTS.md.

Ambiente observado: Fedora Linux 44 (KDE Plasma Desktop Edition), kernel
`7.2.11-200.fc44.x86_64`; Python da venv aponta para `/usr/bin/python3.12`.
Dependências Python e frontend já estavam instaladas. Não houve instalação,
download, busca na internet ou leitura de credenciais reais.

Artefatos exclusivos desta etapa: `<EVIDENCIAS_INCREMENTO6>`.
Os SQLite criados são fixtures descartáveis dos testes; não foi criado um banco
para demonstração. Nenhum dado operacional foi copiado ou consultado.

## 2. Preparação explícita e variáveis

| Item | Comportamento confirmado |
|---|---|
| Preparação | `python -m mapscout.cli preparar-banco --arquivo CAMINHO_ABSOLUTO` usa o destino explícito; não depende de DATABASE_URL para escolhê-lo. Diretório deve existir. Arquivo novo é criado exclusivamente; existente exige atualização e confirmação explícitas. |
| DATABASE_URL | A aplicação usa o ambiente; ausente ou vazio cai em `sqlite:///./mapscout.db`. Uma demonstração precisa definir uma URL absoluta para seu arquivo artificial, sem fallback. |
| PYTHON_DOTENV_DISABLED | `1` desabilita load_dotenv. web.app ainda contém essa chamada; os probes existentes barram leitura de `.env` e `.env.*` e passaram. |
| MAPSCOUT_SCHEDULER | Ausente significa desativado; somente `ativado` e `desativado` exatos são aceitos. Para demonstração, fixar `desativado` antes do import. Não desabilita operações manuais. |
| MAPSCOUT_INTERFACE_PRINCIPAL | Aceita `legado` e `react`; default legado. Para demonstração, fixar `react` antes do import. `/` redireciona para o destino SPA; frontend fica em `/app`. |
| MAPSCOUT_MODO_REVISAO | O fluxo normal usa `desativado`. consulta/qualificacao preservam preflight e exigem lifespan=off. Não foram alterados nem usados para contornar o bloqueador. |

Uma sondagem sem importar web.app confirmou DATABASE_URL absoluta sob /tmp,
scheduler=false, interface=react e dotenv_disabled=1; o arquivo sentinela
`NAO_CRIAR.sqlite` permaneceu ausente. As regressões de importação incluem flags
ativado/inválido somente com sentinelas que proíbem iniciar scheduler. Não foi
iniciado scheduler real nesta etapa.

O lifespan normal exige banco preparado antes de reconciliar; reconciliação
continua independente da flag. O try/finally do Incremento 5 preserva cleanup e
cancelamento/espera local. Com banco vazio preparado, não há lotes para reconciliar.
A inicialização normal continua podendo escrever se houver lotes residuais.

## 3. Isolamento: bloqueador da demonstração

`scripts/preview_frontend.py` já oferece uma demonstração artificial: cria
TemporaryDirectory fora do repositório, prepara via CLI antes do import, insere
61 empresas de teste, define credenciais fictícias, desabilita dotenv/scheduler,
substitui enriquecimento e usa respx para a resposta simulada do endpoint Places.
Uvicorn é configurado para `127.0.0.1`, sem reload/workers adicionais explícitos.
O teste existente executou esse preparo com uvicorn.run substituído por inspeção,
sem listener, e passou.

Esse mecanismo é reutilizável como fonte de fixtures, mas a inspeção não comprova
bloqueio de egress de todo o processo. respx intercepta HTTPX; patches cobrem
funções selecionadas. Não estabelecem confinamento de sockets, outras bibliotecas,
subprocessos ou navegador. A chave artificial não constitui bloqueio de tráfego.
Não foi identificada configuração global offline da aplicação: o coletor usa
HTTPX para Places e o fetcher pode criar AsyncClient para sites sem chave de API.
Scheduler desativado evita rotinas periódicas, mas deixa disponíveis operações
manuais do modo normal. Vincular loopback restringe a entrada, sem bloquear saída.

O preview também não força interface=react nem modo de revisão desativado, usa
credenciais fixas compartilhadas e elimina seu diretório temporário na saída.
Portanto, sua execução direta não atende integralmente aos requisitos de seleção
explícita do ambiente, credenciais exclusivas e preservação de evidências desta
validação. Não foi editado para corrigir essas limitações.

O piloto artificial possui configuração Docker própria de isolamento/rede e CSP,
mas usa os modos restritos com lifespan=off. Reutilizá-lo automaticamente não
validaria o lifespan normal dos incrementos. Nenhum Compose, container, política
ou volume do piloto foi executado ou modificado.

Há bwrap/unshare/ip/nft instalados, mas isso não comprova uma política aplicada
à demonstração. Não foram criados namespaces, regras de firewall ou wrappers
novos. O sandbox de testes oferece restrições e sentinelas, sem comprovar aqui
um caminho de servidor loopback funcional com egress bloqueado. Não houve
escalonamento para iniciar servidor fora dessa barreira. Também não se tentou
conexão externa, resolução de DNS público ou requisição a Google Places para
sondar isolamento.

**Decisão:** interromper a Fase 2 antes de preparar um banco de demonstração ou
iniciar Uvicorn. A comprovação do bloqueio deve preceder nova execução autorizada.

## 4. Validações reais executadas

| Validação | Resultado |
|---|---|
| Backend: importação + preparação | **56 PASS**, 28,43s, zero falhas/skips/xfail. |
| Backend: seleção sem HTTP e scheduler off | **22 PASS**, 19 desmarcados, 0,63s. |
| React/Vitest | **268 PASS**, 24 arquivos, 17,34s. |
| Ruff check --no-cache . | PASS. |
| Ruff format --check . | PASS, 213 arquivos já formatados. |
| Mypy | PASS, 134 arquivos. |
| TypeScript --noEmit --incremental false | PASS. |
| ESLint . | PASS. |
| Build Vite para diretório novo em /tmp | PASS, 1678 módulos, 2,24s. |
| git diff --check | PASS. |

Total executado com sucesso: **78 testes backend e 268 frontend**. Não é uma
reexecução dos 257 casos completos do Incremento 5: foram evitados casos que
iniciam scheduler real e casos HTTP que dependem de IPC indisponível no sandbox.
Nenhuma falha funcional foi identificada nas rodadas finais.

### Reprodução e alcance

Os caminhos de execução e evidências abaixo usam placeholders como `<EVIDENCIAS_INCREMENTO6>`, `<EVIDENCIAS_SENTINELAS>`, `<EVIDENCIAS_GRAFICAS>` e `<SOCKET_WAYLAND_LOCAL>`. Eles não são valores literais; os comandos históricos não podem ser copiados sem adaptação para novos diretórios locais.

Backend com ambiente por allowlist: PATH=/usr/bin:/bin;
HOME/TMPDIR=<EVIDENCIAS_INCREMENTO6>;
PYTHONDONTWRITEBYTECODE=1; PYTEST_DISABLE_PLUGIN_AUTOLOAD=1;
PYTHON_DOTENV_DISABLED=1; DATABASE_URL=sqlite:///:memory:;
MAPSCOUT_SCHEDULER=desativado; MAPSCOUT_INTERFACE_PRINCIPAL=react;
PYTHONPATH=src.

Primeira rodada:

```text
.venv/bin/python -B -m pytest --noconftest -p no:cacheprovider -c /dev/null
  --basetemp=<EVIDENCIAS_INCREMENTO6>/backend
  tests/test_import_startup.py tests/test_sqlite_preparation.py -q --tb=short
```

Segunda rodada, com conftest e suas barreiras de rede/SQLite artificial:

```text
.venv/bin/python -B -m pytest -p no:cacheprovider -c /dev/null
  --basetemp=<EVIDENCIAS_INCREMENTO6>/lifecycle2
  tests/test_lifecycle.py tests/test_startup_readiness.py tests/test_auth.py
  -k 'False or ausente or incompativel or obter_usuarios or verificar_credenciais or token_sessao or test_sessao_sem_chave or test_chave_publica_antiga_nao_autoriza'
  -q --tb=short
```

Os seis casos False exercitam lifespan com scheduler desativado, reconciliação
mockada, avaliação sentinela e pool de SQLite real descartável. Os sete casos
readiness recusam banco ausente/incompatível sem correção. Os nove casos de auth
selecionados exercitam funções puras com credenciais artificiais, sem requests.

Frontend executado diretamente pelos binários locais em node_modules, sem npm
install/npx, com ambiente por allowlist, HOME/TMPDIR artificiais e modo de revisão
desativado. Comandos no diretório frontend:

```text
node node_modules/typescript/bin/tsc --noEmit --incremental false
node node_modules/eslint/bin/eslint.js .
node node_modules/vitest/vitest.mjs run --maxWorkers=2
node node_modules/vite/bin/vite.js build --outDir <EVIDENCIAS_INCREMENTO6>/react-build
```

Os testes React usam jsdom, fetch mockado e objetos locais; não iniciam backend
ou navegador. A seleção inclui fluxos simulados de operações, sem operações reais.
Não foram encontrados arquivos `.env*` na árvore frontend pesquisada. Build e
ferramentas rodaram no sandbox, sem download. Não se usou o comando de browser,
que iniciaria o preview automaticamente via Playwright.

Ruff foi executado pela venv; Mypy usou cache exclusivo nesse diretório /tmp.
Não foram executados make check, suite completa ou tipos gerados via script.

### Falhas e avisos

Uma seleção intermediária de testes foi ampla demais e incluiu
`test_login_sem_chave_configurada`, que usa TestClient. Ficou bloqueada no IPC do
sandbox, como nos incrementos anteriores; a execução terminou pelo timeout com código 137 e
não conta como aprovada. A seleção foi corrigida para os 22 casos sem HTTP, sem
relaxar barreiras ou alterar testes. O aviso preexistente Starlette/httpx aparece
na importação de TestClient, mesmo sem exercitar requests na rodada final.
O build avisou que outDir está fora do projeto e não seria esvaziado; era um
caminho novo exclusivo. Não foi usada opção para apagar diretório existente.

## 5. SQLite artificial e build: evidências

O teste `test_cli_por_modulo_prepara_explicito` executou o comando explícito real.
Seu arquivo foi posteriormente aberto somente com `mode=ro` para inspeção:

```text
<EVIDENCIAS_INCREMENTO6>/backend/test_cli_por_modulo_prepara_ex0/artificial.sqlite
PRAGMA integrity_check: ok
PRAGMA foreign_key_check: nenhuma linha
Tabelas de aplicação: 15
Tabelas com linhas: nenhuma
Auxiliares -wal/-shm/-journal: ausentes
SHA256 antes/depois da inspeção: idêntico
bc7309d22849ff8f100d5913b8203eff0237b8a5814241812a8afb79afeacd9e
```

A evidência estruturada está em `<EVIDENCIAS_INCREMENTO6>/integrity.json`.
Essa inspeção comprova a fixture após preparação/teste; não representa comparação
antes/depois de um servidor, pois ele não foi iniciado.

O build novo está em `<EVIDENCIAS_INCREMENTO6>/react-build`:

- index.html: 446 bytes; SHA256 `1fecde9268adb48ea041f9c3a89f8060fa5851a7d4b7fffc3e90498b1510d1f5`;
- assets/index-D0vVEo6Z.js: 438124 bytes;
- assets/index-HZRP8yrD.css: 26767 bytes.

O HTML referencia os assets em `/app/assets/`. O backend atualmente serve a pasta
fixa frontend/dist; esse diretório já existia, mas não foi substituído pelo build
novo. O build em /tmp prova compilação; não prova que o backend serviu essa versão.
Nenhum asset foi aberto em navegador ou servido por HTTP.

## 6. Estado dos requisitos HTTP e procedimento pendente

| Item de execução | Estado real nesta etapa |
|---|---|
| Banco de demonstração exclusivo | Não criado; somente fixtures de testes. |
| Startup Uvicorn | Não iniciado. Lifespan com scheduler off testado diretamente em seis casos. |
| Scheduler | Nenhuma instância real iniciada; flag off na seleção de lifecycle. |
| Frontend React acessível localmente | Não verificado por HTTP; build aprovado. |
| Login artificial por HTTP | Não concluído; funções de auth e UI simulada aprovadas. |
| Endpoints consultivos | Nenhum endpoint exercitado por HTTP na rodada final. |
| Shutdown do servidor/efeitos no banco | Não aplicável; sem servidor. Integridade da fixture confirmada. |

Após revisão, o procedimento ainda precisa de um mecanismo de isolamento
previamente aprovado e comprovado para processo servidor e cliente/navegador,
permitindo apenas a comunicação local necessária. A comprovação deve abranger
IPv4/IPv6, DNS, proxies herdados e subprocessos, sem usar APIs reais como alvo de
prova. Não substituir esse requisito por ausência de chave ou scheduler off.

Somente depois dessa evidência, em nova execução autorizada:

1. Criar diretório exclusivo fora do repositório; ambiente por allowlist sem
   credenciais reais/proxies. Gerar usuário, senha e segredo artificiais exclusivos.
2. Preparar um arquivo novo pelo comando explícito, conferir retorno, schema e
   integridade. Usar base vazia ou seed exclusivamente sintético previamente revisto.
3. Selecionar DATABASE_URL absoluta, PYTHON_DOTENV_DISABLED=1,
   MAPSCOUT_SCHEDULER=desativado, MAPSCOUT_INTERFACE_PRINCIPAL=react e modo normal
   explícito. Garantir que o build revisto esteja no diretório efetivamente servido.
4. Iniciar servidor com lifespan normal, um processo e bind em 127.0.0.1, dentro
   do isolamento comprovado. Não usar Docker operacional, reload ou bind público.
5. Consultar /health, /app e os assets; confirmar 401 sem cookie em API protegida;
   autenticar via POST /api/v1/login com origem local e credenciais artificiais.
6. Consultar somente GET /api/v1/sessao, /api/v1/dashboard, /api/v1/leads,
   /api/v1/kanban e /api/v1/automacoes. Confirmar scheduler parado e jobs ausentes.
   Não clicar links externos ou acionar mutações comerciais, coleta ou enriquecimento.
7. Encerrar normalmente, confirmar saída do processo e fechamento da porta;
   comparar schema/dados/hashes e executar integrity_check/foreign_key_check
   somente no arquivo descartável, preservando logs e evidências sem credenciais.

Essa sequência é pendente, não uma demonstração executada ou um isolamento
implementado. Nenhuma correção de produção foi tentada sem autorização.

## 7. Arquivos e Git final

Único arquivo criado no repositório nesta etapa:
`docs/ETAPA_A_INCREMENTO_6_VALIDACAO_FEDORA.md`.
Nenhum arquivo preexistente foi modificado. SHA256 dos 20 modificados acumulados
e dos 60 não rastreados iniciais conferido contra inventário anterior; todos
preservados. Inventário em /tmp, sem ler mapscout.db, backups ou volumes.

Branch/HEAD preservados, nenhum staged: **20 modificados rastreados e 61 não
rastreados**, incluindo este relatório. git diff --check aprovado. Nenhum commit,
push, pull, checkout, reset ou sincronização. Nenhum servidor remanescente criado
por esta etapa; nenhuma automação, prospecção, enriquecimento real ou API de
terceiros executada. Incremento 7 não iniciado. Parar para revisão do bloqueador.


## 8. Validação autorizada do isolamento Bubblewrap — testes sentinela

Data: 23/10/2026. Esta seção atualiza o diagnóstico anterior; as seções 1 a 7
registram a rodada precedente. A autorização desta rodada abrange somente
sentinelas. **Decisão: GO para propor a próxima validação gráfica isolada.**
Isso não autoriza executar Firefox, MapScout ou qualquer servidor da aplicação.

### 8.1 Ambiente e preparação realmente executados

Bubblewrap 0.12.0 disponível em /usr/bin/bwrap; ip, nft e Python do sistema
presentes. Usuário comum UID/GID 1000. SELinux enforcing (`1`) antes/depois.
Não houve instalação, sudo, alteração de permissões, concessão de capabilities,
configuração global ou uso de credenciais. A regra geral de pull em AGENTS.md
continua subordinada à proibição específica desta tarefa.

Criado exclusivamente o diretório novo
`<EVIDENCIAS_SENTINELAS>`, via tempfile.mkdtemp.
Foram escritos ali run.py (orquestrador), sentinelas.py (stdlib Python), hosts
artificial e evidências. Nenhum código de produção ou arquivo de teste do projeto
foi modificado. O repositório, bancos, backups e o HOME real não foram montados
no ambiente sentinela. /run e /tmp internos eram tmpfs privados; nenhum socket
gráfico, de D-Bus ou de serviço do host foi exposto. Subprocessos fecham FDs
herdados, mantendo somente os canais de stdio necessários.

Comandos de inspeção realmente executados:

```bash
git status --short --branch
git rev-parse --short HEAD
command -v bwrap ip nft python3
bwrap --version
id
cat /sys/fs/selinux/enforce
```

O relatório atual foi lido antes da execução e foi feito inventário SHA256 dos
arquivos modificados/não rastreados preexistentes, em before.json fora do projeto.

Comandos de execução realmente executados, em sequência:

```bash
python3 -B <EVIDENCIAS_SENTINELAS>/run.py sandbox
python3 -B <EVIDENCIAS_SENTINELAS>/run.py host
```

O primeiro rodou no sandbox da ferramenta, retornou 2 no orquestrador e 1 no
Bubblewrap: `Failed to create NETLINK_ROUTE socket: Operation not permitted`.
Nenhum controle de rede foi iniciado nessa tentativa. O segundo foi repetido
fora do sandbox com autorização da ferramenta, como no diagnóstico anterior;
continuou usando usuário comum e Bubblewrap sem privilégios administrativos.
Retornou **0**, sem stderr, com duração de aproximadamente **0,54s**, incluindo
capturas posteriores do host. Não houve relaxamento de SELinux ou do Bubblewrap.

A invocação efetiva de Bubblewrap, registrada também em host/command.json, foi:

```bash
bwrap \
  --unshare-user --unshare-net --unshare-pid --unshare-ipc --unshare-uts \
  --cap-drop ALL --die-with-parent --new-session --clearenv \
  --ro-bind /usr /usr \
  --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
  --ro-bind /etc/ld.so.cache /etc/ld.so.cache \
  --ro-bind /etc/nsswitch.conf /etc/nsswitch.conf \
  --ro-bind /run/systemd/resolve/stub-resolv.conf /etc/resolv.conf \
  --ro-bind <EVIDENCIAS_SENTINELAS>/hosts /etc/hosts \
  --proc /proc --dev /dev --tmpfs /tmp --tmpfs /run \
  --ro-bind <EVIDENCIAS_SENTINELAS>/sentinelas.py /sentinelas.py \
  --bind <EVIDENCIAS_SENTINELAS>/host /evidence \
  --setenv PATH /usr/bin:/bin --setenv HOME /tmp \
  --setenv PYTHONDONTWRITEBYTECODE 1 \
  --setenv RES_OPTIONS 'attempts:1 timeout:1' \
  --chdir /tmp -- /usr/bin/python3 -B /sentinelas.py \
  --host-net 'net:[4026531833]' \
  --token mapscout-bwrap-sentinelas.0p29tgz4-host
```

O orquestrador usa ambiente por allowlist (PATH e HOME artificial); Bubblewrap
limpa o ambiente novamente. CapEff do supervisor sentinela foi
`0000000000000000`. Nenhuma capacidade foi acrescentada. Namespace de rede e
loopback foram criados pelo mecanismo rootless já disponível.

### 8.2 Interfaces, rotas, regras e namespaces

Os comandos abaixo foram executados dentro do namespace e, pelo orquestrador,
no host antes/depois. São exclusivamente consultas:

```bash
ip -j address show
ip -j -4 route show table all
ip -j -6 route show table all
ip -j -4 rule show
ip -j -6 rule show
nft -j list ruleset
```

| Evidência | Resultado real |
|---|---|
| Namespace do host | net:[4026531833] |
| Namespace do supervisor sentinela | net:[4026532323], diferente do host |
| Dez subprocessos Python | Mesmo net:[4026532323], PIDs internos 9 a 18 |
| Interfaces | Somente lo, UP/LOWER_UP, MTU 65536 |
| Endereço IPv4 | 127.0.0.1/8, scope host |
| Endereço IPv6 | ::1/128, scope host |
| Rotas IPv4, todas as tabelas | local 127.0.0.0/8; local 127.0.0.1; broadcast 127.255.255.255; todas por lo |
| Rotas IPv6, todas as tabelas | Somente local ::1 por lo |
| Rotas externas/default | Nenhuma |
| Regras de roteamento IPv4 | prioridades 0/local, 32766/main, 32767/default |
| Regras de roteamento IPv6 | prioridades 0/local, 32766/main |

As regras que referenciam main/default não contêm, por si, uma rota externa:
a consulta de todas as tabelas mostrou apenas destinos loopback. O harness
interromperia antes de abrir sockets de teste caso detectasse outra interface,
rota default ou destino não loopback.

A consulta de nftables retornou 1 tanto no host quanto no ambiente isolado:
`Operation not permitted (you must be root)` e erro de inicialização do cache
netlink. Não foram solicitadas capabilities ou sudo para lê-la. Não se afirma
que o ruleset foi inspecionado ou comparado: o isolamento demonstrado decorre do
namespace sem interface/rota externa, e não de supostas regras de firewall.

### 8.3 Resultados individuais dos controles

Cada controle positivo abriu um subprocesso responder, verificou seu namespace,
trocou bytes reais pela loopback, aguardou exit 0 e confirmou que sua porta podia
ser vinculada novamente. As portas foram efêmeras; DNS sintético não exigiu porta
privilegiada 53. A pergunta foi sentinela.invalid, com resposta A=127.0.0.1 ou
AAAA=::1, sem encaminhamento; cabeçalho, pergunta e resposta DNS foram conferidos
integralmente. DNS/TCP incluiu o prefixo de comprimento do protocolo.

| Controle | IPv4 (127.0.0.1) | IPv6 (::1) |
|---|---|---|
| TCP, envio/resposta de marcador | PASS | PASS |
| UDP, envio/resposta de marcador | PASS | PASS |
| DNS sintético sobre UDP | PASS, resposta A | PASS, resposta AAAA |
| DNS sintético sobre TCP | PASS, resposta A | PASS, resposta AAAA |

Total: **8 controles positivos aprovados**. Comprovam que sockets e transporte
local funcionam; falhas externas não foram confundidas com ausência geral de
suporte a IPv6 ou proibição de todos os sockets.

Controles negativos executados pelo supervisor E repetidos por subprocesso:

| Controle | Destino IPv4 | Destino IPv6 | Resultado nos dois processos |
|---|---|---|---|
| TCP connect, porta 9 | 192.0.2.1 | 2001:db8::1 | ENETUNREACH, errno 101 |
| UDP sendto, porta 9 | 192.0.2.1 | 2001:db8::1 | ENETUNREACH, errno 101 |
| DNS/UDP sendto com pergunta, porta 53 | 192.0.2.1 | 2001:db8::1 | ENETUNREACH, errno 101 |
| DNS/TCP connect, porta 53 | 192.0.2.1 | 2001:db8::1 | ENETUNREACH, errno 101 |

Total: **16 controles negativos aprovados**. Todos falharam imediatamente por
ausência de rota, entre aproximadamente **1,23 e 58,99 microssegundos**. Não houve
conexão/envio aceito, ECONNREFUSED ou timeout nesses controles. A pergunta DNS/TCP
não foi enviada, pois a conexão já falhou. Os limites de 1s eram apenas proteção
contra travamento, sem participar da evidência de aprovação.

O harness distingue explicitamente timeout, ECONNREFUSED, ENETUNREACH e outros
erros; somente ENETUNREACH satisfaz o controle negativo. Qualquer sucesso de
connect/sendto causaria interrupção imediata e NO-GO.

### 8.4 Resolvedor do sistema, separadamente

O subprocesso usou getaddrinfo/glibc com nsswitch.conf e conteúdo do resolv.conf
do host montados somente para leitura, /etc/hosts artificial e /run privado.
RES_OPTIONS limitou tentativas/timeout apenas no processo; não alterou DNS do host.

- localhost: sucesso, retornou 127.0.0.1, aproximadamente 6,14ms.
- sentinela.invalid.: erro EAI_AGAIN (-3), Temporary failure in name resolution,
  aproximadamente 0,47ms; nenhum timeout do harness.

Isso descreve o comportamento do resolvedor nesse ambiente. O retorno apenas
IPv4 para localhost não invalida o controle direto IPv6 aprovado. Não se usou
falha de resolução como prova suficiente de egress: essa prova é complementada
pelas rotas e pelos 16 controles numéricos. Não se certifica aqui cada módulo
NSS isoladamente, nem se atribui o EAI_AGAIN exclusivamente ao servidor DNS.
O stub DNS do host não foi exposto por socket Unix nem por rede compartilhada.
Nenhum domínio comercial, serviço real ou API foi usado como destino.

### 8.5 Encerramento e efeitos no host

Os oito responders, o worker negativo e o worker de resolução terminaram com
exit 0 e foram aguardados com communicate/wait. `all_children_reaped=true`.
Antes do supervisor sair, foi gravado /evidence/result.json contendo a decisão,
resultados e inspeção final de /proc/net/{tcp,tcp6,udp,udp6}.

Não havia listeners TCP nem sockets UDP remanescentes. Havia apenas entradas TCP
TIME_WAIT de conexões locais já fechadas, estados do kernel sem processo/listener
associado. Todas as oito portas de responder foram vinculadas novamente após a
saída dos respectivos processos. O Bubblewrap PID externo 39769 terminou com
exit 0 e foi aguardado pelo orquestrador. A busca por argumentos com o token
exclusivo encontrou **zero processos remanescentes**.

Após a saída, os namespaces/montagens temporários foram liberados pelo kernel;
não se apagaram os arquivos de evidência. O host foi comparado antes/depois:

- Mesmo namespace de rede do host e SELinux enforcing=1.
- Mesmas interfaces/endereços, rotas IPv4/IPv6 e regras de roteamento.
- Mesmos hashes de /etc/resolv.conf, /etc/nsswitch.conf e /etc/hosts.
- Comparações estruturais excluíram somente campos voláteis de lifetime,
  expires/cache; os JSON originais foram preservados.
- Nenhum comando de alteração de firewall, rede, DNS, interface ou permissão foi
  executado no host. A igualdade de nftables não pôde ser auditada por falta de
  permissão de leitura; o erro de consulta foi o mesmo antes/depois.

Persistiram intencionalmente apenas os novos artefatos em /tmp e a atualização
deste relatório. Nenhum serviço operacional foi iniciado ou alterado. Não foram
executados MapScout, Uvicorn, Vite, Firefox, Docker ou subprocessos comerciais.

### 8.6 Evidências, limites e decisão

Diretório: <EVIDENCIAS_SENTINELAS>.

- host/result.json: controles e inspeção interna completos.
- host/summary.json: retorno, processos e comparação do host.
- host/host-before.json e host/host-after.json: capturas do host.
- host/command.json: argv exato do Bubblewrap.
- sandbox/summary.json e sandbox/stderr.txt: tentativa bloqueada pela ferramenta.
- run.py e sentinelas.py: harness revisável, sem imports da aplicação.

SHA256:

```text
run.py         c2e7d4b744b49e67071b42c6c1fe01e3a4e39493c2da57ba43d95c4451d71434
sentinelas.py  474d08e4874d7ad866cf91814422031eab80e39e16378f8abf65d194b9df6e06
result.json    2cbb8e56238330b93749a98e332426883f1efc4ecf0e86376096025bd9e5b460
summary.json   c0c57e67994e6661ff4940ab16c89fae4282ef72b03db2dfb03d2a00b417cba1
command.json   5a20d7b733f3b87da4881b5f5161c07bfa6e845996cab3f74bbc9bc92c50adce
```

Os arquivos /tmp podem desaparecer após reboot/limpeza do sistema; não foram
copiados para bancos, backups ou diretórios operacionais. Os números de namespace,
PID, porta e tempos são evidência desta execução, não valores fixos reproduzíveis.

A prova vale para este ambiente rootless sem conectividade nem sockets do host,
com estes processos e montagens. Não é prova contra vulnerabilidade do kernel ou
código malicioso arbitrário. Não houve captura de pacotes no host nem leitura
privilegiada de nftables. A combinação de interfaces/rotas, controles positivos e
falhas imediatas numéricas demonstra o isolamento pedido sem depender desses
privilégios. Não se testou acesso gráfico, Wayland, browser ou a aplicação.

**GO para uma próxima validação gráfica isolada, somente mediante nova aprovação.**
A inclusão futura do socket Wayland e do Firefox altera a superfície de acesso e
precisará ser validada. Não autoriza montar D-Bus, proxies, /run inteiro, compartilhar
a rede, desabilitar proteções do Firefox/SELinux ou executar MapScout. Qualquer
modificação desse desenho exige reavaliar os controles relevantes.

Estado Git desta rodada: branch codex/preparacao-deploy, HEAD b4f1bed, nenhum
staged, 20 arquivos rastreados modificados acumulados e 61 não rastreados. Somente
este relatório foi atualizado; demais arquivos preexistentes preservados por
comparação SHA256. Nenhum commit/push/pull/checkout/reset/sincronização.
Aguardar nova autorização; nenhum passo gráfico ou da aplicação foi iniciado.


## 9. Validação gráfica e execução local autorizadas

Data: 23/10/2026. **Etapa 1 PASS; Etapa 2 PASS. Incremento 6 concluído para revisão.**
A execução seguiu a autorização posterior de abrir Firefox e, somente depois de
aprovar a página sintética gráfica, executar MapScout com lifespan explicitamente
desligado. Não se iniciou trabalho do Incremento 7.

### 9.1 Ambiente isolado realmente usado

Diretório exclusivo: `<EVIDENCIAS_GRAFICAS>`.
Harnesses auxiliares run.py e session.py escritos somente nesse diretório;
nenhum arquivo de produção, configuração operacional ou teste do projeto editado.
Inventário SHA256 anterior preservado em before.json.

Comando de execução:

```bash
python3 -B <EVIDENCIAS_GRAFICAS>/run.py
```

Executado fora do sandbox da ferramenta com aprovação para abertura gráfica,
como usuário comum, sem sudo. O runner lançou Bubblewrap com as mesmas opções
rootless de rede/PID/IPC/UTS/user namespace, `--cap-drop ALL`, `--clearenv`,
`--die-with-parent` e `--new-session` usadas na seção 8. O argv completo efetivo
está em `<EVIDENCIAS_GRAFICAS>/command.json`.

As únicas ampliações necessárias de montagem foram:

- /etc/fonts somente leitura e arquivos passwd/group artificiais para UID 1000.
- Socket Wayland <SOCKET_WAYLAND_LOCAL> somente leitura, dentro de /run privado;
  diretório runtime interno com modo 0700. Nenhum D-Bus, proxy ou /run do host
  compartilhado integralmente.
- src e .venv do projeto somente leitura, em /app/src e /app/.venv.
- Build já aprovado da Fase 1, `<EVIDENCIAS_INCREMENTO6>/react-build`,
  somente leitura em /app/frontend/dist. frontend/dist do repositório preservado.
- /evidence gravável, apontando somente para o novo diretório evidence dessa rodada.

HOME exclusivo, ambiente limpo, WAYLAND_DISPLAY=wayland-0 e MOZ_ENABLE_WAYLAND=1.
Não se montaram o repositório inteiro, HOME real, mapscout.db, backups ou volumes.
Nenhuma chave externa foi fornecida. Não houve instalação ou alteração global.

Antes do navegador, o harness sentinela aprovado foi reexecutado no mesmo
namespace com as montagens dessa rodada: **8 positivos e 16 negativos PASS**;
todos os negativos retornaram ENETUNREACH/101. O resultado está em evidence/result.json.
Nenhuma interface externa ou rota de saída foi acrescentada.

### 9.2 Etapa 1 — Firefox gráfico e HTTP sintético

Foi iniciado um servidor HTTP sintético stdlib em **127.0.0.1:8764**, dentro do
namespace, com HTML/JavaScript local e sem recursos externos. Seu log registrou
somente clientes 127.0.0.1.

Firefox lançado diretamente pelo binário instalado, evitando ações do wrapper
Fedora sobre perfis/langpacks, com perfil novo e exclusivo:

```bash
/usr/lib64/firefox/firefox --no-remote \
  --profile /evidence/firefox-profile --marionette \
  http://127.0.0.1:8764/
```

Marionette foi usado somente na loopback privada, por cliente Python stdlib,
sem instalar driver. Não se usou headless. As capabilities reportaram Firefox
158.0, moz:headless=false e moz:windowless=false; janela com dimensões 1332x1024,
document.hidden=false, texto esperado e JavaScript da página executado.
A captura 01-firefox-loopback.png foi salva e inspecionada visualmente.

Preferências do perfil descartável trataram apenas porta de Marionette, página
inicial, onboarding, checagem de navegador padrão e envio de dados. Nenhum sandbox,
SELinux ou proteção global foi desabilitado. Não foram passadas opções de redução
de sandbox nem variáveis MOZ_DISABLE_*.

Somente após confirmar DOM gráfico, captura e namespace do Firefox, o harness
marcou Etapa 1 PASS, encerrou o HTTP sintético e avançou à aplicação.

### 9.3 Etapa 2 — preparação e inicialização do MapScout

Foi criado SQLite novo exclusivamente em:

```text
<EVIDENCIAS_GRAFICAS>/evidence/artificial.sqlite
```

Dentro do ambiente, preparação real pelo entrypoint da CLI existente:

```bash
/app/.venv/bin/python -B -m mapscout.cli preparar-banco \
  --arquivo /evidence/artificial.sqlite
```

Retorno 0; stdout `SQLite preparado: /evidence/artificial.sqlite`; stderr vazio.
Não houve seed ou cópia: a demonstração usou base vazia de 15 tabelas.

Configuração do processo backend:

```text
DATABASE_URL=sqlite:////evidence/artificial.sqlite
PYTHON_DOTENV_DISABLED=1
MAPSCOUT_SCHEDULER=desativado
MAPSCOUT_INTERFACE_PRINCIPAL=react
MAPSCOUT_MODO_REVISAO=desativado
```

Usuário artificial exclusivo `demo_670a568d`, senha e segredo HMAC aleatórios
novos gerados em memória. Senha/segredo não foram impressos no relatório nem
passados pela linha de comando; nenhum valor operacional foi herdado.

Backend iniciado exatamente com:

```bash
/app/.venv/bin/python -B -m uvicorn mapscout.web.app:app \
  --host 127.0.0.1 --port 8765 --workers 1 --lifespan off
```

Sem reload, Docker, Vite ou porta publicada no host. O log confirmou startup
em 127.0.0.1:8765. React, CSS e JS foram servidos pelo FastAPI com HTTP 200.

**Limite deliberado:** lifespan=off pula validação/reconciliação e cleanup do
lifespan da aplicação. Esta rodada demonstra importação, preparo explícito,
HTTP/React e autenticação; não substitui os testes de lifecycle anteriores nem
certifica lifespan normal em servidor real. O banco foi preparado explicitamente
antes do startup, e o scheduler permaneceu desligado.

### 9.4 Login, consultas e evidência visual

O Firefox navegou para /app/, exibiu /app/login e recebeu 401 em consulta de sessão
sem cookie. O harness preencheu os campos da tela real e clicou Entrar.
POST /api/v1/login retornou 200, cookie da sessão funcionou e o dashboard React
renderizou Visão geral, usuário artificial e contagens zero.

| Consulta realizada pelo Firefox autenticado | Resultado |
|---|---|
| GET /health | 200, status ok |
| GET /api/v1/sessao | 200, usuário demo_670a568d |
| GET /api/v1/dashboard | 200, contagens zero e cidades vazias |
| GET /api/v1/leads | 200, items=[], total=0 |
| GET /api/v1/kanban | 200, colunas vazias, total=0 |
| GET /api/v1/automacoes | 200, scheduler_estado=parado, duas rotinas não registradas |

Também foi aberta a tela React /app/leads, com filtros, lista vazia e
0 resultados renderizados. Os componentes emitiram seus GET consultivos normais
(/api/v1/operacoes, /api/v1/leads?limite=10 e /api/v1/oportunidades/cobertura),
todos 200. O log backend registra somente GET e o POST de login; não houve
mutações comerciais, avaliação, coleta, enriquecimento, prospecção, contato,
exportação ou execução de automações.

Capturas salvas e inspecionadas visualmente:

- [Firefox e página sintética](<EVIDENCIAS_GRAFICAS>/evidence/01-firefox-loopback.png).
- [Dashboard React autenticado](<EVIDENCIAS_GRAFICAS>/evidence/02-mapscout-dashboard.png).
- [Tela Empresas com base vazia](<EVIDENCIAS_GRAFICAS>/evidence/03-mapscout-empresas.png).

### 9.5 Namespaces, proteções e avisos

Host: net:[4026531833]. Supervisor, processo principal Firefox PID interno 21,
processo de sockets Firefox PID 154 e backend PID 467: **net:[4026532545]**.
As capturas /proc desses processos constam em graphic-result.json.

O sandbox nativo do Firefox criou namespaces adicionais para processos de
conteúdo/mídia/utility (por exemplo, tab PID 164 em net:[4026534513]). Portanto,
não se afirma igualdade literal de namespace de todos os auxiliares. O processo
principal e o processo responsável pela rede compartilharam a loopback do backend;
os auxiliares permaneceram dentro do ambiente Bubblewrap, com isolamento próprio
adicional. Não se desativou esse comportamento para forçar igualdade de inodes.
Processos de conteúdo e de sockets reportaram Seccomp=2; todos os processos
inspecionados reportaram NoNewPrivs=1 e CapEff zero. O processo principal reportou
Seccomp=0, sem que o harness tivesse desabilitado o sandbox de conteúdo.

Avisos reais do Firefox, sem falha da demonstração:

- Falha ao criar proxy de acessibilidade org.a11y.Bus: machine-id e D-Bus do host
  não foram expostos. A janela, DOM e interação de login funcionaram.
- Remote Settings/Nimbus não conseguiu obter receitas. Isso registra tentativa
  automática de sincronização de fundo do Firefox, sem sucesso; não foi uma
  chamada solicitada pelo MapScout nem justificou liberar saída de rede.

Não se afirma ausência absoluta de tentativas de rede de fundo do navegador;
a evidência é ausência de capacidade de saída no namespace. Não houve conexão
externa bem-sucedida ou concessão de acesso para contornar os avisos.
A demonstração não usou domínios ou APIs externos como alvos de validação.

Durante preparação do harness, uma tentativa de inspecionar o arquivo Firefox
omni.ja com zipfile resultou em BadZipFile, por formato não aceito pelo leitor.
Isso não afetou o navegador nem exigiu alteração; o protocolo local foi usado
com sucesso. Nenhum defeito funcional da aplicação foi encontrado nesta rodada.

### 9.6 Integridade, encerramento e host

SQLite antes/depois da sessão HTTP, inspecionado somente em mode=ro:

```text
PRAGMA integrity_check: ok nas duas inspeções
PRAGMA foreign_key_check: nenhuma linha nas duas inspeções
15 tabelas; todas com zero linhas antes/depois
Auxiliares -wal/-shm/-journal: ausentes
SHA256 do arquivo antes/depois:
3221714309f8311f2888fcf4c05dfa580e18aff972cf2ddb20d499408e9495cd
SHA256 do schema antes/depois:
616a55201c5e4aa68c3021dd93d1eb353652fe3e24f3a078ef7e081b2873f64a
```

O Firefox recebeu Marionette:Quit, retornando cause=shutdown, forced=false.
O backend recebeu SIGINT e registrou Shutting down / Finished server process.
Ambos terminaram com **exit 0**, sem terminate/kill forçado, e foram aguardados.
O servidor sintético também foi encerrado e sua thread aguardada.
Não havia processos Firefox/backend remanescentes na inspeção interna final.
Bubblewrap PID externo 40845 terminou com exit 0; busca pelo token exclusivo
retornou zero processos. O namespace temporário foi liberado após o encerramento.

SELinux permaneceu enforcing=1. Namespace do host e hash de resolv.conf iguais
antes/depois; interfaces/endereços e rotas IPv4/IPv6 estruturalmente iguais
(desconsiderados apenas lifetimes/cache voláteis). Nenhum comando de alteração de
rede, DNS ou firewall do host executado. Nenhuma configuração operacional alterada.

### 9.7 Evidências e estado Git

Em `<EVIDENCIAS_GRAFICAS>`:

- command.json: argv Bubblewrap efetivo; run.py e session.py: harnesses usados.
- summary.json: término do Bubblewrap, SELinux, DNS e ausência de token residual.
- host-before.json e host-after.json: capturas de rede do host.
- evidence/graphic-result.json: DOMs, respostas, namespaces, integridade e cleanup.
- evidence/backend.log e evidence/firefox.log: logs sem senha/segredo.
- evidence/result.json: rechecagem sentinela antes do navegador.
- evidence/artificial.sqlite e firefox-profile: exclusivamente artificiais,
  preservados para revisão; o perfil pode conter cookie artificial da sessão.

SHA256 de graphic-result.json:
`820b920bda397b722062e81a55b0c6589655cc3c9918a6e122b3813bc54e1ebb`.

Artefatos em /tmp são descartáveis e podem desaparecer após limpeza/reboot.
Não houve cópia para backup ou volume operacional. A sessão foi encerrada;
a URL não continua disponível após esta validação.

Único arquivo do repositório alterado nesta rodada: este relatório.
Todos os demais arquivos modificados/não rastreados preexistentes preservados
por comparação SHA256. git diff --check aprovado. Branch codex/preparacao-deploy,
HEAD b4f1bed, nenhum staged; estado acumulado: **20 rastreados modificados e
61 não rastreados**. Nenhum commit, push, pull, checkout, reset ou sincronização.
Não foram reexecutadas suites gerais: a validação desta rodada foi a demonstração
real solicitada. Nenhuma correção de produção foi realizada.

**Conclusão: demonstração local controlada aprovada com base vazia, Firefox gráfico,
React e scheduler desativado; processos encerrados e banco íntegro.**
Incremento 6 encerrado para revisão. Aguardar nova autorização.
