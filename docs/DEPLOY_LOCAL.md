# Validacao local artificial

Este procedimento nao publica o sistema, nao usa dados reais e nao substitui a
validacao de producao. FastAPI continua servindo React; SQLite, regras de negocio,
allowlist e modos de revisao permanecem inalterados.

## Requisitos

- Docker Engine Linux e Compose existentes; Python3.12/Node22 para checks locais.
- OpenSSL existente, sem instalar ferramentas ou alterar o armazenamento de CAs.
- Porta11443 livre e subnet172.30.79.0/24 disponivel. Em conflito, interromper;
  nao parar outros projetos nem flexibilizar trust/protecao.
- Diretorio privado fora do repositorio, com nome `mapscout-local-<12 hex>`.
  O operador deve restringir suas permissoes. Certificado/chave/logs ficam ali.

## Iniciar

Na raiz do projeto, informe os caminhos reais privados do seu ambiente:

```powershell
& ./scripts/start_local_validation.ps1 -RunDirectory $diretorioPrivado -OpenSSL $opensslExistente
```

O script recusa projeto/volumes/redes existentes e TLS preexistente. Cria
certificado artificial de7dias para localhost, constroi as imagens com dependencias
travadas, prepara explicitamente o SQLite novo pela CLI, executa o seed artificial
e somente depois inicia o Compose local. Qualquer falha impede o startup.
Nao le `.env`: fornece explicitamente
`deploy/config.example` ao Compose. Nao usa o Compose operacional padrao.

Abre-se **https://localhost:11443/app**. Credenciais exclusivamente artificiais:
`validation` / `validation-only`. A chave de sessao desse Compose tambem e
deliberadamente ficticia/publica. Nunca reutilizar essa configuracao para dados
reais, acesso remoto ou producao.

O navegador pode apresentar aviso do certificado autossinado. Nenhuma CA foi
instalada no Windows. Nao desabilitar verificacao TLS globalmente. Os testes
automatizados confiam somente no certificado/SPKI gerado para essa instancia.

## O que o ambiente faz

- Uma instancia/backend UID/GID10001, um worker, sem reload e `lifespan=off`.
- Banco exclusivo `/data/validation-mapscout.db`,31leads artificiais do seed
  existente; volumes novos por projeto para dados e backups.
- Importar a aplicacao nao prepara nem conecta ao SQLite no modo normal.
  Schema e preparado pela CLI antes do seed e do servidor; `lifespan=off` pula
  a verificacao de startup e nao torna as rotas read-only. Nao montar banco pessoal.
- Sem inicializacao de scheduler/monitor, com quota de coleta zero e chave
  Google ficticia. MAPSCOUT_SCHEDULER=desativado fixo neste ambiente.
  Nao executar coleta ou enriquecimento de empresas reais.
- Backend sem porta publicada, em rede internal; proxy em rede de ingresso
  separada, unica publicacao `127.0.0.1:11443`. Trust somente172.30.79.2.
- Essa topologia e validacao geral artificial, **nao** certificacao do piloto
  restrito/egress/DNS. Nao reutilizar para dados reais sem novo gate operacional.
- Nginx existente exige localhost, preserva Host/scheme e aplica TLS; autenticacao,
  cookies e Origin continuam sendo politicas reais do backend.

## Checks e testes TLS

Manter os checks normais Python/frontend. Para os E2E de infraestrutura existentes,
usar Chrome instalado, certificado de teste explicito e ambos os modos de entrada:

```text
MAPSCOUT_INFRA_URL=https://localhost:11443
MAPSCOUT_INFRA_SCHEDULER=off
NODE_EXTRA_CA_CERTS=<diretorio privado>/tls/fullchain.pem
MAPSCOUT_TLS_SPKI=<SHA256 base64 da chave publica SPKI do certificado>
MAPSCOUT_INTERFACE_PRINCIPAL=react ou legado
MAPSCOUT_INFRA_RESULTS=<diretorio privado de resultados exclusivo>
node frontend/node_modules/@playwright/test/cli.js test --config frontend/playwright.infra.config.ts
```

Nao usar `--insecure` ou desabilitar TLS global. MAPSCOUT_INFRA_SCHEDULER=off indica
a expectativa do teste, nao configura o backend. A expectativa padrao tambem e
off; somente o valor explicito on verifica um scheduler ja ativado em outro
ambiente autorizado. Nao alterar este Compose artificial para satisfazer o teste.
O teste de exportacao busca consentimento somente dentro do dialogo de exportacao,
sem confundir a selecao de empresas da lista.

## Retomar, parar e rollback

Guardar o nome do projeto e o diretorio privado. Para os comandos Compose,
definir `MAPSCOUT_LOCAL_PROJECT`, `MAPSCOUT_LOCAL_TLS_DIR` e o modo desejado;
sempre usar `--env-file deploy/config.example`,
`-f deploy/compose.local-validation.yaml` e `-p <projeto-exclusivo>`.

- `stop` encerra somente esse projeto, preservando os volumes.
- `up -d --no-build --wait` retoma a imagem local ja construida.
- Alterar `MAPSCOUT_INTERFACE_PRINCIPAL` legado/react e recriar somente backend
  troca a entrada, sem restaurar banco. `/app` e `/legado` continuam existindo.
- Backup pelo `scripts/sqlite_backup.py`, com origem/destino absolutos; restore
  somente com aplicacao parada, confirmacao explicita e destino novo.
- Verificar labels de ownership antes de qualquer parada/remocao. Nao usar
  prune, apagar volumes de outros projetos ou remover os ambientes anteriores.

## Versionamento

Codigo, testes, tipos gerados, lockfiles, scripts e configs sao candidatos ao
commit. `.env`, bancos, TLS privado, estados, capturas e evidencias ficam fora.
Os relatorios operacionais antigos permanecem preservados localmente; links
historicos do ROADMAP podem apontar para esses documentos privados nao distribuidos.

Push e deploy externo continuam bloqueados. `autoDeploy:false` no YAML nao
comprova que o servico Render ja conectado deixou de atualizar; conferir o painel
antes de qualquer publicacao. Oracle/capacidade gratuita nao foi alterada.

O helper PowerShell ainda utiliza Get-NetTCPConnection do Windows. Nesta etapa
somente sua ordem foi verificada estaticamente; nao foi executado no Fedora ou
Windows. Para preparacao operacional separada, consultar
[PREPARACAO_SQLITE.md](../deploy/PREPARACAO_SQLITE.md).
