# Consolidacao local e validacao Docker - 19/10/2026

## Resultado

GO para commit local e demonstracao **exclusivamente artificial** em
`https://localhost:11443/app`. Nao e GO para dados reais, piloto comercial,
publicacao externa, certificacao de isolamento ou producao.

- Branch `codex/preparacao-deploy`, a partir de `origin/main` em `bc8320c`.
- Codigo React/Opportunity Engine/infra e testes antes somente locais foram
  selecionados explicitamente; nenhum push/merge em main foi executado.
- Variantes de env, bancos/sidecars, chaves, estados e evidencias excluidos do Git
  e dos contextos Docker. Nenhum `.env` real foi lido ou criado.
- Evidencias e relatorios operacionais anteriores preservados privadamente;
  nao houve limpeza destrutiva, instalacao de ferramentas ou upgrade de bibliotecas.
- `render.yaml` agora declara autoDeploy:false, sem alegar que a configuracao do
  servico Render ja conectado foi alterada. Push continua bloqueado.

## Infraestrutura efetivamente exercitada

Novo projeto Compose com volumes proprios de dados/backups e outro volume novo
de restore, sem reutilizar os ambientes anteriores. Backend UID/GID10001,
um worker, `lifespan=off`, sem porta publicada; proxy somente127.0.0.1:11443,
trust explicito do IP do proxy. Scheduler permaneceu parado; coleta quota0 e
chaves/credenciais exclusivamente ficticias.

Build real realizado tanto no worktree quanto em checkout novo exportado do
indice. Imagem final:
`sha256:d0ea4eaad0b3145dcbd64b037133741fa14e920f8c225f6c82aa56744350e785`.
Hashes137arquivos de fonte da imagem conferidos contra o checkout;3artefatos
React conferidos contra o build local validado.

TLS com certificado artificial novo, sem instalar CA no Windows. Curl com
`--cacert` respondeu200 em health/app; sem `--insecure`. Playwright confiou
somente na CA/SPKI de teste. Login, cookie Secure/HttpOnly/SameSite, Origin,
notas/XSS, status, filtros/paginacao, detalhe, refresh, Kanban, exportacao
consentida, login/logout HTML e rotinas indisponiveis passaram.

React -> legado -> React ensaiado recriando somente o backend novo, preservando
nota, assessment,31leads e volume, sem restaurar banco para trocar a entrada.
Reinicio apos o ensaio de restore terminou com React disponivel e backend healthy.

Backup consistente pela API SQLite, integrity_check e restore offline para
destino novo/confirmado, com aplicacao parada. Helper de restore sem rede,
nao privilegiado e sem sobrescrever origem. Hash logico de todas as tabelas
restauradas identico ao da origem; contagem de chamadas API permaneceu zero.

Os containers e volumes do piloto/validacao anteriores permaneceram intactos.
O proxy antigo continua com a falha de certificado identificada; nao foi
reparado/reconfigurado por este bloco. O novo ambiente e independente dele.

## Checks desta etapa

| Check | Resultado |
|---|---|
| Ruff/format/Mypy completos | PASS |
| Pytest final |951 PASS,0 falhas/erros/ignorados;206,085s JUnit |
| ESLint/TypeScript/types | PASS |
| Vitest final |268 PASS/24 arquivos |
| Build React | PASS |
| Playwright geral legado/React |46+46 PASS;desktop/mobile Chromium |
| Playwright HTTPS legado/React |6+6 PASS;React repetido na imagem do checkout |
| Parser PowerShell e diff staged | PASS |
| Indice: nomes de artefatos proibidos/assinaturas fortes de secrets | Nenhuma ocorrencia encontrada nos recortes examinados |

O executor Pytest recusava dotenv/rede externa e bancos fora do temporario no
processo principal. Rodada final:543conexoes em memoria/155temporarias,
nenhuma operacao recusada registrada. Nao e prova de isolamento de SO/processos
filhos; o teste de restart tem guardas existentes proprias.

Avisos preexistentes: Starlette/httpx e Node NO_COLOR/FORCE_COLOR. Nao houve
upgrades para elimina-los. Duracoes de suites nao sao novos benchmarks do Corte7;
limites/excecoes de desempenho aprovados permanecem inalterados.

## Ajustes e tentativas preservadas

- Dois testes TLS inicialmente falharam por seletor de consentimento ambiguo;
  corrigido para buscar checkbox somente no dialogo, sem mudar produto.
- Na repeticao, os mesmos cenarios esperavam executar rotina num ambiente criado
  deliberadamente sem scheduler. Novo parametro de teste explicito `off` exige
  scheduler parado, rotinas nao registradas e botao desabilitado; nao ativamos
  rotinas para fazer o teste passar. Com flag ausente, o teste ativo foi preservado.
- Removidos cinco espacos finais do template legado, sem mudanca semantica.
- Tentativas de checks/frontend em copia privada tiveram problemas de execucao
  iniciais; logs foram preservados, e os cinco checks foram repetidos com sucesso
  no diretorio principal apos os ajustes finais.
- Exportacao do indice teve uma tentativa com argumento PowerShell malformado;
  corrigido o argumento, exportacao/build reais passaram. Nenhuma fonte omitida
  foi compensada copiando arquivos privados para o contexto.
- Revisoes iniciais por subagentes verificaram exclusoes/completude. A revisao
  final delegada foi interrompida por limite de uso, nao considerada aprovacao;
  o principal concluiu os checks, conferencias de indice, imagem e resultados.

## Limites e proximos gates

O ambiente usa dados e credenciais artificiais/publicas, certificado autossinado
de7dias e acesso loopback. Nao usar para dados reais ou compartilhar externamente.
Nao foi certificado egress/DNS/IPv6 nem retomado prototipo de isolamento. Mobile
e emulado em Chromium, nao WebKit/dispositivo fisico. Nao houve chamada de negocio
externa solicitada nos probes; zero registros de API nao prova isolamento universal.

Historico documental privado pode permanecer nao rastreado; nao e codigo faltando
na release. Build/dependencias novas precisam de registries quando nao estiverem
em cache, sempre conforme lockfiles/imagens fixadas; ferramentas do host nao foram
instaladas e a arquitetura nao mudou.

Antes de push: confirmar branch/autodeploy do Render, destino/permissoes e
privacidade do repositorio. Antes de deploy: capacidade gratuita real, secrets
privados, armazenamento, TLS/Origin, backups e rollback no destino aprovado.
Oracle nao foi acessada/provisionada. Dados reais e Corte8 continuam nao autorizados.

Procedimento de uso/parada/retomada: [DEPLOY_LOCAL.md](DEPLOY_LOCAL.md).
