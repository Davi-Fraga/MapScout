# Instancia real local separada — preparacao HTTPS

Preparacao de ambiente real, sem implantacao operacional real ou chamadas Google.
O agente principal iniciou e validou servicos SOMENTE em projeto artificial novo,
conforme relato separado abaixo; este subtrabalho executou verificacoes estaticas.
Reutiliza Dockerfile, nginx.conf.template e scripts/sqlite_backup.py, sem alterar
o ensaio artificial preexistente. Comandos de operacao real abaixo sao futuros,
da raiz do repositorio; verificar cada exit code.

## Preparar parametros sem iniciar Docker

```powershell
./scripts/prepare_real_local.ps1 -Directory D:/MapScout-private/real-local-novo -Image mapscout:correction-20261130 -TlsDirectory D:/MapScout-private/tls-localhost
```

O script grava somente real-local.config nao secreto em diretorio NOVO externo,
com projeto UUID, porta TLS18877, quota0, modo consulta e lifespan off. Exige um
diretorio TLS externo existente; nao le certificados/chaves, nao gera certificados,
nao constroi imagens, nao baixa, nao acessa bancos e nao chama Docker. -Port e
-SubnetOctet permitem escolher outros candidatos; 71/79 sao recusados.

## Gates antes de runtime

- Imagem local revisada com frontend/backup e correcoes do agente principal;
  make check verde, incluindo testes do novo controle de automacoes. Tambem exigir
  imagem nginx fixada no Compose JA disponivel. Nao fazer build/pull nesta etapa.
- Operador fornece MAPSCOUT_SECRET_KEY e MAPSCOUT_USERS reais e exclusivos pelo
  ambiente privado do processo. Nunca ler .env ou gravar/imprimir segredos.
  GOOGLE_MAPS_API_KEY pode ficar AUSENTE em consulta; o cliente Places exige chave
  ao chamar a API, nao ao importar a app. Nao usar chave artificial como substituta.
- TLS externo provisionado pelo operador: fullchain.pem e privkey.pem legiveis
  pelo proxy, certificado valido para localhost e confiavel no navegador. Nao
  desabilitar verificacao TLS nem instalar certificados automaticamente.
- Confirmar projeto UUID sem containers/redes/volumes existentes e porta18877 livre.
  Confirmar ausencia de sobreposicao Docker/host/VPN para o candidato172.30.81.0/24;
  172.30.79.0/24 pertence a validacao artificial. Mudar -SubnetOctet ANTES de criar
  recursos se necessario; proxy .2, backend .3 e trust devem permanecer juntos.
- Sem COMPOSE_PROJECT_NAME, COMPOSE_FILE, overrides ou parametros de ambiente
  MAPSCOUT_REAL_LOCAL_* antigos: ambiente do shell prevalece sobre config.
  Nao parar/remover outros projetos para liberar portas ou subnets.
- Definir fonte/finalidade, operador e retencao antes de introduzir dados reais.

## Inicializacao futura com banco vazio, sem dados reais

```powershell
$config = 'D:/MapScout-private/real-local-novo/real-local.config'
$compose = @('--env-file', $config, '-f', 'deploy/compose.real-local.yaml')
# Autenticacao real ja fornecida no ambiente privado; chave Google dispensavel.
docker compose @compose config --quiet
# Nao imprimir config expandido: inclui segredos. Interromper se exit code != 0.
# Preflight consulta exige schema offline e arquivo piloto-* existente.
# Executar init-db UMA VEZ no volume novo: rede none, sem importar web.app.
docker compose @compose run --rm --no-deps --pull never init-db
# init-db recusa arquivo existente; em falha preservar para diagnostico, sem reset.
docker compose @compose up -d --no-build --pull never --wait backend proxy
docker compose @compose ps
```

Acesso exclusivo https://localhost:18877/app. Somente proxy publica443 nessa porta
loopback; nao publica80 nem backend8000. Host fixo localhost; proxy preserva Host
com porta e informa HTTPS. Backend confia somente no IP dedicado .2. Usar sempre
localhost, sem trocar por IP: validar login, Secure/HttpOnly/SameSite e Origin
exato https://localhost:18877; nao relaxar auth/Origin. TLS/cookies reais ainda
precisam ser verificados no ambiente alvo. Nao expor por LAN/tunel/proxy publico.

Banco /data/piloto-real-local.sqlite em <projeto>_data; backups em
<projeto>_backups. Sem seed/preview/importacao de base pessoal. Um worker/replica.
consulta/off mantem a allowlist de consulta existente; login/logout continuam
permitidos e a importacao ainda prepara/migra schema. Nao e filesystem read-only.

Rede bridge tem egress HABILITADO para futura coleta autorizada. Nao e isolamento
de rede certificado; quota0 nao e firewall. Servicos init-db e backup usam rede
none. Nao iniciar operacoes enquanto gates estiverem abertos.

## Transicao operacional futura: mudar o par completo

O launcher valida ANTES de importar a app somente estes pares:

| Config MODE | Config LIFESPAN | Resultado |
| --- | --- | --- |
| consulta | off | Padrao restrito, sem startup/scheduler |
| desativado | on | Operacional futuro; reconciliacao de lotes no startup |
| qualquer outro par | qualquer | Recusa antes de importar a app |

MAPSCOUT_AUTOMACOES_AUTOMATICAS=desabilitadas fica explicito no backend para os
dois pares. A imagem precisa conter a implementacao/testes do agente principal:
imagens antigas podem ignorar a flag e ligar o scheduler, portanto nao iniciar o
modo operacional antes da integracao validada. Nao usar desativado/off: isso
suprime a reconciliacao de restart dos lotes.

Apos todos os gates: parar APENAS backend deste projeto, confirmar parada, fazer
backup; editar no arquivo nao secreto as DUAS linhas MODE=desativado e LIFESPAN=on
como uma unica alteracao revisada, fornecer chave Google real no ambiente privado
e ajustar quota para teto positivo aprovado. Validar config --quiet e so entao
recriar backend; nao ha hot-switch. A mudanca afeta superficies manuais e startup.
Manter automacoes desabilitadas. Revalidar auth/Origin e reconciliacao antes da
coleta limitada. Para voltar, parar backend e restaurar o par consulta/off.

A futura coleta usa o runner existente, escopo geografico/categoria explicito,
teto/custo e criterio de parada aprovados, com auditoria de chamadas. Nao executar
CLI coletor paralela ao backend; memoria/quota e SQLite nao sao coordenacao
multiprocesso. Este roteiro nao fornece nem executa comando de coleta.

## Backup e parada exclusivos

```powershell
docker compose @compose stop backend
docker compose @compose ps -a
# Confirmar backend parado; UNICO e um identificador novo escolhido pelo operador.
docker compose @compose run --rm --no-deps --pull never backup backup --source /data/piloto-real-local.sqlite --destination /backups/antes-da-coleta-UNICO.sqlite
```

A ferramenta existente verifica integridade e recusa sobrescrita. Restore futuro:
mesmo servico, acao restore, origem backup e destino NOVO /data/piloto-*.sqlite,
--application-stopped e --confirm-restore CAMINHO_EXATO. A flag nao comprova parada.
Revisar DATABASE_URL e preflight antes de reiniciar com destino restaurado.
Nao executar down -v, prune, seed ou limpeza dos volumes. Retencao dos backups
precisa acompanhar as permissoes dos dados de origem.

## Validacao offline e verificacao futura

Validacao estrutural sem segredos, runtime ou conexao com daemon:

```powershell
docker compose --env-file deploy/real-local.config.example -f deploy/compose.real-local.yaml config --no-interpolate --quiet
# Dependencias JA existentes; nao instalar/baixar. Fixtures artificiais, sem rede.
# Definir MAPSCOUT_PYTHON com o caminho do Python do ambiente externo validado.
if (-not $env:MAPSCOUT_PYTHON -or -not (Test-Path -LiteralPath $env:MAPSCOUT_PYTHON -PathType Leaf)) {
    throw 'Defina MAPSCOUT_PYTHON com o executavel do ambiente validado; nao instalar dependencias.'
}
& $env:MAPSCOUT_PYTHON -m pytest -q tests/test_web_security.py tests/test_pilot_policy.py -o usefixtures=rede_externa_bloqueada
```

Os testes existentes usam fixtures artificiais: proxy confiavel/nao confiavel,
cookies Secure, Origin, allowlist de consulta e bloqueio antes de handlers.
Nao comprovam certificados/proxy/egress/permissoes no futuro host. Antes de dados
reais, ensaiar estes pontos e backup/restore em volume artificial exclusivo, sem
reutilizar o ambiente artificial existente. Este subtrabalho nao inicia esse ensaio.

Verificado nesta revisao: parser PowerShell, geracao com diretorio TLS vazio
artificial (sem certificado/chave), defaults consulta/off/quota0, recusa de
sobrescrita/subnet79 e schema Compose sem interpolar segredos. Cinco fixtures
em memoria do launcher, com os.execv simulado: aceita consulta/off e desativado/on;
recusa consulta/on, desativado/off e qualificacao/off, sem importar app ou banco.
Tambem conferidos backend sem porta e proxy HTTPS loopback com Host localhost.
Smoke final: preparador com imagem mapscout:correction-20261130 e diretorio TLS
artificial vazio; config --quiet realmente interpolado em processo com apenas
credenciais ficticias de validacao e sem GOOGLE_MAPS_API_KEY. Passaram verificacoes
do modelo normalizado: HTTPS18877, proxy .2, backend .3, consulta/off, quota0 e
automacoes desabilitadas. Neste subtrabalho, nenhum certificado lido ou servico
iniciado; o ensaio do agente principal e descrito separadamente abaixo.
A suite pytest acima NAO rodou neste subtrabalho: .venv ausente neste checkout e
Python3.12 encontrado sem pytest. O agente principal usa ambiente externo3.12.16;
usar MAPSCOUT_PYTHON para reexecutar os comandos nele. O agente principal informou
10 testes aprovados do controle de automacoes e imagem mapscout:correction-20261130
construida; isso nao substitui a verificacao de TLS/Origin no ambiente alvo.
Nenhuma dependencia instalada, chamada Google ou TLS real validada aqui.

### Ensaio artificial informado pelo agente principal — 30/11/2026

Relato recebido do agente principal, sem reexecucao neste subtrabalho: Compose
final validado SOMENTE com fixture artificial separada no projeto
`mapscout-real-local-981672544bc54d2cbaf12cf86e3ae1c6`, TLS novo gerado para o
ensaio, porta18877 e prefixo172.30.81. Nenhuma credencial ou dado real utilizado.

Informados como aprovados: init-db e health; cliente Node HTTPS com CA propria
validando certificado; acesso sem sessao401, origem invalida403, login com cookie
Secure/HttpOnly/SameSite, React/catalogo/sessao200, rotas proibidas de leads,
exportacao e nota403, e protecao do logout. Esse resultado complementa as
verificacoes estaticas acima; nao certifica ambiente ou coleta com dados reais.

### Prova final artificial relatada pelo agente principal — 30/11/2026

Atualizacao do relato anterior, sem reexecucao ou inspecao de dados por este
subtrabalho. O agente principal informou a conclusao no mesmo projeto artificial
separado, sem credenciais/dados reais e sem implantacao operacional real:

- Defaults consulta/off; usuario10001, diretorio0700, banco0600 e worker unico.
- TLS novo, Origin e cookies conferidos no ensaio HTTPS descrito acima.
- Fixture criada pelas funcoes de repositorio; restart, backup e restore com
  integridade e FKs verificadas e contagens iguais: 1 Place, 1 Note,
  1 Assessment e 1 Opportunity. Resultado limitado a essa fixture.
- Lote artificial residual admitido; transicao desativado/on com
  MAPSCOUT_AUTOMACOES_AUTOMATICAS=desabilitadas reconciliou o lote para
  interrompido. Consulta HTTP informou scheduler parado.
- Retorno para consulta/off; allowlist voltou a negar operacoes com403.
- Somente os dois containers proprios foram parados, preservando volumes.

Esses resultados substituem o estado pendente de backup/restore/parada do relato
anterior. Nao demonstram coleta Google, refresh, conformidade por campo/fonte,
egress bloqueado, amostra comercial ou prontidao de uma implantacao real.
Quatro arquivos deste subtrabalho novamente congelados apos este registro.

## Campos Google e refresh: permissoes ainda nao resolvidas

Fontes oficiais consultadas em30/11/2026:
[politicas Places API New](https://developers.google.com/maps/documentation/places/web-service/policies?hl=en),
[termos especificos](https://cloud.google.com/maps-platform/terms/maps-service-terms).
Permissoes por campo/fonte, cache, exclusao, atribuicoes e termos aplicaveis ainda
precisam ser confirmados para o uso proposto, inclusive historicos/backups. A regra
interna checado_em>60dias nao resolve essa analise e refresh sozinho nao demonstra
conformidade. Nao se conclui aqui a admissibilidade juridica/contratual da coleta.
Resolver esse gate antes de introduzir dados reais; quota/refresh Google reais
continuam sem validacao enquanto faltam credenciais e execucao autorizada.
