# Infraestrutura artificial de revisao

Somente ensaio artificial autorizado. Sem dados reais, contato, coleta, matriz
R1-R6, deploy publico ou instancia operacional. Nao usar compose.yaml nem overrides
operacionais. Nao existe seed no startup nem endpoint de teste na aplicacao.

## Arquivos e limites

- `compose.piloto.yaml`: projeto exclusivo passado pelo runner, volumes proprios,
  UID/GID 10001, raiz read-only, uma replica/worker, lifespan off. Backend somente
  na rede internal, sem porta publicada; Nginx somente 127.0.0.2:9443 por padrao.
  DNS externo de backend/proxy aponta para loopback sem resolver; Docker conserva
  resolucao de nomes internos da rede. Verificacao real dessa defesa e pendente.
- `Dockerfile.piloto`: build independente com as mesmas versoes/digests e lockfile
  do build existente. Dockerignore especifico usa allowlist de contexto e nao
  envia bancos, .env, chaves, estado do ensaio ou dependencias locais.
- `nginx.piloto.conf`: HTTPS artificial, Host exclusivo, CSP e proxy autorizado.
  `/health` e negado no proxy; continua permitido no backend para healthcheck.
- `prepare_piloto.ps1`: PowerShell 7/.NET, CA e leaf novos para 127.0.0.2, validade
  de sete dias, senha e secret aleatorios. Nao instala a CA em trust global.
  Estado privado fora do repo; Windows ACL limitada ao operador. Nao anexar
  `state.json` nem chaves a evidencias. O script nao inicia processos filhos.
- `piloto_runtime.py`: env-file vazio explicito e DOCKER_CONFIG privado sem auth;
  herda apenas PATH/PATHEXT, SYSTEMROOT/WINDIR/COMSPEC, TEMP/TMP, USERPROFILE,
  LOCALAPPDATA/APPDATA/HOME e opcional MAPSCOUT_BROWSER_CHANNEL. Nenhuma chave de
  API, proxy, configuracao de app ou autenticacao Docker e herdada. Somente o caminho
  do plugin Compose instalado e registrado no config privado em Windows. Docker Linux
  usa socket local; Windows usa exclusivamente Docker Desktop Linux Engine.
- `seed_piloto_artificial.py`: comando offline explicito, network none, recusa
  arquivo existente. Banco `/data/piloto-artificial.sqlite`, diretorio 700 e
  arquivo 600. 32 leads tecnicos e 2 humanos via repositorios/evaluadores reais,
  revisoes humanas persistidas, contextos antigos, blocklist e cache artificial
  proibido. Detectores puros existentes sao usados somente no preparo offline;
  nenhuma rede, crawler ou geracao de abordagem e chamada nesse preparo.
- `piloto_snapshot.py`: integrity/FK, schema completo e hash de todas as linhas,
  incluindo autoria, timestamps, contextos, blocklist e caches.
- `piloto_inventory.py`: adapter `rotas_efetivas`, 84 pares metodo/template
  (76 decorators e 8 metodos docs automaticos) e mount StaticFiles separado.
  GET /, /app, /login sao somente redirect303 fixo. Wildcard SPA nao e allowlist
  ampla: o artefato registra amostras e explicita a condicionalidade.
- Playwright restrito tem config/spec separadas e e ignorado pela suite normal.
  Usa CA especifica nas chamadas API e SPKI especifico do leaf no Chromium,
  nunca ignoreHTTPSErrors ou ignore-certificate-errors global. Contexto novo e
  sem perfil pessoal. Requests fora da origem sao abortados e falham o teste.
  Artefatos de cada execucao/modo tem diretorio novo e nao sao sobrescritos.

## Sequencia reproduzivel

Executar da raiz do repo. Escolher NOVO diretorio privado fora do repo, com nome
`piloto-artificial-*`. Nenhuma etapa reutiliza banco operacional ou carrega .env.
O endereco privado 172.29.X.0/24 e sorteado por projeto; colisao Docker deve falhar,
nao modificar outra rede. Somente um stack por origem/porta nesta maquina.

```powershell
$pilotDir = 'C:/caminho/privado/piloto-artificial-NOVO-ID'
./scripts/prepare_piloto.ps1 -Directory $pilotDir -Mode consulta
$py = './.venv/Scripts/python.exe'
& $py scripts/piloto_runtime.py config --directory $pilotDir
& $py scripts/piloto_runtime.py build --directory $pilotDir
& $py scripts/piloto_runtime.py seed --directory $pilotDir
& $py scripts/piloto_runtime.py up --directory $pilotDir --mode consulta
& $py scripts/piloto_runtime.py check --directory $pilotDir --mode consulta
& $py scripts/piloto_runtime.py lifespan-refusal --directory $pilotDir --mode consulta
& $py scripts/piloto_runtime.py egress --directory $pilotDir --mode consulta
$env:MAPSCOUT_BROWSER_CHANNEL = 'chrome' # opcional, Chrome instalado
& $py scripts/piloto_runtime.py e2e --directory $pilotDir --mode consulta
& $py scripts/piloto_runtime.py restart --directory $pilotDir --mode consulta
& $py scripts/piloto_runtime.py e2e --directory $pilotDir --mode consulta
& $py scripts/piloto_runtime.py up --directory $pilotDir --mode qualificacao
& $py scripts/piloto_runtime.py check --directory $pilotDir --mode qualificacao
& $py scripts/piloto_runtime.py lifespan-refusal --directory $pilotDir --mode qualificacao
& $py scripts/piloto_runtime.py egress --directory $pilotDir --mode qualificacao
& $py scripts/piloto_runtime.py e2e --directory $pilotDir --mode qualificacao
& $py scripts/piloto_runtime.py restart --directory $pilotDir --mode qualificacao
& $py scripts/piloto_runtime.py e2e --directory $pilotDir --mode qualificacao
& $py scripts/piloto_runtime.py backup-restore --directory $pilotDir --mode qualificacao
& $py scripts/piloto_runtime.py stop --directory $pilotDir
```

Parar a sequencia no primeiro exit code diferente de zero. `backup-restore` para
backend/proxy antes de copiar pela API SQLite para dois destinos NOVOS em backups,
sem sobrescrever a base. Comparacao de schema e de todas as linhas e obrigatoria.
`restart` recria os containers e exige equivalencia integral do banco. `stop`
preserva volumes/evidencias; nao ha prune, down global ou remocao de outros recursos.
Menos de dez logins por janela entre recriacoes; limitador original preservado,
sem endpoint reset-login. As suites completas finais ficam a cargo do parent.

TLS bind-mount deve ser legivel pelo UID10001; sucesso real do Nginx e necessario
para comprovar isso no Docker Desktop. Preparacao POSIX futura exige permissao e
ownership especificos do diretorio/chave artificial para esse UID, sem alterar
material TLS real. O preparo acima foi verificado apenas em Windows.

## Preparacao anterior em 13/10/2026 (antes do Docker)

Executado: git pull atualizado; preparo .NET/CA/ACL; config Compose independente;
seed OFFLINE local com 34 leads, 34 oportunidades, 32 decisoes humanas e 3 revisoes
de relatos; preflight atual nos dois modos; integridade/FKs e backup/restore novo
com equivalencia completa. Dois testes `tests/test_piloto_offline.py` passaram.
Ruff/check/format, Mypy dos scripts/teste e ESLint dos arquivos Playwright passaram;
Playwright --list descobriu desktop/mobile. Nenhuma jornada browser executada.

Inventario real de importacao OFFLINE no banco artificial salvo em
`docs/evidencias/piloto-artificial-runtime-inventory.json`: 84 pares e 1 mount.
Isso nao comprova runtime HTTP ou isolamento de rede. A importacao pode preparar
schema; nao e declarada read-only absoluta.

Projeto reservado: `mapscout-piloto-f6195eae00dd`; imagem prevista com esse prefixo.
Estado/CA/banco local e evidencias config/build estao no diretorio privado
`piloto-artificial-infra-20261013` sob a raiz de visualizacoes desta tarefa.
Nenhum container, volume ou rede Docker foi criado. Build da imagem exclusiva
tentado: falhou porque `dockerDesktopLinuxEngine` nao existe (daemon indisponivel).

NO-GO para isolamento validado. Pendentes: build fresco, HTTPS real/Nginx/UID,
cookies/Origin/Host/proxy, rotas via proxy e acesso interno, lifespan-on Docker,
restart/backup/restore em volumes Docker e Chrome desktop/mobile nos dois modos.
Sentinelas TCP/HTTP/DNS possuem controle positivo e backend negativo implementados,
mas NAO executados no Docker. IPv6 nao esta provisionado nem validado. Probes DNS
diretos UDP e logs da sentinela nao demonstram todos os caminhos de resolucao;
regras/rotas Docker efetivas e IPv6 continuam gates adicionais de fechamento.
Provas completas de handlers/DI zero e startup residual pertencem aos testes do
backend do parent; nao sao inferidas dos status HTTP deste runner.

Os testes focais precisaram rodar fora do sandbox Windows porque `Path.resolve`
recebia WinError5 para arquivos artificiais recem-criados; nao houve alteracao
da validacao de paths para contornar isso. Diretorios TEMP do sandbox sao efemeros
por chamada; usar diretorio privado persistente para sequencia Docker.

## Validacao Docker real em 13/10/2026, 13:00-13:12 UTC

NO-GO para isolamento completo e jornada HTTPS. Docker Desktop Linux respondeu
ao runner com DOCKER_CONFIG privado e pipe explicito. Git pull: Already up to date.
Somente compose.piloto.yaml e scripts/piloto_runtime.py tiveram ajuste funcional:
tmpfs em sintaxe longa, mode decimal1023 equivalente a01777, e parada temporaria
de backend/proxy durante lifespan-refusal para liberar o IP fixo da prova.
Nenhum backend ou frontend/src foi alterado. Codigo funcional congelado.

O caminho de `--directory` foi substituído por `<DIRETORIO_PRIVADO>`, um placeholder editorial. Para reproduzir, substitua-o pelo diretório privado descartável da execução.

Comandos reais: `.venv/Scripts/python.exe scripts/piloto_runtime.py ACTION
--directory <DIRETORIO_PRIVADO>
--mode MODE`, usando config/build/seed, up/check/lifespan-refusal/egress/restart
em consulta e qualificacao, e backup-restore em qualificacao. E2E usa
MAPSCOUT_BROWSER_CHANNEL=chrome. Falhas interromperam cada sequencia; somente
provas independentes foram retomadas sem relaxar rede, origem ou autenticacao.

- PASS build fresco: evidence-20261013T130008098472Z-build-consulta.json.
- PASS seed Docker offline: evidence-20261013T130051313112Z-seed-consulta.json.
- PASS startup/UID10001/read-only/data700/banco600/backups700 nos dois modos.
  PASS up NAO significa porta efetivamente publicada nem HTTPS comprovado.
- PASS lifespan-on recusado e banco integralmente igual nos dois modos:
  evidence-20261013T130455013265Z-lifespan-refusal-consulta.json e
  evidence-20261013T130713776781Z-lifespan-refusal-qualificacao.json.
- PASS TCP/HTTP/DNS UDP contra sentinela artificial em outra bridge, com controle
  positivo para os tres protocolos e backend negativo para os tres:
  evidence-20261013T130537992234Z-egress-consulta.json e
  evidence-20261013T130732499985Z-egress-qualificacao.json.
- PASS recriacao com schema/hash de todas as tabelas iguais nos dois modos:
  evidence-20261013T130628365031Z-restart-consulta.json e
  evidence-20261013T130902638914Z-restart-qualificacao.json.
- PASS backup API SQLite e restore offline NOVO, equivalencia integral:
  evidence-20261013T130934093850Z-backup-restore-qualificacao.json.
  Destinos /backups/piloto-backup-20261013130931984238.sqlite e
  /backups/piloto-restored-20261013130931984238.sqlite. Base nao sobrescrita.
- FAIL check nos dois modos: WinError10061 em127.0.0.2:9443 antes do login.
  evidence-20261013T130227008513Z-check-consulta.json e
  evidence-20261013T130804715624Z-check-qualificacao.json. Tres rotas negadas
  receberam403 diretamente no backend interno; inventario foi coletado. Esses
  checks NAO completaram comparacao antes/depois nem prova zero efeitos HTTP.
- FAIL E2E Chrome desktop/mobile: launch nao encontra Chrome no LOCALAPPDATA.
  Chrome existe em Program Files, mas o ambiente allowlist nao inclui PROGRAMFILES;
  nao houve alteracao para contornar nem jornada browser. Qualificacao preservada
  em evidence-20261013T130749204105Z-e2e-qualificacao.json e consulta em
  evidence-20261013T131131472638Z-e2e-consulta.json, com traces privados.

Diagnostico scoped: evidence-20261013T130837408096Z-network-diagnostic-qualificacao.json.
HostConfig pede127.0.0.2:9443, mas NetworkSettings.Ports[8443/tcp] esta vazio;
Nginx aceita TCP interno em proxy:8443. Nao foi usado127.0.0.1, segunda rede,
host networking, regra global de firewall ou alteracao do Docker host.
Backend somente172.29.134.0/24 internal, sem rota default IPv4. Rede EnableIPv6=false;
/proc/net/if_inet6 contem apenas::1 emlo, sem endereco IPv6 emeth0 ou rota default
IPv6 utilizavel (entradas reject emlo nao sao saida). Nao houve sentinela IPv6
provisionada. /etc/resolv.conf mostra127.0.0.11 e ExtServers:[127.0.0.1].

Limites: sentinela bridge nao comprova bloqueio host/gateway, firewall efetivo
da VM nem todos os caminhos/upstreams DNS. HTTPS/certificado/cookies/Origin/Host,
bypass pelo proxy, qualificacao humana browser e E2E apos restart permanecem
pendentes. Zero chamadas handler/DI dos testes parent e igualdade de banco das
provas independentes NAO substituem o check HTTP integral que falhou.
Ruff check/format e Mypy de scripts/piloto_runtime.py passaram. Suites completas
937Pytest/268Vitest/46+46E2E normal sao evidencias do parent, nao deste runner.

Recursos exclusivos preservados: imagem mapscout-piloto-f6195eae00dd:artificial;
containers backend-1/proxy-1/sentinel-1 com esse prefixo; volumes _data/_backups;
redes _restricted/_sentinel_only. Sem prune ou recursos de outros projetos.
Evidencias ficam somente no diretorio privado acima; state.json/CA/chaves/senhas
nao sao anexados a documentacao. Stack final iniciado em consulta, mais sentinela;
parent pode inspecionar os recursos preservados.

### Repeticao final pelo parent

O runner passou a preservar somente os paths de sistema PROGRAMFILES,
PROGRAMFILES(X86) e PROGRAMW6432 para localizar Chrome; nao herda secrets ou
proxies. Teste artificial de isolamento do ambiente adicionado. Chrome inicia,
mas desktop/mobile falham em page.goto com ERR_CONNECTION_REFUSED, antes de login.
Evidencias finais:evidence-20261013T131440056286Z-e2e-consulta.json e
evidence-20261013T131929210720Z-e2e-qualificacao.json. O modo qualificacao foi
efetivamente iniciado antes da segunda prova final. Nenhuma jornada completada.

A configuracao de rede/porta nao foi relaxada para contornar a falha. A causa da
publicacao vazia ainda requer investigacao; nao se afirma defeito especifico do
Windows, Nginx ou driver sem comprovar. NO-GO tecnico mantido.

Stack artificial parado ao concluir: evidence-20261013T132209591394Z-stop-qualificacao.json.
Volumes, redes e evidencias preservados. Para retomar, executar up/check nos
comandos acima; NAO prosseguir para dados reais enquanto houver estes bloqueadores.
