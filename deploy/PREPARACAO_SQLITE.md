# Preparação explícita antes do servidor

A importação não prepara schema. O lifespan normal verifica o banco antes da
reconciliação e do scheduler, sem corrigir tabelas. Ausência/incompatibilidade
interrompe o startup com uma orientação explícita. Nenhum CMD/entrypoint prepara
banco automaticamente; manter as fases abaixo separadas e conferir cada retorno.

Procedimento preparado por leitura e testes artificiais no Fedora. Docker Compose,
imagem, volumes e este procedimento operacional não foram executados nesta etapa.
Não há certificação de Windows. Exemplos são fictícios; não apontam ao banco
recuperado ou a backups preservados.

## Desenvolvimento sem container

Com diretório descartável já existente e dependências instaladas, em bash:

```bash
export PYTHON_DOTENV_DISABLED=1
export DATABASE_URL='sqlite:////caminho/absoluto/dev/artificial.sqlite'
uv run --no-sync mapscout preparar-banco --arquivo '/caminho/absoluto/dev/artificial.sqlite'
# Somente depois de confirmar sucesso, iniciar o servidor em etapa autorizada.
```

PowerShell (não executado nesta validação):

```powershell
$env:PYTHON_DOTENV_DISABLED='1'
$env:DATABASE_URL='sqlite:///C:/Temp/MapScoutDev/artificial.sqlite'
uv run --no-sync mapscout preparar-banco --arquivo 'C:\Temp\MapScoutDev\artificial.sqlite'
if ($LASTEXITCODE -ne 0) { throw 'Preparacao falhou; nao iniciar servidor.' }
```

O servidor continua sendo iniciado por comando separado. MAPSCOUT_SCHEDULER é
desativado por padrão. Não o ativar no desenvolvimento, preview ou validação.
Para revisão restrita, manter os procedimentos próprios do piloto,
incluindo preparação offline e lifespan=off, sem reaproveitar estes exemplos.

## Instalação nova com o Compose operacional

Antes de qualquer execução, preparar configuração privada, destino autorizado,
imagem, TLS, rede e permissões conforme o procedimento do ambiente. O arquivo
config.example contém apenas exemplos; não contém os secrets necessários.

1. Selecionar explicitamente `MAPSCOUT_SQLITE_FILE=/data/instalacao-nova.sqlite`
   na configuração da instalação nova. O Compose encaminha esse caminho como
   DATABASE_URL; usar o MESMO caminho na preparação. O diretório /data é o volume
   exclusivo da instalação. O default histórico do Compose só serve a bancos já
   preparados; não é uma autorização para acessar um volume existente.
2. Construir/selecionar a imagem sem iniciar backend/proxy.
3. Executar somente a CLI, usando o mesmo projeto, env-file e configuração do
   futuro servidor. Exemplo estrutural, que exige arquivo privado revisado:

```text
docker compose --env-file /caminho/privado/instalacao.env -f deploy/compose.yaml -p projeto-autorizado build backend
docker compose --env-file /caminho/privado/instalacao.env -f deploy/compose.yaml -p projeto-autorizado run --rm --no-deps backend python -m mapscout.cli preparar-banco --arquivo /data/instalacao-nova.sqlite
```

4. Conferir retorno zero da preparação e o destino informado. Só então, em comando
   separado e etapa operacional autorizada, executar up do backend/proxy no mesmo
   projeto. Se a preparação recusar um arquivo existente, PARAR; não repetir com
   atualização automaticamente. Não usar encadeamento que ignore o erro.

Não há serviço novo nem preparação em depends_on/entrypoint. O run é uma execução
pontual da imagem do backend, com o volume selecionado, sem subir dependências.
A imagem usa --no-install-project; por isso o procedimento invoca a mesma CLI
via `python -m mapscout.cli`, sem depender de console script instalado na imagem.
O comando normal do Dockerfile permanece exclusivamente Uvicorn.

### Automações em operação real previamente autorizada

O compose.yaml é uma base compartilhada com overrides artificiais, não uma prova
de que um destino está operando com dados reais. Ele apenas encaminha a variável
MAPSCOUT_SCHEDULER, usando desativado quando ausente. Não define ativado no arquivo.
Valores vazios/inválidos são encaminhados sem normalização para recusa pela app.

Para preservar as duas rotinas em uma instalação operacional já autorizada que
depende delas, o operador deve declarar `MAPSCOUT_SCHEDULER=ativado` explicitamente
no ambiente privado daquele projeto antes do restart autorizado. A aplicação lê
o valor após dotenv na importação; mudanças exigem reinicialização. Ausência agora
significa sem jobs. Não há detecção automática de produção ou ativação por hostname.

O exemplo config.example permanece desativado. compose.validation.yaml,
compose.local-validation.yaml e compose.restore.yaml fixam desativado, mesmo que
o ambiente do operador tenha opt-in. O piloto conserva lifespan=off e sua política;
nenhuma ativação foi acrescentada ao seu Compose ou Dockerfile. Render é uma
configuração legada sem destino operacional validado: não foi habilitado nela.

Na recuperação de uma instalação real, primeiro validar a cópia com automações
desativadas. Qualquer posterior retorno às rotinas exige a decisão operacional
explícita, sem usar o override de restore como mecanismo de ativação. Nenhum desses
procedimentos foi executado nesta etapa.

Com desativado, a reconciliação de lotes e os demais trabalhos explicitamente
solicitados preservam seus contratos. A flag controla o scheduler do lifespan;
não torna a aplicação normal somente leitura e não substitui a política do piloto.
Os endpoints de execução manual de rotinas exigem registro e retornam 503 quando
o scheduler está indisponível; não registram jobs para atender ao pedido.

## Banco existente ou incompatível

Nenhum restart/up atualiza o schema. O startup não substitui uma migração aprovada.
Antes de qualquer atualização: parar os consumidores em etapa autorizada, obter
preservação independente previamente autorizada e conferir destino, integridade,
recuperação e compatibilidade da cópia. Não executar esta tarefa sobre o banco
recuperado do Windows nem sobre backups preservados. Não copiar/migrar dados reais
como teste de startup.

Somente após autorização específica para o arquivo de trabalho e preservação
concluída, a CLI permite atualização inequívoca. Exemplo fictício de cópia
artificial autorizada (não executado nesta etapa):

```text
mapscout preparar-banco --arquivo /caminho/absoluto/dev/copia-autorizada.sqlite --atualizar-existente --confirmar-arquivo /caminho/absoluto/dev/copia-autorizada.sqlite
```

A confirmação deve ser o caminho canônico nativo exato. Não há migração automática,
rollback global ou autorização implícita por detectar schema antigo. A preparação
pode deixar mudanças parciais quando falha. Symlinks, hardlinks e auxiliares SQLite
pendentes são recusados pela CLI. Não apagá-los para contornar a recusa.

## Validação artificial local existente

start_local_validation.ps1 agora executa: build → CLI de criação exclusiva → seed
artificial que exige schema pronto → up. Cada etapa verifica seu retorno antes
de prosseguir. Usa apenas o projeto novo e o banco artificial daquele procedimento.
Não altera o fluxo do piloto restrito nem adiciona serviços de infraestrutura.
O helper ainda depende de cmdlet Windows; a ordem foi verificada estaticamente.

## Limites da verificação de startup

A verificação compara tabelas, colunas, PKs e FKs exigidas pelo metadata. Não é
um histórico versionado de migrações, auditoria de dados, verificação de índices,
CHECKs, tipos/defaults completos ou teste de durabilidade. SQLite em arquivo é
inspecionado por conexão separada em mode=ro. Em memória, usa a própria engine.
lifespan=off não executa essa verificação normal: os modos restritos preservam
seu preflight específico na importação. O healthcheck HTTP não substitui schema
pronto em um ambiente configurado deliberadamente com lifespan=off.
