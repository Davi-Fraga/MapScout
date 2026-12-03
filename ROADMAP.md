# ROADMAP — MapScout

Nota de distribuicao: relatorios/evidencias operacionais referenciados neste
historico permanecem preservados localmente e podem nao integrar o checkout
distribuido. Guia publicavel de execucao: [validacao local](docs/DEPLOY_LOCAL.md).

## Blocos

- [x] **Bloco A** — Fundação e primeira coleta
      Esqueleto, loop de verificação (`make check`), cliente Places API,
      primeira coleta gravando no SQLite.
- [x] **Bloco B** — Cobertura real e base limpa
      Grid adaptativo em retângulos, jobs retomáveis, normalização,
      dedupe multinível, blocklist.
- [x] **Bloco C** — Enriquecimento e diagnóstico
      Crawler do site da empresa, e-mails, redes sociais, tecnologia,
      classificador de presença digital (níveis 0–9).
- [x] **Bloco D** — Qualificação
      Filtros, scoring determinístico, exportação, camada de IA ancorada.
- [x] **Bloco E** — Automação, API e painel
      API REST, painel web HTMX, Mini-CRM de vendas, exportação direta.
- [ ] **Bloco F** — Diferencial CNPJ (opcional)
      Dados abertos da Receita, matching por CEP + nome, filtro de empresa nova.

---

## Estado atual

**03/12/2026 — Render artificial publicado e verificado.**
SHA6bb0636 Live, branch de preparação, Auto-Deploy Off, consulta/quota0/
scheduler off/lifespan off/worker1. HTTPS, autenticação, cookies, Origin,
allowlist e jornada real Chrome desktop/mobile aprovados. Corrigido formato
da CA pública salvo sem delimitadores; primeiro preflight falhou fechado.
Restart efetivo preservou sessão,25 itens carregados e total32. Mediana HTTP aquecida389,31ms
em três leituras da página com25 itens, total32 oportunidades artificiais; não é prova de escala ou
cold start. Suítes completas02/12 permanecem válidas para o mesmo código,
sem alegar repetição hoje. Rollback Render real3b690b6→6bb0636 aprovado,
sem restore, com sessão/página/total preservados; artefatos têm código funcional
idêntico, não prova rollback de schema. Oito GETs com concorrência limitada
passaram(210,68–875,96ms), sem alegar meta500ms sob carga. Comparação SELECT
pós-restart e pós-rollback:16 tabelas/145 registros/13 sequências equivalentes ao backup;
sequências por nome/last_value, sem is_called ou novo dump/restore.
Timeout nativo PostgreSQL/Docker Linux indisponível hoje não foi contornado;
restore completo anterior preservado. Dados reais e produção operacional
permanecem NO-GO. [Relatório](docs/RENDER_ARTIFICIAL_PUBLICADO_20261203.md).

**02/12/2026 — alternativa de ingresso Render aprovada e recuperação atualizada.**
Implementado perfil de origem fixa, Host estrito, cookies Secure, forwarded
headers ignorados e limite global10 logins/minuto. Configuração incompleta
falha fechada; modos genéricos e allowlist preservados. Revisão independente
corrigiu comparação normalizada de Origin. Suítes finais aprovadas: Ruff/format,
Mypy152 arquivos, Pytest1464 aprovados/4 skips de symlink, Vitest268, build,
ESLint/TypeScript/types e184 E2E desktop/mobile nos dois bancos e entradas.
Corrigido vazamento entre fixtures de preflight/startup sem alterar produção.
Imagem real comprovou login/cookie/Origin/Host/limite global/allowlist,
worker1/lifespan off/sem forwarded headers, sem porta publicada.
Conexão PostgreSQL nativa recuperada sem alteração de rede; causa anterior
desconhecida. Backup atualizado34 leads/38 revisões, snapshot consistente,
restore novo com16 tabelas (inclui marcador), sequências, ACLs e restart aprovados.
Nenhum segredo existente do Render foi lido. Configuração privada/publicação
pendentes dos gates e da etapa manual de credenciais no navegador. Dados reais0,
sem Corte8, merge em main ou serviço pago.
[Registro desta continuação](docs/RENDER_INGRESSO_FIXO_E_RECUPERACAO_20261202.md).

**02/12/2026 — correção de concorrência e prontidão Render em execução aprovada.**
Plano aprovado inclui commit/push na branch codex/preparacao-deploy e deploy
artificial após os gates; não inclui dados reais, merge em main ou gastos.
SQL dos caminhos async operacionais extraído para unidades em threads, com
sessões fechadas na unidade e exclusão mantida até commit/finalização. Regressão
RED de saturação reproduzida; GREEN com Uvicorn/TCP real e PostgreSQL exclusivo,
incluindo cancelamento repetido. Pool5/overflow0 mantido. Preflight artificial
estrito cobre quota0, lifespan off, automações off, banco explícito e TLS/CA.
Integrados três commits remotos de preparo SQLite explícito e lifecycle seguro,
preservando o diff local em snapshot/patch verificáveis. Importação não prepara
schema; scheduler canônico opt-in, padrão OFF, com alias legado validado.
Revisão independente fechou risco nas fixtures: query de conexão e overrides
libpq PG* recusados antes de conectar. Validação integrada aprovada: Ruff/format,
Mypy150 arquivos, Pytest1394 aprovados/4 skips, ESLint/TypeScript/types,
Vitest268 e build;184 E2E desktop/mobile nos dois bancos e entradas. Build
Docker real UID10001 e guard fail-closed comprovados, sem ensaio de rede novo.
Timeout Vitest inicial preservado; repetição serial e padrão completas verdes.
Código integrado publicado em codex/preparacao-deploy, commit fb0767c;
push confirmado no remoto, sem force-push ou merge em main. Documentação e
evidências históricas privadas não selecionadas permanecem preservadas localmente.
Proxy de ingresso do Render sem CIDRs
comprovados; alternativa de origem fixa/limite global aguarda decisão explícita.
Backup novo bloqueado por timeout TCP5432 em Windows e Docker; projeto aparece
saudável no conector. Sem atribuição causal à VPN/rede, sem flexibilização TLS.
Coleta permanece0: [gate público de fonte/custo](docs/GOOGLE_PLACES_GATE_DADOS_REAIS_20261202.md).
Nenhuma alteração no serviço Render; Auto-Deploy Off e branch main reconfirmados.
Ver [plano aprovado](docs/superpowers/plans/2026-12-02-prontidao-render-e-dados-reais.md).

**01/12/2026 — ensaio Supabase cloud artificial e controle do Render.**
Projeto exclusivo mapscout-artificial Free, us-east-1, PostgreSQL17.12; SSL
enforcement ativo, Data API desabilitada, runtime limitado e TLS verify-full.
Conta correta acessada pelo Brave, com autorizacao do usuario para seu socio.
Bootstrap explicito e34 fixtures artificiais; equivalencia de quatro consultas
SQLite/cloud, E2E consulta e qualificacao desktop/mobile aprovados, backup17 e
restore17 em destino novo com igualdade integral dos registros. Imagem Docker
atual conecta ao cloud como UID10001 e passa preflight sem regravar schema.
Corrigidos search_path no papel do pooler, reserva apos flush/DML, pool5 sem
overflow e runbook de restore. Falhas e esperas cloud documentadas, sem ocultar
as rodadas anteriores. Medianas Windows/cloud de1160,90 a1796,33ms para34 casos:
nao atende500ms e nao certifica desempenho do Render ou bases grandes.
Auto-Deploy do servico Render confirmado **Off**; nenhum deploy/secret/push.
Checks finais aprovados: Ruff/format, Mypy137 arquivos, Pytest1077 (95 PostgreSQL),
ESLint/TypeScript/types, Vitest268, build e184 E2E gerais desktop/mobile nos dois
bancos e entradas. Mais4 E2E cloud finais, TLS/cookie/Origin/allowlist e CA
incorreta rejeitada. Segunda medicao pool5:1107,80 a1287,63ms de mediana, ainda
acima500ms; historico/carga distintos impedem atribuir diferenca ao pool.
Backup restaurado tambem preservou todas as15 tabelas apos reinicio local.
GO para encerrar ensaio cloud artificial restrito; sem GO para publicacao.
[Evidencias e gates](docs/SUPABASE_ENSAIO_CLOUD_20261201.md).
NO-GO para producao, dados reais e coleta; autorizacao de fonte/quota R$0 e
validacao no host Render continuam independentes. Instancia SQLite anterior
preservada. Os paragrafos datados seguintes sao registros historicos anteriores.
Revisao Hume identificou risco de bloqueio do event loop por SQL sincrono nos
caminhos async sob saturacao: pool5 apenas mitiga capacidade, sem corrigir esse
mecanismo. Gate separado antes de publicar operacoes irrestritas; sem refatoracao
ampla neste ensaio restrito.

**Adaptacao PostgreSQL autorizada e validada artificialmente em30/11/2026.**
Usuario aprovou executar o plano Render/Supabase primeiro em banco descartavel,
preservando SQLite e regras existentes. Catalogo/projecao compartilhados,
reserva transacional, bootstrap offline/preflight read-only, modos restritos e
backup/restore nativo implementados. Restore, TLS, proxy HTTPS, privilegios
limitados e persistencia apos reinicio comprovados localmente. Suites finais:
1.074 Pytest (92 PostgreSQL), 268 Vitest e 184 E2E desktop/mobile nos dois bancos
e duas entradas, com build estavel; Ruff/format/Mypy/ESLint/TypeScript/types/build
aprovados. Falhas anteriores de execucao concorrente documentadas e rodadas
completas repetidas sem enfraquecer testes. Limites de desempenho SQLite aprovados
anteriormente permanecem historicos, sem certificacao automatica para PostgreSQL.
Medianas locais PostgreSQL abaixo500ms para a fixture de1.000; regressao superior
a20% em alguns recortes e filtro vazio acima5ms documentados, sem estender a
excecao aprovada para SQLite. GO somente para concluir a prova local e solicitar
ensaio cloud artificial; producao/desempenho remoto continuam sem validacao.
[Relatorio atual](docs/POSTGRES_ADAPTACAO_E_VALIDACAO_20261130.md) e
[operacao PostgreSQL](deploy/POSTGRES.md). NO-GO para push, deploy e dados reais;
naquele corte ainda nao havia projeto Supabase criado. O registro seguinte
preserva a investigacao anterior.

**Decisao de hospedagem em investigacao (30/11/2026): Render Free + Supabase Free.**
Orcamento confirmado R$0; alvo futuro restaurantes/Goiania, amostra limitada ao
uso gratuito e permissoes comprovados. Supabase ainda sem projeto exclusivo;
chave Places a confirmar. Painel Render verificado em leitura: main/bc8320c,
Auto-Deploy On Commit; push segue bloqueado. PostgreSQL exige adaptacao explicita
de SQL/fingerprints/quota/transacoes/restricao/backup, nao apenas DATABASE_URL.
[Viabilidade e plano para decisao](docs/DEPLOY_RENDER_SUPABASE_VIABILIDADE_E_PLANO.md).
Sem mudanca de banco/arquitetura, criacao cloud, coleta real ou deploy nesta etapa.

**Atualizacao em30/11/2026 — correcao da abordagem geral e preparacao local autorizadas.**
Usuario ativou o fluxo do arquiteto e aprovou executar a sequencia recomendada:
corrigir abordagem/cache, preparar instancia local separada e somente depois
avaliar coleta real limitada e hospedagem. Os registros abaixo permanecem como
historico; a autorizacao atual nao resolve credenciais, finalidade/quota/fonte,
permissoes de armazenamento Google nem persistencia na hospedagem.

- Abordagem geral agora usa texto conservador canonico para todos os campos;
  hash de AiCache v3 rejeita caches anteriores sem reescrever historicos em GET.
- Scheduler pode ficar explicitamente desabilitado no lifespan operacional,
  preservando reconciliacao de lotes apos restart. Padrao existente preservado.
- Configuracao local separada preparada em `deploy/REAL_LOCAL.md`, HTTPS privado,
  SQLite exclusivo, worker unico, consulta/off inicial e quota0.
- Ensaios Docker/HTTPS/reinicio/backup/restore apenas artificiais; nenhuma coleta
  real, segredo pessoal, banco pessoal, push ou deploy publico executado.
- Render gratuito com SQLite efemero continua NO-GO para dados duraveis;
  configuracao efetiva/autodeploy do servico exige login e ainda nao foi confirmada.
- Caminho C continua efetivo enquanto gates reais estiverem abertos; caminhos
  VM A/B seguem suspensos. Corte8 e ressalvas de desempenho/escala inalterados.

Resultado e evidencias: [correcao e preparo local](docs/CORRECAO_ABORDAGEM_E_PREPARACAO_LOCAL_20261130.md).

**Direcao prioritaria aprovada: Caminho C, validacao artificial offline.**
Caminhos A/B suspensos ate novas evidencias materiais; sem novos experimentos
Desktop/VPN/hipervisor/firewall. Reparo minimo autorizado da venv concluido com
GO focal. Validacao artificial de isolamento entre oportunidades autorizada e
concluida em19/10/2026. Rodada final completa de software posteriormente autorizada
e concluida:951 Pytest,268 Vitest e92 E2E aprovados; aguardando aceite do relatorio.
Dados reais, piloto real, Corte8 e deploy nao autorizados.

Bloco posterior aprovado de preparacao/deploy local concluido: branch candidata,
imagem atual construida de checkout exportado e HTTPS artificial em localhost11443.
Commit somente local; push/publicacao externa continuam bloqueados.

**Mapa de conclusao:** [andamento objetivo](docs/ANDAMENTO_MAPSCOUT_20261019.md).
MVP funcional entregue; operacao privada comprovada e validacao comercial real
ainda pendentes. Nao abrir novos cortes automaticamente para declarar "tudo pronto".

**Migracao funcional React formalmente encerrada pelo usuario (08/10/2026).**
FastAPI serve o React; entrada selecionavel legado/react, padrao legado, com
HTMX/Jinja preservados em `/legado`. GO funcional nao autoriza deploy publico.
Os resultados efetivamente executados constam no relatorio de encerramento;
contagens e pendencias das secoes anteriores sao registros historicos.

**Fase 2: Opportunity Engine, cortes 1 a 7 funcionalmente aprovados; correcao focal de desempenho do corte 7 formalmente encerrada pelo usuario (09/10/2026).**
GO para o escopo corretivo, com excecao absoluta restrita aos tres recortes vazios
identificados; nao e GO para deploy nem certificacao de desempenho em producao.
HTTP 404 registrado -> oportunidade potencial -> abordagem fundamentada ->
contato manual. Tabelas aditivas e cache isolado; score/crawler/gerador antigo
preservados. Nenhuma base pessoal migrada. Corte 2 aprovado e implementado:
qualificacao humana/resultados manuais, historicos auditaveis e idempotencia.
Corte 2 formalmente aprovado pelo usuario. Plano final do Corte 3 aprovado;
segunda familia/catalogo implementados, validados e formalmente aprovados.
Avaliacoes locais em lote/cobertura implementadas no Corte 4. Nenhum deploy publico.

---

## Decisões registradas

### Versionamento local e Docker atualizado: bloco aprovado (19/10/2026)

- Usuario aprovou branch/commit local seguro e validacao Docker atualizada,
  sem push ou deploy externo. Branch codex/preparacao-deploy, estado preservado.
- Ignores Git/Docker reforcados; fontes/fixtures/templates necessarios mantidos.
  render.yaml declara autoDeploy:false, sem alegar alteracao do servico conectado.
- Novo compose.local-validation.yaml: projeto/volumes exclusivos, HTTPS somente
  loopback11443, backend sem porta publicada, UID10001, um worker/lifespanoff,
  scheduler parado, quota0 e credenciais artificiais. Nao e piloto real/egress
  certificado. Ambientes anteriores nao foram alterados.
- TLS E2E atualizado para porta local explicita e scheduler off; consentimento
  de exportacao localizado dentro do dialogo, sem alterar regras funcionais.
- Codigo consolidado deve acompanhar modulos/testes/frontend/lockfiles completos;
  documentos operacionais privados e evidencias ficam preservados fora do commit.
  [Resultado e limites](docs/VALIDACAO_LOCAL_DOCKER.md):951 Pytest,268 Vitest,
  92 E2E gerais e12 TLS nos dois modos PASS; imagem/fonte/build conferidos,
  persistencia/backup/restore/rollback artificiais PASS. Sem producao certificada.

### Preparacao de versionamento e deploy: inspecao Git (19/10/2026)

- Usuario priorizou somente deploy/preparacao e pediu verificar o GitHub.
  [Diagnostico e plano para aprovacao](docs/PREPARACAO_VERSIONAMENTO_E_DEPLOY_PLANO.md).
- Pull atualizado; main=origin/main em bc8320c de04/09/2026. Novas funcionalidades
  ainda sem commits:35 rastreados modificados e421 arquivos novos na inspecao.
  React/Opportunity Engine/deploy ausentes do checkout de origin/main.
- Plano: branch candidata, selecao explicita/revisada, exclusoes privadas,
  templates seguros, neutralizar autodeploy legado e validar antes de commit.
  Confirmar destino/permissoes/privacidade/autodeploy antes de qualquer push.
- render.yaml antigo habilita autoDeploy; vinculo a servico ativo desconhecido.
  Nenhum add/commit/push, alteracao de configuracao ou infraestrutura executado.
  Sem leitura/criacao de `.env`, secrets, bancos ou deploy publico.
- Hospedagem gratuita ainda depende de conta/capacidade/condicoes comprovadas;
  arquitetura preservada, sem nova rodada funcional ou experimento de rede.

### Validacao final completa antes de decidir hospedagem (19/10/2026)

- Usuario autorizou fechar os checks antes de deploy, com checklist e progresso.
  [Relatorio e limites](docs/VALIDACAO_FINAL_SOFTWARE_20261019.md).
- Ruff/format completos PASS (197 arquivos na conferencia final), Mypy PASS
  (127 arquivos),951 Pytest
  PASS sem falhas/erros/ignorados; ESLint/TypeScript/types/build PASS;268 Vitest
  PASS em24 arquivos;46 E2E legado +46 React PASS, desktop/mobile em ambos.
- Sem alteracao funcional/src, contratos ou regras; somente executor documental,
  evidencias, build gerado e documentacao. Falhas iniciais do executor preservadas,
  corrigidas nele e suite inteira repetida. Nenhuma dependencia instalada/atualizada.
- GO tecnico para esta validacao artificial; NAO e GO para producao, egress,
  HTTPS/proxy reais, operacao privada ou piloto comercial. Config geral E2E exclui
  piloto HTTPS separado; mobile usa Chromium emulado, nao Safari/dispositivo real.
- Antes de deploy: versionar arvore local validada (ha frontend/modulos nao
  rastreados), confirmar hospedagem viavel sem custo, configurar secrets privados
  e validar armazenamento/backup/HTTPS/rollback no destino com dados artificiais.
  Nenhum commit/push/deploy ou arquivo `.env` real criado ou consultado.
- CaminhoC mantido; A/B suspensos, ressalvas do Corte7 preservadas. Sem novas
  funcionalidades ou rodada de infraestrutura iniciada automaticamente.

### Validacao focal atual/todos e mapa do projeto (19/10/2026)

- Usuario aprovou plano do subagente com ajuste do principal: uma empresa,
  oportunidade tecnicaT e humanasA/B; catalogo atual versus estado=todos.
- [Resultado focal](docs/VALIDACAO_ISOLAMENTO_OPORTUNIDADES.md):1teste PASS,
  sem efeito em B/T; A obsoleta permanece historica. Contagens2atuais/3todos,
  uma empresa distinta; evento vigente excluido apos correcao, historico intacto.
  Score37/status em_conversa preservados, sem mudanca em regra/contrato/src.
- Ruff/format/Mypy do arquivo PASS; suites completas/frontend/infra nao repetidos.
  Tentativas de verificador/fixture e sondagem local de dependencia negada
  preservadas nas evidencias. Nenhum socket/bind liberado ou servico externo usado.
- Revisao por subagente sem bloqueadores apos melhorar fixture; nao validacao
  humana independente. [Andamento](docs/ANDAMENTO_MAPSCOUT_20261019.md) distingue
  MVP funcional concluido, ambiente/privacidade/piloto real pendentes e expansoes
  opcionais. Recomendacao: encerrar esta rodada apos aceite, sem proximo corte automatico.
- CaminhoC prioritario, A/B suspensos; R1-R6 vazios, dados reais/Corte8/deploy
  nao autorizados. Preservadas ressalvasC7/100k/concorrencia e controles existentes.

### Reparo minimo da venv Python3.12 autorizado e concluido (14/10/2026)

- [Relatorio e evidencias](docs/PYTHON312_WINDOWS_REPARO_MINIMO.md): backup privado
  do cfg e manifestos antes/depois, processos verificados e candidato revalidado.
  Alterada somente linha home para CPython3.12.15 local em uv/Roaming.
- 5075 arquivos inventariados; diferenca exata so no cfg, demais bytes/campos/LF
  preservados.53 distribuicoes/4188 hashes RECORD integros;77 requisitos sem erro.
  Scripts/pacotes/lockfiles e anchors do runtime nao mudaram.
- Inicializacao/prefixos/site/stdlib/SSL e SQLite em memoria/modulos nativos PASS;
  Ruff/Mypy/Pytest somente versoes, sem suites. GO focal para ambiente reparado,
  nao validacao funcional completa nem autenticacao upstream da distribuicao.
- Sem app importada, banco existente, instalacao/download/recriacao/PATH/3.14,
  servidor ou nova atividade. Parar para aceite;C prioritario,A/B suspensos,
  dados reais/piloto/Corte8/deploy vedados, modos/allowlist/regras/C7 preservados.

### Caminho C aprovado e diagnostico focal Python3.12 (14/10/2026)

- Usuario selecionou C e suspendeu A/B; somente diagnostico/plano, sem reparar.
- [Diagnostico e plano minimo](docs/PYTHON312_WINDOWS_DIAGNOSTICO_E_PLANO.md):
  home da venv aponta base temporaria com stdlib incompleta; falha encodings
  reproduzida isoladamente. Causa/autoria da perda de arquivos nao determinada.
- Base local versionada uv/Roaming CPython3.12.15 funcional; cinco hashes binarios
  iguais a base anterior,1094 fontesAST validos. Sem assinatura upstream validada.
- 53 distribuicoes,4188 hashes RECORD conferidos sem divergencias/ausencias;
  versoes coincidem com lock. Nao ha evidencia para reconstruir toda a venv.
- Recomendado somente repontar home apos backup/aprovacao, sem instalacao/download,
  upgrade ou3.14. Validacao pos-reparo limitada; nao iniciar suite/atividade seguinte
  automaticamente. Nenhum cfg/pacote/runtime alterado ou app/banco importado.
- Modos/allowlist/regras/quality-v1 e ressalvasC7 preservados; R1-R6 vazios.

### Pre-provisionamento aceito e comparacao A/B/C (14/10/2026)

- Usuario aceitou o relatorio e manteve NO-GO para VM no host atual; nenhum
  requisito material foi considerado resolvido por esta analise documental.
- [Comparacao conclusiva para aprovacao](docs/PILOTO_DECISAO_CAMINHOS_A_B_C.md):
  priorizar C (validacao artificial offline); B somente se outro computador
  pessoal ja existir e cumprir gates; A estacionado ate evidencia material nova.
- C permite revisar/testar regras existentes com fixtures, nao certificar
  isolamento nem iniciar piloto real/Corte8. Execucao depende de runtime valido
  e escopo especifico; reparo da venvPython3.12 e pendencia independente ainda
  nao autorizado/executado. Sem substituicao por3.14 ou upgrades implicitos.
- Nenhuma nova sondagem/experimento/instalacao/infraestrutura/codigo funcional.
  Resultados anteriores e ressalvas C7 preservados. NO-GO para criarVM, dados
  reais, integracao, piloto e deploy; aguardar proxima aprovacao.

### Arquitetura VM aprovada e pre-provisionamento passivo (14/10/2026)

- Usuario aprovou arquitetura candidata: VM privada, systemd/Uvicorn/Nginx locais,
  sem Compose/controlador netns. Autorizacao atual somente documental/passiva.
- [Pre-provisionamento](docs/PILOTO_VM_PRE_PROVISIONAMENTO.md): hostWindowsHome,
  10 cores/16 logicos/15,71GiB RAM, apenas 0,9-1GiB livres; D com95,19GiB livres.
  Nenhum hipervisor dedicado/console identificado nas consultas; WSL nao comprova
  adequacao. Token nao admin; administracao e isolamento privado ainda pendentes.
- Candidatos: Ubuntu Server24.04LTS/Python3.12 e VirtualBox base a homologar, nao
  instalado; versoes, midias assinadas, builder e transferencia offline pendentes.
  NO-GO para criar VM artificial ate resolver gates e obter nova aprovacao.
- Nenhuma VM, inicio, instalacao, teste/alteracao de rede/firewall ou infraestrutura.
  Runtime consulta/1worker/lifespan off e allowlist preservados; qualificacao futura
  somente artificial aprovada. Dados reais/integracao/piloto/Corte8/deploy NO-GO.
- Venv Windows: executavel base existe, encodings ausente no path consultado;
  pendencia independente sem reparo/rebuild. Suites nao reexecutadas; ressalvas C7 mantidas.

### Encerramento dos diagnosticos Desktop e viabilidade de VM (14/10/2026)

- Usuario aprovou encerramento do retesteVPN e decidiu encerrar diagnosticos
  repetitivos de publicacao Desktop. Sem evidencia para atribuir problema ao SENAI.
- [Plano arquitetural para aprovacao](docs/PILOTO_VM_LINUX_VIABILIDADE_PLANO.md):
  comparar Compose na VM com systemd/FastAPI/Nginx locais; recomendada variante
  local, firewall nativo da VM e tunelSSH privado, sem controlador WSL/netns.
- GO arquitetural condicionado para propor implementacao artificial; aguardar
  aprovacao antes de criar/configurar VM. Gates de isolamento/DNS/TLS/startup,
  allowlist, SQLite, reboot/backup/rollback e operabilidade todos pendentes.
- Apenas inspecao estatica/documentacao; nenhum experimento, acesso externo ou
  mudanca funcional/infraestrutura. Modos restritos e regras comerciais preservados.
- Pendencia independente: venvWindows/Python3.12 com falha de biblioteca padrao
  observada; nenhum reparo/rebuild autorizado ou executado. Nao substituir por3.14.
- NO-GO para dados reais/integracao/piloto real/deploy; Corte8 nao iniciado.
  Ressalvas C7/escala/concorrencia e matriz vazia de seis casos preservadas.

### Repeticao A/B com VPN informada como conectada (14/10/2026)

- [Diagnostico comparativo](docs/PILOTO_TRANSPORTE_AB_VPN.md): mesmo helper/imagem,
  portas/IPAM/Engine, A1/B1/B2/A2 artificiais. Resultado identico ao baseline:
  A internal Ports vazio/TCP recusado; B publica loopback e responde200/marcador.
- Quatro comparacoes pareadas aprovadas; metadados sanitizados de VPN/adaptadores,
  rotas/DNS registrados, sem segredos ou alteracao de VPN/firewall/redes SENAI.
  Estado VPN anterior desconhecido: nao e prova causal VPN off/on.
- Quatro containers/quatro redes proprios removidos e ausencia reconfirmada por
  UUID; recursos anteriores preservados. Nenhum nft/regra ou MapScout alterado.
- Sem evidencia nova para revisar recomendacao de avaliar VM dedicada; NO-GO
  para dados reais/integracao mantido. Nenhuma VM criada ou piloto real executado.
  Venv3.12 indisponivel; helper stdlib rodou em Python3.14 sem novas dependencias.
  Suites completas nao reexecutadas; ressalvas C7 e producao preservadas.

### Prototipo sintetico A+C: interrupcao no gate 1 (14/10/2026)

- Usuario aprovou condicionalmente a arquitetura, exclusivamente para prototipo;
  integracao ao MapScout depende de nova aprovacao. Etapa B **nao concluida**.
- [Relatorio do prototipo](docs/PILOTO_ISOLAMENTO_ETAPA_B_PROTOTIPO.md): tabela inet
  instalada em namespace artificial, readback/atomicidade comprovados; counters
  zero nao provam trafego/conntrack/egress. Marcador de ownership ausente no JSON
  nft1.0.6: remocao seletiva recusada, condicao de parada aplicada sem relaxamento.
- Quatro fixtures com UUIDs exclusivos removidas, consulta por labels sem recursos
  restantes; sem volumes/portas publicadas nem alteracao do stack original.
- Nove testes focais novos e tres do helper A/B aprovados; Ruff/format/Mypy focais.
  Gates de egress/DNS e launcher/nonce/restart nao executados; suites completas nao
  reexecutadas nesta fase. NO-GO para integracao e isolamento validado.
- Recomendada avaliacao de VM Linux dedicada em plano separado, sem presumir que
  ela resolve ownership/lifecycle. Nenhuma VM criada ou infraestrutura real alterada.
  Dados reais/piloto real/Corte8/deploy nao autorizados; ressalvas C7 preservadas.

### Opportunity Engine - correcao focal de desempenho do corte 7 (09/10/2026)

- Plano especifico aprovado. SQL/UDFs anteriores congelados em testes, DTO inteiro
  equivalente; contratos e React funcional inalterados. Sem novos indices/tabelas/cache.
- Entrada contextual calculada uma vez por linha; hash SQL compartilha serializacao
  canonica sem construir Place; ultima raiz antes da recursao; JSON de referencias
  de eventos apenas na pagina, com fatos de filtro/qualidade antes de LIMIT.
- 48 benchmarks pareados completos,288 leituras cronometradas em SQLite artificial,
  1k/10k/20k/100k, seletividade/historicos/paginas profundas e EXPLAIN/contadores.
- Misto1k/10:232,3 ->104,0ms; misto1k/100:654,2 ->334,5ms. Todas30 medianas1k<500ms.
  100k amplo:19,7 ->9,8s, ainda nao interativo. Regressao20% passou45/48 recortes;
  tres recortes vazios3-5ms falharam percentual (+1,05-1,26ms), sem ocultacao.
- Usuario aprovou as30 medianas1k<500ms, os45 recortes dentro de20% e,
  excepcionalmente, mediana ate5ms apenas nos tres recortes vazios identificados.
  Os tres continuam fora da regra percentual original; nao generalizar a excecao
  a consultas nao vazias nem a futuros benchmarks. GO para encerrar a pendencia.
- Medicao pareada: Python3.12.15/SQLite3.53.1/Windows11, mesma base artificial,
  aquecimento e tres leituras alternadas por versao, consulta completa/hidratacao.
  Contadores instrumentados separados da aceitacao; faixas/EXPLAIN no relatorio.
  Sem carga concorrente de producao; SQLite escritor unico e escala100k limitados.
- Validacao final completa:896 Pytest,234 Vitest,92 Playwright nos dois modos/
  desktop/mobile; Ruff/format/Mypy, ESLint/TypeScript/types/build aprovados.
- [Relatorio corretivo e evidencias](docs/OPPORTUNITY_ENGINE_CORTE_7_DESEMPENHO.md).
- Nenhum banco pessoal/.env/rede externa real/deploy. Corte8 nao iniciado.

### Preparacao de piloto operacional de qualidade comercial (09/10/2026)

- [Plano para aprovacao](docs/PILOTO_OPERACIONAL_QUALIDADE_COMERCIAL_PLANO.md):
  ensaio artificial separado de futura amostra real autorizada, usando somente
  catalogo, evidencias, qualificacoes e historicos existentes. Usuario aprovou
  exclusivamente a etapa artificial; etapa real continua sem autorizacao.
- [Ensaio artificial executado](docs/PILOTO_OPERACIONAL_QUALIDADE_COMERCIAL_ENSAIO_ARTIFICIAL.md):
  24 oportunidades/12 tipos e cinco controles separados;24 comparacoes equivalentes,
  blocklist/contextos/historicos respeitados, nenhum evento/contato/abordagem gerado.
  Segunda leitura do proprio agente, nao validacao humana independente.
- 70 testes Pytest e30 Vitest existentes aprovados; Ruff/format/Mypy aprovados.
  Banco descartavel e rede externa bloqueada. Sem navegador/deploy/HTTPS real nesta etapa.
- GO somente para preparar etapa real, sujeito a nova aprovacao e gates de seguranca.
  Nao certifica eficacia comercial, producao ou escala; ressalvas corretivas preservadas.
- Sem contato automatico, inferencia de conversao, novos estados ou implementacao
  do Corte8. Dados reais e eventual contato manual exigem autorizacoes separadas.

### Aceite do ensaio e preparacao do piloto real restrito (13/10/2026)

- Usuario encerrou formalmente o ensaio artificial:24 comparacoes e cinco controles
  aceitos somente para coerencia local, nao eficacia comercial ou validacao de mercado.
- [Preparacao para aprovacao](docs/PILOTO_REAL_RESTRITO_PREPARACAO.md): matriz de seis
  slots sem empresas/IDs reais, roteiro, autorizacoes, privacidade e recuperacao.
- Verificacao local efetiva, artificial: Uvicorn loopback/lifespan off, login/origem,
  revisao/contexto/catalogo, restart e backup/restore; scheduler parado nos tres
  processos.146Pytest, Ruff/format/Mypy aprovados; sem browser/Docker/TLS real novo.
- Startup normal registra rotinas e importacao prepara schema/dados. Instancia de
  revisao exige banco separado, modo sem rotinas, egress e rotas operacionais restritos,
  backup e gates do host escolhido; nenhum ajuste de infraestrutura real realizado.
- GO somente para solicitar autorizacao de execucao; NO-GO para dados reais agora.
  Fonte/operadores/retencao/ambiente ainda pendentes. Nenhum piloto real/Corte8/deploy.
- Ressalvas corretivas e de producao preservadas, sem novas otimizacoes ou promessas
  de desempenho interativo100k/concorrencia de producao.

### Aceite da preparacao e plano de isolamento tecnico (13/10/2026)

- Preparacao documental/verificacoes artificiais formalmente encerradas pelo usuario.
  GO para preparar/validar isolamento; NO-GO para dados reais e execucao do piloto.
- [Plano especifico para aprovacao](docs/PILOTO_ISOLAMENTO_TECNICO_PLANO.md):
  inventario estatico76 declaracoes FastAPI e dependencias React; allowlist por
  metodo/rota, guard backend, UI restrita e stack privado independente com egress negado.
- Proxy sozinho nao resolve SPA, OperationsSync e controles de abordagem/CRM.
  Lifespan off nao e read-only; importacao prepara banco. Startup, cookies por origem,
  rotas manuais, jobs residuais e isolamento de rede precisam de gates mensurados.
- Nenhuma aplicacao/proxy/infraestrutura implementada nesta etapa; testes propostos,
  nao executados. R1-R6 vazios, sem fonte/dados/operadores reais autorizados.
- Bloqueadores mantidos: aprovacao do plano, prova Docker/egress/rotas/TLS privados,
  fonte minima autorizada, operadores/retencao/backup. Corte8 e deploy nao autorizados.

### Isolamento tecnico do piloto: implementacao artificial (13/10/2026)

- Usuario aprovou o plano e exclusivamente implementacao/provas artificiais.
  Modos `desativado` (padrao), `consulta` e `qualificacao`; allowlist efetiva por
  metodo/rota antes de DI/handlers, React restrito e preflight de banco exclusivo.
- Inventario runtime artificial:84 pares metodo/rota e um mount; supera as76
  declaracoes estaticas por incluir metodos automaticos. Rotas operacionais,
  equivalentes legados, cache/abordagem/exportacao e eventos comerciais negados.
- Stack separado, credenciais ficticias, seed explicito offline, worker/replica
  unicos, UID nao privilegiado, volumes proprios, loopback/TLS e rede interna.
  Lifespan restrito recusado; importacao ainda pode preparar o banco e nao e RO.
- Suites reexecutadas apos ultimo ajuste:938 Pytest,268 Vitest,46 Playwright por modo normal legado/
  React desktop/mobile, Ruff/format/Mypy/lint/TypeScript/types/build aprovados.
  Preview normal somente regressao; nao comprova isolamento do stack restrito.
- Docker Linux29.1.3 real:build/seed,UID/permissoes,recusa lifespan,recriacao
  nos dois modos e backup/restore integrais aprovados. SentinelaTCP/HTTP/DNS
  passou com controle positivo, limitada a outra bridge artificial.
- NO-GO para isolamento completo:porta proxy configurada sem publicacao efetiva,
  HTTPS e quatro E2E restritos falharam antes da jornada. Host/gateway/firewall e
  resolver nao comprovados integralmente; IPv6 apenasloopback, sem sentinela.
  Nenhum relaxamento de origem/rede ou mudanca em infraestrutura operacional.
  [Registro de implementacao](docs/PILOTO_ISOLAMENTO_TECNICO_IMPLEMENTACAO.md).
- R1-R6 permanecem vazios. NO-GO para dados reais/piloto real; fonte, operadores,
  retencao e autorizacao especifica ainda pendentes. Corte8/deploy nao iniciados.
- Ressalvas corretivas do Corte7 e de escala/concorrencia de producao preservadas.

### Ingresso privado e gates restantes: investigacao focal (13/10/2026)

- Usuario aceitou entrega funcional do isolamento e manteve NO-GO tecnico/dados
  reais. Autorizou apenas investigacao e plano; nenhuma correcao implementada.
- Compose renderizado e HostConfig concordam com127.0.0.2:9443->8443, mas Ports
  efetivo permanece8443=[] no proxy running. Nginx -T/TCP local aprovados;
  TLS1.3/CA/SAN verificados pela rede privada e GETsessao401; Host errado recusado.
  Isso nao valida HTTPS no host, login, cookies ou CSRF do stack restrito.
- Loopback127.0.0.2 passou bind/conexao artificiais no Windows;9443 recusou em
 127.0.0.1 e127.0.0.2. Falha imediata e publicacao nao materializada no Engine;
  causa interna ligada a endpoint somente internal permanece hipotese semA/B.
- DNS local proxy positivo, nome artificial SERVFAIL; sentinelaTCP/HTTP/DNS
  positiva em seu proprio container e negativa no backend. Gateway/upstreamDNS
  nao comprovados; IPv6 somenteloopback, sem alegar ensaio de bloqueioIPv6.
- Copias readonly antes/depois:integridade/FKs,schema e todas as linhas identicos.
  Containers existentes iniciados e parados novamente; sem redes/volumes novos,
  alteracao de firewall, contatos ou servicos reais. Suites completas anteriores
  preservadas como evidencia anterior, nao reexecutadas neste corte documental.
- [Diagnostico e plano para aprovacao](docs/PILOTO_INGRESSO_PRIVADO_DIAGNOSTICO_E_PLANO.md):
  propostoA/B de transporte sintetico sem app/banco; topologia corretiva somente
  apos causa demonstrada e enforcement scoped mensuravel, sem permissao implicita.
- R1-R6 vazios; NO-GO para isolamento completo,piloto real e deploy. Ressalvas
  de desempenho/concorrencia do Corte7 preservadas. Nenhum Corte8 ou correcao nova.

### Etapa A aprovada: A/B de transporte artificial (13/10/2026)

- Usuario autorizou apenasEtapaA; EtapaB permanece NAO autorizada. Servico literal
  Nginx semMapScout/TLS/auth/banco,secrets,volumes ou bindglobal; imagem localfixada,
  pullnever. Redes/containersexclusivos; piloto anterior nao iniciado nem conectado.
- OrdemA1/B1/B2/A2, constantes imagem/IPAM/IP/porta/UID/comando. SomenteB publicou
 127.0.0.2:9443 e respondeuTCP/HTTP200 com marcador,2/2. Acontroleinterno passou,
  masPorts18080=[] e hostrecusado,2/2. Controles404/pre/post e limpeza passaram.
- Associacao demonstrada entre internal e publicacao neste ambiente, sem declarar
  bug universal ou causa definitiva do Engine. Nova origem/TLS/Origin nao se
  justificam pelo transporte. Ingresso separado do proxy e apenas candidato,
  condicionado a plano/enforcement scoped e nova aprovacao, jamais bridge ao backend.
- Recursos A/B removidos aposownership; zero remanescentes tambem nas tentativas
  abortadas/preliminar. Volumes/evidencias anteriores preservados.3 testes de
  ownership,Ruff/format/Mypy focais; suites completas anteriores nao reexecutadas.
- [Relatorio e evidencias A/B](docs/PILOTO_TRANSPORTE_AB_ETAPA_A.md).
- GO para encerrarEtapaA/solicitar aprovacao do proximo plano; NO-GO isolamento,
  EtapaB,dadosreais,piloto/deploy. Host/gateway/DNS/IPv6 e HTTPS/cookies/CSRF/browser
  permanecemgates. R1-R6 vazios,Corte8 nao iniciado,ressalvasCorte7preservadas.

### Etapa A encerrada e planejamento da Etapa B (14/10/2026)

- Usuario encerrou formalmenteA/B e autorizou SOMENTE investigacao/planoEtapaB.
  Associacao internal/publicacao aceita no ambiente, sem conclusao universal.
- [Plano especifico para aprovacao](docs/PILOTO_ISOLAMENTO_ETAPA_B_PLANO.md):
  comparacao ingresso separado,relay local e enforcement por namespace; candidata
  A+C com controlador externo e launchers fail-closed, sem privilegios nos workers.
- Engine inicialmente ausente; usuario iniciouDesktop. Leituras passivas confirmaram
  root/setns e ferramentas no contexto do daemon:nft1.0.6,iptables/ip6tables1.8.9
  nf_tables. Namespace validado porhostname e inode doSandboxKey; PIDexterno WSL
  nao equivale ao PID visto pelo daemon. Nenhuma regra instalada/modificada.
- Ruleset privado mostrou DNS127.0.0.11 DNATprioridade-100 para portas efemeras;
  plano exige bloqueio antesDNAT,defaultDROP,tuples exatos e gate porstart/nonce.
  Nao basta bloquear53 depoisNAT,permitirloopback inteiro ou depender de restart=no.
- Tres containers encontrados running na primeira inspecao disponivel,semstart/
  stop/recreate nesta etapa; nao atribuida a causa desse estado. Sem banco/secrets,
  HTTP da aplicacao, alteracao de redes/interfaces/firewall ou dados reais.
- Instalar/reaplicarfiltros,ingressoHTTPS,egresshost/gateway/DNS/IPv6,lifecycle e
  suites completas sao provas FUTURAS. Se gatefalhar,recomendarVMdedicada,sem
  improvisar privilegios. ImplementacaoEtapaB continua NAO autorizada.
- GO somente para submeterplano; NO-GO isolamento,piloto real/deploy; R1-R6vazios,
  Corte8naoiniciado e ressalvas desempenho/concorrenciaCorte7preservadas.

### Opportunity Engine - corte 7: implementacao (09/10/2026)

- Plano aprovado. quality-v1 consultiva por oportunidade, quatro proximos passos,
  motivos/referencias, fonte/contexto/limites e eventos declarados, sem nota ou estado novo.
- Catalogo/acompanhamento compartilham SQL; filtros e contagens antes da pagina,
  compatibilidade explicita. Blocklist autoritativa; descarte nao cria opt-out.
- React conserva URL/retorno e invalida projecao por eventos/revisoes/bloqueio;
  nenhuma mudanca no POST comercial, scoring, CRM, historico ou familias.
- Matriz artificial48 e testes complementares; benchmarks pareados tecnicos,
  humanos e mistos; EXPLAIN/ajustes focais sem indice/materializacao persistida.
- Performance PARCIAL: amostra mista1k/10 registros444ms apos reduzir validacao
  duplicada, mas regressao acima20%; historico100 tambem excede500ms.
- Politica excepcional de dados sensiveis documentada, sem exclusao implementada.
- Validacao:824 Pytest,234 Vitest, Ruff/format/Mypy, lint/TypeScript/types/build;
  46 E2E por modo legado/react e8 revalidacoes focais apos o ultimo ajuste SQL.
- [Relatorio e limites](docs/OPPORTUNITY_ENGINE_CORTE_7.md).
- Nenhum banco pessoal/.env/rede externa real/deploy. Corte8 nao iniciado.

### Opportunity Engine - corte 7: investigacao e plano (09/10/2026)

- Corte6 formalmente aprovado pelo usuario. Corte7 somente planejado, sem codigo.
- Proposta: matriz de evidencia/contexto/revisao/limites e quatro proximos passos
  explicaveis; sem nota numerica, heranca, CRM novo ou automacao de contato.
- Catalogo/detalhe com projecao SQL compartilhada e filtros autoritativos;
  maturidade somente declarada, viabilidade desconhecida, blocklist preservada.
- Piloto artificial e roteiro futuro consentido; politica excepcional para dados
  sensiveis apenas documentada, sem modificar historicos.
- Seis benchmarks existentes reexecutados em arquivo descartavel:20k oportunidades
  ~2,18s/100k ~23,69s; limitacoes globais e medicao focal propostas, sem refatorar SQL.
- 186 testes existentes de contexto/historico/catalogo/mobile/relatos aprovados;
  nao sao testes de uma implementacao do Corte7. git diff --check aprovado.
- [Plano para aprovacao](docs/OPPORTUNITY_ENGINE_CORTE_7_PLANO.md).
- Sem acesso a banco pessoal/.env/rede externa; nenhum deploy ou Corte7 implementado.

### Opportunity Engine - corte 6: implementacao (09/10/2026)

- Uma tabela append-only e referencia nullable/FK no assessment; ciclo humano
  independente human-process-v1/schema1, sem regravar v1/v2/v3 tecnicos.
- Quatro servicos escolhidos pelo operador; salvar/avaliar separados, qualificacao,
  eventos e abordagem existentes reutilizados. Nenhuma inferencia por segmento.
- Atualidade isolada por origem/raiz/revisao; lotes/cobertura somente tecnicos.
- UUID/hash, recibos e barreira de admissao na mesma tabela; sem fila/reenvio,
  storage somente IDs e sem cancelamento ficticio de registro persistido.
- Migracao/backup/restore/FKs e benchmarks em SQLite artificial em arquivo.
- Checks:765 Pytest,228 Vitest, Ruff/format/Mypy, ESLint/TypeScript/contratos/build;
  44 E2E por modo legado/react, desktop/mobile; capturas e limites documentados.
- [Relatorio do corte](docs/OPPORTUNITY_ENGINE_CORTE_6.md).
- Corte7 nao iniciado; sem deploy ou acesso ao banco pessoal.

### Opportunity Engine - corte 6: investigacao e plano (08/10/2026)

- Corte5 formalmente aprovado. Plano de evidencias humanas por necessidade,
  independente de notas/status/contexto tecnico, sem inferencia pelo segmento.
- Proposta: uma tabela append-only e coluna nullable no assessment; versao humana
  separada, quatro servicos selecionados explicitamente, avaliacao local individual.
- Contextos e consultas devem isolar tecnico/raiz do relato; v1/v2/v3 e lotes
  permanecem preservados. Sem implementacao, migracao real ou servico externo.
- Investigacao:149 testes existentes history/discovery/mobile aprovados em bases
  descartaveis. Novos testes, benchmarks e E2E somente propostos neste plano.
- [Plano para aprovacao](docs/OPPORTUNITY_ENGINE_CORTE_6_PLANO.md).

### Opportunity Engine - corte 5: implementacao e validacao (08/10/2026)

- Plano aprovado pelo usuario. Implementada somente manutencao_tecnica_web/
  revisao_viewport_mobile, gate false/HTTP200/nivel8/contexto seguro, confianca
  limitada; WAF/HTML/URL final desconhecidos, sem diagnostico de responsividade.
- Snapshots3/opportunities-v3, booleanos estritos/hash SQL/Python; v1/v2 historicos
  preservados, reavaliacao explicita, sem heranca humana. Recibos v2 intactos.
- Individual/lote/cobertura/catalogo/abordagem/React reutilizados; oito tipos,
  terceira familia/filtros e estados legiveis. Sem novas tabelas/parser/coleta.
- Checks aprovados: Ruff/format, Mypy, ESLint, TypeScript, types:check, build,
  722 Pytest,210 Vitest;42 E2E por modo legado/react (84 desktop/mobile).
  Bench mobile100 ~386ms,
  cobertura10k ~643ms/quatro SELECTs, sem indice/journal novo, nao SLA.
- [Implementacao, evidencias e riscos](docs/OPPORTUNITY_ENGINE_CORTE_5.md).

Registro historico da investigacao anterior a implementacao:

- Corte4 formalmente aprovado. Inventario/matriz de oito familias candidatas,
  fatos versus hipoteses e requisitos minimos de coleta documentados.
- Recomendacao para aprovacao: manutencao tecnica web com um tipo de revisao
  do sinal viewport mobile registrado; sem afirmar falta de responsividade.
- Dados atuais nao comprovam necessidades de sistemas/automacoes/integracoes.
  Proposta futura de levantamento humano, sem inferir por segmento ou contatos.
- Schema3/opportunities-v3 propostos, sem nova tabela ou coleta; preservar v1/v2
  e historicos, hash incluindo viewport, SQL/contexto/cache consistentes.
- 62 testes existentes focalizados aprovados e exemplos artificiais do parser;
  nenhum detector novo, teste de mercado, deploy ou banco real.
- [Plano para aprovacao](docs/OPPORTUNITY_ENGINE_CORTE_5_PLANO.md).

### Opportunity Engine - corte 4: avaliacao local em lote (08/10/2026)

- Plano final aprovado. Selecao explicita de ate100 IDs unicos, previa com hash,
  consentimento, blocklist revalidada por item e detectores locais existentes.
- POST202 pelo TaskManager existente, reserva operacional compartilhada e duas
  tabelas aditivas de recibos; assessment/item atomicamente persistidos.
- UUID/intencao idempotente, resolucao explicita impede POST tardio, GET read-only;
  restart preserva commits e interrompe pendentes, sem retomada automatica.
- Cobertura por lead atual/nunca/obsoleta/incompativel; bloqueio ortogonal e
  sem tipo detectado nao significa ausencia de oportunidade comercial.
- React: selecao entre paginas, previa, recibo paginado em Operacoes, contexto
  na URL e invalidacao apenas de assessments/oportunidades afetados.
- Checks aprovados: Ruff/format, Mypy, ESLint, TypeScript, types:check, build,
  662 Pytest,206 Vitest e40 E2E por entrada legado/react (80 desktop/mobile).
- SQLite descartavel em arquivo:100 itens ~1,06s; cobertura10k ~0,91s/quatro
  SELECTs, sem novo indice ou journal mode. Amostras locais, nao SLA.
- Nenhuma base pessoal, dotenv, rede externa real, abordagem automatica, scoring,
  familia nova ou Corte5 nesse corte. Corte4 formalmente aprovado pelo usuario.
- [Plano aprovado](docs/OPPORTUNITY_ENGINE_CORTE_4_PLANO.md).
- [Implementacao, evidencias e limites](docs/OPPORTUNITY_ENGINE_CORTE_4.md).

### Opportunity Engine - corte 3: implementacao (08/10/2026)

- Segunda familia: destino digital cadastrado, sem presumir ausencia de site,
  deficiencia, gratuidade de hospedagem ou necessidade comercial comprovada.
- Reconhecimento por URL/host seguro e listas existentes; presenca/score e
  classificador legado preservados. Subtipos e casos inconclusivos explicitados.
- Snapshots schema 1 preservados; schema 2/versionamento novo implementados, sem
  heranca de confirmacoes e sem reavaliacao automatica em GET.
- Catalogo REST/React por familia/tipo/servico/qualificacao, paginacao SQL,
  contagens reais, estado tecnico e retorno contextual ao detalhe.
- Plano e seis subtipos aprovados. Schema 2/opportunities-v2, v1 historico,
  sem reescrita/heranca; qualificador append-only e idempotencia preservados.
- Catalogo SQL com totais/pagina na mesma leitura e projecao humana equivalente;
  funcoes puras de hashes/contexto, sem detector ou escrita em GET.
- React /app/oportunidades, filtros/retorno/login/refresh, draft e WhatsApp manual;
  abordagem canonica por tipo e blocklist autoritativa, gerador legado intacto.
- Sem lote, fila, scheduler, exportacao por servico, score novo ou deploy.
- Checks aprovados: Ruff/format, Mypy, 632 Pytest, ESLint, TypeScript,
  types:check, 196 Vitest, build e 38 E2E por entrada legado/react (76 total,
  desktop/mobile). Medicao local: aproximadamente 159 ms para 1000 oportunidades;
  sem novos indices, schema ou teste de performance em producao.
- Corte 3 formalmente aprovado; Corte 4 entregue no registro acima.
- [Plano aprovado](docs/OPPORTUNITY_ENGINE_CORTE_3_PLANO.md).
- [Implementacao, evidencias e limites](docs/OPPORTUNITY_ENGINE_CORTE_3.md).

### Opportunity Engine - corte 2 (08/10/2026)

- Plano final e cinco decisoes aprovados pelo usuario, conforme CLAUDE.
- Duas tabelas aditivas, tres decisoes e seis eventos declarados manualmente,
  historico append-only, correcao/anulacao e UUID idempotente por acao.
- Qualificacao por oportunidade/assessment, obsolescencia explicita, CRM e score
  independentes. Nenhuma coleta, familia nova, dashboard ou automacao.
- Autoria/timestamps do backend, GET read-only, Origin, paginacao independente,
  reserva SQLite, reconciliacao da UUID e sessionStorage so com identificadores.
- Checks aprovados: Ruff/format, Mypy, 573 Pytest, ESLint, TypeScript,
  types:check, 184 Vitest, build e 36 E2E por entrada legado/react (72 total,
  desktop/mobile). Schema aditivo/rollback somente em banco artificial.
- [Plano aprovado](docs/OPPORTUNITY_ENGINE_CORTE_2_PLANO.md).
- [Implementacao, testes e limitacoes](docs/OPPORTUNITY_ENGINE_CORTE_2.md).

### Opportunity Engine - corte 1 (08/10/2026)

- Unico detector: HTTP 404, URL valida, enriquecimento e presenca coerentes;
  fato historico/inferencia/limitacoes, sem afirmar indisponibilidade atual.
- Avaliacoes versionadas/deduplicadas e oportunidades em duas tabelas aditivas;
  GET read-only, POST confirmado, reserva SQLite e cache comercial isolado.
- Upsert preserva CRM/score/enriquecimento; URL diferente invalida sinais e
  diagnostico produzido para URL anterior nao e salvo como atual.
- Abordagem deterministica validada em todos os textos, blocklist autoritativa,
  draft local/WhatsApp manual e sincronizacao no detalhe React.
- Bancos descartaveis; nenhum dado pessoal, coleta externa ou deploy publico.
- Checks Python/frontend verdes: 543 Pytest, 160 Vitest, 34 E2E por modo
  legado/react (desktop/mobile), contratos/build e ensaio de schema descartavel.
- [Implementacao, testes, retencao e limites](docs/OPPORTUNITY_ENGINE_CORTE_1.md).

### Fase 2 - proposta do Opportunity Engine (08/10/2026)

- Encerramento funcional React formalmente aprovado; criterios de producao
  continuam separados, sem deploy publico.
- Investigacao estatica: dados/evidencias existentes, score heuristico,
  ancoragem limitada e risco de reset de CRM/enriquecimento no upsert.
- Proposta proporcional: oportunidades/evidencias versionadas, qualificacao
  multidimensional separada e score atual preservado, sem cinco servicos novos.
- Primeiro corte recomendado: HTTP 404 registrado -> oportunidade potencial ->
  abordagem fundamentada -> contato manual/status/notas, sem coleta nova.
- Somente documentacao; nenhuma regra, schema, dado ou gerador modificado.
- [Arquitetura e plano para aprovacao](docs/OPPORTUNITY_ENGINE_ARQUITETURA.md).

### Encerramento da migracao funcional React (07/10/2026)

- GO funcional: Docker Linux real, UID 10001/0700, worker/replica unicos,
  persistencia em volumes, backup/restore/integridade, Nginx TLS 1.2/1.3,
  cookie/origem/auth e isolamento de backend efetivamente ensaiados.
- Flag MAPSCOUT_INTERFACE_PRINCIPAL=legado|react, default legado; /legado
  protegido; entrada React reversivel com bookmarks normalizados e sem next
  externo. Rollback React -> legado -> React preservou dump logico do banco.
- 510 Pytest, 144 Vitest, checks Python/frontend/build aprovados; 32 E2E locais
  por modo e seis E2E HTTPS por rodada React -> legado -> React aprovados.
- NO-GO producao: nenhum deploy publico/configuracao real alterado; host,
  certificado/DNS publico, firewall e backup externo ainda exigem aprovacao.
- Legado fisicamente preservado; nenhum Opportunity Engine/scoring novo.
  Proximo trabalho pode ser Opportunity Engine, mediante aprovacao separada.
- [Relatorio final e evidencias](docs/ENCERRAMENTO_MIGRACAO_REACT.md).

### Validacao real de infraestrutura e preparacao da virada (07/10/2026)

- Docker rechecado: daemon dockerDesktopLinuxEngine indisponivel. NO-GO para
  mudar `/`; build, worker/volume em runtime, TLS/Nginx e rollback reais pendentes.
- Checks reexecutados: Ruff/format, Mypy, 470 Pytest, ESLint, TypeScript,
  types:check, 144 Vitest, build e 30 E2E desktop/mobile aprovados.
- Compose validation/restore aprovado somente em config --quiet, com valores
  artificiais. Testes locais de proxy ASGI e backup SQLite nao provam deploy.
- Roteiro PowerShell descartavel com certificado de teste, env-file explicito,
  volumes novos, rede interna, restore em copia e preservacao de artefatos.
- Proposta de chave de entrada legado/react ainda nao implementada; rollback
  da entrada nao deve restaurar banco. Mudanca de schema exige corte separado.
- Nenhum codigo/rota/handler/template alterado neste corte.
- [Evidencias, comandos e plano de virada](docs/VALIDACAO_INFRA_E_VIRADA_REACT.md).

### Hardening e preparacao de infraestrutura (07/10/2026)

- Origem obrigatoria nas mutacoes HTML/REST; schemas atuais nos formularios,
  validacao antes da escrita, URLs externas seguras e erros HTMX sem HTML injetado.
- GET logout apenas confirma; POST protegido. Login compartilhado 10/min/IP,
  memoria limitada a 4096 IPs ativos, Retry-After e expiracao sem bloqueio duravel.
- Docker com locks, ferramentas/imagens versionadas, UID 10001, um worker,
  SQLite absoluto, volumes e backend sem porta publicada. Proxy HTTPS com trust
  de IP especifico, secrets externos e overrides isolados de validacao/restore.
- Backup pela API SQLite com integridade, destino novo exclusivo e restore
  offline confirmado; banco pessoal nao acessado. Rollback ensaiado em copia e
  requisito futuro, nao uma garantia de reversibilidade do startup atual.
- Checks Python/frontend aprovados: 470 Pytest, 144 Vitest, 30 E2E desktop/mobile;
  Compose validado sintaticamente. Daemon Docker indisponivel: build/container,
  permissoes/volume/TLS e rollback de imagem continuam pendentes.
- `/` continua legado; nenhum handler/template removido ou novo fluxo comercial.
  Troca da entrada principal depende de validacao real da infra e aprovacao separada.
- [Relatorio e procedimentos](docs/HARDENING_E_INFRAESTRUTURA.md).

### Conveniencias e inspecao de prontidao React (07/10/2026)

- Rascunho WhatsApp somente local; original/AiCache preservados, copia/link com
  ajuste humano e aviso de nao ancoragem. Troca de contexto/refresh descarta edicao.
- Seis categorias/sete cidades dos presets existentes em Operacoes, sem inicio
  automatico; coordenadas backend, entrada livre/centro manual preservados.
- Demais conveniencias dispensadas pelo usuario, sem bloqueio funcional artificial.
- SQLite temporario reaberto preserva dados/quota; build servido pelo FastAPI
  em E2E isolado. Docker daemon indisponivel: deploy/proxy/container nao certificados.
- Inspecao identifica superficie HTML menos protegida, requisito de worker unico/
  volume persistente/HTTPS e plano reversivel para futura entrada React.
- `/` e handlers/templates intactos. Nenhuma virada, remocao ou Opportunity Engine.
- Ruff/format/Mypy, 382 Pytest, 144 Vitest, lint/TypeScript/contratos/build e
  26 E2E desktop/mobile; sem chamadas externas reais ou banco pessoal.
- [Entrega, prontidao, bloqueadores e plano de compatibilidade/rollback](docs/PRONTIDAO_REACT_E_CONVENIENCIAS.md).

### Configuracoes e automacoes existentes no React (07/10/2026)

- GETs `/api/v1/configuracoes` e `/api/v1/automacoes` read-only, sem inicializacao,
  secrets, escrita ou rede; `/app/configuracoes` com valores/origens e duas rotinas.
- POST manual sincrono confirmado e ligado ao processo observado; estados
  concluido/parcial/ignorado por conflito/falhou, UUID/timestamps autoritativos.
- Scheduler e manual reutilizam reserva do TaskManager; falhas individuais
  explicitadas, reserva liberada apos erro/cancelamento, legado tambem corrigido.
- Sem retry/optimistic, resposta perdida exige verificar; caches comerciais
  sincronizam somente por revisoes de dados persistidos. Sem refresh Google real.
- Ambiente/codigo e memoria existentes, sem edicao/toggles/frequencia/fila/
  persistencia nova; protecao por processo, sem garantia distribuida ou pos-restart.
- Inventario classificado de presets/modais/rotas/atalhos/comportamentos legados;
  nenhuma auditoria final, retirada de handlers ou capacidade comercial iniciada.
- Ruff/format/Mypy, 380 Pytest, 138 Vitest, lint/TypeScript/contratos/build
  e 24 E2E desktop/mobile aprovados; ambiente isolado sem rede externa real.
- [Implementacao, paridade, validacao e inventario](docs/FRONTEND_CONFIGURACOES_AUTOMACOES.md).

### Kanban existente no React (07/10/2026)

- GET `/api/v1/kanban` read-only, seis status do enum existente, selecao unica
  compartilhada, totais reais e paginas independentes (25 padrao, 100 maximo).
- `/app/kanban`: cards compactos, status explicito via controle/PATCH existentes,
  desktop horizontal e mobile empilhado com acesso direto a cada coluna.
- URL preserva filtros/ordenacao/paginas no detalhe/retorno/refresh/login;
  backend reconcilia ultima pagina esvaziada, sem atualizacao otimista.
- Status historicos fora do enum aparecem em secao paginada de inconsistencias;
  sem diagnostico saudavel inventado para site ainda nao analisado, zero preservado.
- Cache integrado a lista/detalhe/dashboard, blocklist e revisoes de Operacoes.
- Legado intacto; sem novas etapas, drag-and-drop, scoring, CRM ou automacoes.
- Ruff/format/Mypy, 364 Pytest, 121 Vitest, contratos/lint/TypeScript/build
  e 20 E2E desktop/mobile aprovados; banco isolado e nenhuma rede externa real.
- [Contrato, paridade, testes e limites de volume](docs/FRONTEND_KANBAN.md).

### Operações existentes no React (07/10/2026)

- `/app/operacoes`: início de varredura/enriquecimento, polling, quota, histórico
  persistido de varreduras e cancelamento cooperativo somente de varredura.
- Identidade/timestamps/estado residual e erros sanitizados no TaskManager;
  refresh/login recuperam memória viva, restart não simula execução de registro antigo.
- Auditoria/reserva atômica por tentativa HTTP (páginas/retries/falhas), teto
  preservado, retomada de subdivisões e exclusão manual × monitor no processo.
- Sincronização incremental dos dados afetados, sem invalidar notas; enriquecimento
  preserva status concorrente e aguarda requests irmãs em caso de falha.
- Ruff/format/Mypy, 349 Pytest, 105 Vitest, contratos/lint/TypeScript/build e
  16 E2E desktop/mobile; sem chamadas Places reais. Deploy/Docker não validados.
- Sem fila/histórico novo/retomada automática/automação nova. Próximo corte não iniciado.
- [Implementação, paridade, quota e limitações](docs/FRONTEND_OPERACOES.md).

### Abordagem e exportação existentes no React (06/10/2026)

- GET/POST de abordagem separados; cache versionado com e-mail/redes e
  revalidação de ancoragem também em cache hit. GETs legados deixam de gerar.
- Prévia com filtros compartilhados, contagens e todos os resultados; geração
  faltante exige checkbox explícita e teto validado no backend.
- CSV/JSON em resposta isolada, blocklist antes da geração, score zero preservado
  e neutralização de fórmulas CSV. WhatsApp manual, sem envio/mudança de status.
- Ruff/format/Mypy, 320 Pytest, 84 Vitest, lint/TypeScript/types:check/build e
  14 E2E reais desktop/mobile aprovados; capturas revisadas. Docker não validado.
- Nenhuma nova capacidade comercial. Próximo corte não iniciado, aguardando aprovação.
- [Implementação, paridade e riscos](docs/FRONTEND_EXPORTACAO_ABORDAGEM.md).

### Automação com APScheduler e Background Jobs Web (02/09/2026)

`make check` verde, 149 testes (12 novos testes unitários e de integração).
Comando novo / rotinas automatizadas no painel web.

- **Disparo de Varredura e Enriquecimento pelo Painel Web:**
  - `TaskManager` assíncrono executa coletas e diagnósticos sem bloquear o servidor.
  - Barra de progresso ao vivo via HTMX (`hx-trigger="every 1s"`) com percentual,
    itens processados, indicador pulsante e botão de cancelamento cooperativo.
  - Modal moderno de **Nova Varredura** com presets de categorias (dentista, estética, etc.)
    e cidades (Campinas, São Paulo, Rio, etc.) que preenchem latitude/longitude com 1 clique.
  - Parse de formulário via `urllib.parse.parse_qs` nativo, mantendo a stack fixa sem
    necessidade de pacotes externos (`python-multipart`).
- **Agendador de Tarefas Periódicas (APScheduler):**
  - Instância de `AsyncIOScheduler` integrada ao ciclo de vida (`lifespan`) do FastAPI.
  - **Rotina de Conformidade Google (Regra 118 do CLAUDE.md):** varre periodicamente
    places checados há mais de 60 dias (`checado_em > 60d`) para renovação cadastral
    respeitando o teto de chamadas diárias.
  - **Monitor de Sites Caídos (Nível 2):** re-testa periodicamente sites com erro de
    conexão/HTTP para verificar se voltaram ao ar ou continuam offline.
  - Modal de automações com histórico de execuções e botão para disparo manual sob demanda.

### Bloco E — Painel Web HTMX e Mini-CRM de Prospecção (02/09/2026)

`make check` verde, 137 testes (4 novos testes de integração web com TestClient).
Comando novo para desenvolvimento: `make api` (roda uvicorn em dev).

- **Interface orientada à produtividade comercial (Espelho do Mapaleads):**
  - **Filtros instantâneos sem recarregar a página (HTMX):** busca por texto,
    filtro por cidade, nível de presença digital (0 a 9), status de funil e score mínimo.
  - **Cards de Métricas:** contagem de total de empresas, oportunidades de ouro (sem site),
    sites fracos/fora do ar e leads em processo de prospecção.
  - **Auditoria detalhada no Modal:** diagnóstico técnico do site (SSL, viewport mobile,
    ano de copyright, e-mails, redes sociais), cópia de rascunho com 1 clique e botão
    de abrir conversa direto no WhatsApp Web.
  - **Mini-CRM integrado:** dropdown na tabela para atualizar o status do lead
    (`novo` → `contatado` → `em_conversa` → `proposta` → `fechado` → `perdido`)
    atualizando o banco de dados de forma assíncrona.
  - **Opt-out LGPD no painel:** botão para adicionar lead à `blocklist` com 1 clique.
  - **Design System Vanilla CSS:** tema escuro moderno, glassmorphism e badges semânticos
    com zero frameworks pesados ou complexos de frontend.

### Bloco D — Qualificação, Scoring e Camada de IA (02/09/2026)

`make check` verde, 133 testes. Comando novo: `mapscout exportar`.

- **Score determinístico transparente:**
  $\text{score} = \text{base\_presenca} \times \text{saude\_negocio} \times \text{ticket\_categoria}$.
  Empresas com muitas avaliações (50+) e nota alta (4.5+) têm faturamento ativo e zelo
  pela marca, recebendo multiplicador de até 1.48x; categorias com ticket elevado
  (clínicas, odonto, advocacia) recebem até 1.30x.
- **Camada de IA ancorada:**
  Schema Pydantic `AbordagemLead` com gancho comercial, justificativa, pitch de WhatsApp
  e proposta de e-mail consultivo. Validador `validar_ancoragem` rejeita alucinações de campos
  ausentes no banco. Cache SQLite via hash SHA-256 (`AiCache`) para reutilizar abordagens
  sem gastar tokens ou recomputar.
- **Exportação comercial acionável:**
  CSV (compatível com Excel) e JSON com coluna `Link_WhatsApp_Direto` (`wa.me/55...&text=...`).
  Ao abrir a planilha, um clique no link abre o WhatsApp com a mensagem personalizada
  já preenchida. Respeito estrito à `blocklist` de opt-out (regra LGPD).

### Bloco C — Enriquecimento e diagnóstico de presença digital (02/09/2026)

`make check` verde, 122 testes (20 novos testes com zero acesso à rede via `respx`).
Comando novo: `mapscout enriquecer`.

- **Classificação estrita em 10 níveis (0 a 9):**
  - Níveis 0, 1, 3, 5, 6 e 7 são resolvidos sem requisição de rede (`classificar_por_url`),
    poupando banda e tempo.
  - Níveis 2, 4, 8 e 9 são resolvidos após crawler HTTP assíncrono (`classificar_site_proprio`).
- **Evidência textual orientada à abordagem de vendas:**
  Em vez de códigos internos, o campo `presence_evidence` armazena frases prontas
  que o profissional pode enviar ao lead (ex: *"O link do site no perfil do Google
  está fora do ar (erro HTTP 404)"*, *"Utiliza perfil em rede social ou agregador no
  lugar de site próprio"*, *"Site próprio com problemas técnicos: não é adaptado para
  visualização em celulares (sem viewport mobile)"*).
- **Parser de alta velocidade com `selectolax`:**
  Extração de meta viewport, detecção de CMS/tecnologias (WordPress, Wix, WooCommerce,
  Shopify), links de WhatsApp direto (`wa.me`, `api.whatsapp.com`), perfis sociais
  (Instagram, Facebook) e e-mails com exclusão de assets estáticos e placeholders.
- **Detecção de domínio estacionado / página vazia:**
  Páginas com termos de domínio à venda ou com menos de 20 caracteres de texto visível
  são classificadas como Nível 4 (alta oportunidade: empresa comprou domínio mas não
  tem site).
- **Processamento paralelo respeitoso:**
  `enriquecer_lote` usa `asyncio.Semaphore` para manter concorrência controlada (padrão 5),
  evitando sobrecarregar conexões locais.
- **Campos adicionados a `Place`:**
  `presence_level`, `presence_evidence`, `website_status_code`, `has_ssl`,
  `has_mobile_viewport`, `copyright_year`, `emails`, `instagram_url`, `facebook_url`,
  `whatsapp_url`, `tech_detected`, `enriquecido_em`, `score`, `status_lead`.
  Adicionados via `db/migrations.py` de forma idempotente sem recriar o banco.

### Bloco B, Parte 2 — normalização, dedupe e blocklist (26/08/2026)

`make check` verde, 102 testes. Comando novo: `mapscout relatorio`.

- **0800 é tratado como `especial` e excluído da fusão por telefone.** O fixture
  tem `"0800 160 5555"` (Uniodonto): pela regra "11 dígitos = móvel" viraria celular,
  e como um 0800 é compartilhado entre unidades, fundiria filiais distintas. Também
  entram 0300, 0500, 4003, 4004 e 4020.
- **`wixsite.com` obrigou a lista de domínios compartilhados.** `tldextract` devolve
  `wixsite.com` como domínio registrável de `redesags.wixsite.com` — dois dentistas
  diferentes no Wix colidiriam. `dominios.py` reúne social, construtor grátis e
  marketplace (as listas do CLAUDE.md), e a regra "mesmo domínio funde" os ignora.
  O mesmo vale para dois perfis distintos na Doctoralia.
- **A guarda de filial roda antes de domínio e telefone.** O CLAUDE.md lista "mesmo
  nome, cidades diferentes" por último, mas uma rede compartilha site e 0800 entre
  unidades — avaliar a guarda depois deixaria a fusão acontecer antes. Há teste
  específico para isso (`test_filiais_com_o_mesmo_site_ainda_assim_nao_fundem`).
- **Similaridade por `difflib.SequenceMatcher`**, da stdlib, sem dependência nova.
  Nome ≥ 0.88; endereço por CEP igual quando houver, senão texto ≥ 0.85.
- **`Decisao` é dataclass com ação, confiança e motivo** — nunca booleano. O motivo é
  frase legível ("mesmo domínio próprio (oralclincampinas.com.br)"), no mesmo espírito
  da regra de evidência do CLAUDE.md.
- **`tldextract` configurado com `suffix_list_urls=()`**, usando só o snapshot
  embutido. Sem isso ele tentaria baixar a Public Suffix List e violaria a regra 1.
- **Blocklist consultada por place_id, domínio próprio e telefone normalizado.**
  Domínio compartilhado não bloqueia: banir um perfil da Doctoralia não pode banir
  todos os outros.
- **Dedupe em lote por chaves de bloqueio**, não O(n²): índice por domínio próprio e
  por telefone+cidade. Só a marcação para revisão compara par a par, e apenas dentro
  do mesmo CEP.

### Bloco B, Parte 1 — grid adaptativo e retomada (26/08/2026)

`make check` verde, 40 testes, nenhum acesso à rede. Comando novo: `mapscout varrer`.

- **Geometria reconciliada.** O prompt pedia célula com "raio = metade da diagonal
  para garantir sobreposição"; o CLAUDE.md exige `rectangle` e diz que as células
  encaixam sem sobreposição. A célula é um quadrado e é isso que vai na requisição —
  quadrados adjacentes ladrilham sem buraco por construção. `raio_m` continua
  existindo como propriedade derivada, usada para recortar o círculo de varredura e
  para o piso de 300 m na subdivisão. Nada consulta por círculo.
- **Freio de custo (regra 6).** `config.teto_chamadas_dia()` (padrão 500,
  sobrescrevível por `MAPSCOUT_TETO_CHAMADAS_DIA`). O runner consulta
  `chamadas_hoje()` antes de cada célula e encerra o job em `paused_quota` — sexto
  estado, além dos cinco do enunciado. Rate limit em `MAPSCOUT_RATE_LIMIT_RPS`.
- **Retomada por transação-por-célula.** `GridLog` tem PK composta
  `(celula, categoria)` e é gravado na mesma transação dos places e das `api_calls`.
  Ou a célula inteira ficou registrada, ou nada ficou — não existe estado
  intermediário em que se pagou sem registrar.
- **`Celula.id` determinístico** a partir dos limites arredondados em 6 casas. É o
  que permite reconhecer a mesma célula entre processos diferentes.
- **SIGINT cooperativo.** `loop.add_signal_handler` não existe no Windows. A CLI
  instala `signal.signal` setando um `threading.Event`, checado **entre** células.
  A célula em curso termina e é gravada antes de sair. Se o Ctrl+C cair no meio de
  um `await`, o `KeyboardInterrupt` é capturado antes de qualquer gravação — a
  célula não foi cobrada e volta na retomada.
- **`db/migrations.garantir_colunas()`.** `create_all` não adiciona coluna a tabela
  existente. Migração idempotente por `PRAGMA table_info` + `ALTER TABLE ADD COLUMN`,
  chamada por `preparar_banco()`. Foi o que permitiu adicionar `Place.cidade` sem
  mandar apagar o banco.
- **O teste de aceite foi verificado por mutação:** desligando o
  `celula_ja_executada`, ele reprova. A falha vem da constraint UNIQUE do `GridLog`,
  que funciona como segunda linha de defesa — gravar duas vezes a mesma célula é
  estruturalmente impossível, não só improvável.

### Validação inicial da API (26/08/2026)

- **`locationRestriction` no `searchText` aceita apenas `rectangle`** (`low`/`high`).
  `circle` retorna 400 "Unknown name circle". `circle` só é válido em
  `locationBias`. Consequência: o grid do Bloco B gera retângulos, não círculos.
  Isso é melhor para o nosso caso — retângulo restringe de verdade e as células
  encaixam sem sobreposição.
- **Fixture real** capturado em `tests/fixtures/places_searchtext.json`:
  20 dentistas em Campinas centro, com `nextPageToken` presente.
- **Amostra confirmou a tese:** 10 dos 20 registros são oportunidade real —
  5 sem site nenhum e 5 com "site" que o filtro binário deixaria passar
  (Doctoralia, mechameaqui, wixsite.com, lovable.app, Instagram).

### Escala de presença digital renumerada (26/08/2026)

A tabela original não era monotônica: nível 4 tinha score 90 e nível 3 tinha 85,
contradizendo a regra "nível menor = oportunidade maior". Renumerada de 0 a 9 em
ordem decrescente de oportunidade. Categoria nova incluída: **subdomínio gratuito
de construtor de site** (nível 6, score 80) — a pessoa tem site, mas sem domínio
próprio, sem SEO, sem e-mail profissional e sem controle. Apareceu duas vezes
numa amostra de 20, com wixsite.com e lovable.app.

### Ambiente (26/08/2026)

- Windows, PowerShell e Git Bash.
- `.gitattributes` com `* text=auto eol=lf` para evitar diff fantasma de CRLF.
- `make` instalado via winget; exige reiniciar o terminal para entrar no PATH.

---

## Backlog / ideias não priorizadas

### Opt-out/blocklist existente no React (06/10/2026)

- GET/POST `/api/v1/leads/{place_id}/block` com confirmacao estrita, sessao/origem,
  identificadores calculados no backend e reutilizacao do repositorio existente.
- Place ID, telefone E.164 e dominio registravel; plataformas compartilhadas
  excluidas da correspondencia por dominio. Exportacao respeita todos os matches.
- Dialogo de confirmacao, estados de falha/pending/sucesso, indicacao nas listas
  e detalhe; contexto preservado. Sem optimistic/retry automatico ou desbloqueio.
- Revalidacao seletiva de listas/detalhes/bloqueios, inclusive matches indiretos;
  contagens, coleta/dedupe, notas e regras comerciais existentes preservadas.
- Validacao: Ruff/format/mypy, 270 Python, 56 Vitest, lint/TypeScript/contratos/build
  e 12 E2E desktop/mobile, incluindo exportador real com saida temporaria.
- Legado mantido. Nenhuma expansao comercial ou nova regra de compliance.
- Proximo corte recomendado: interface da exportacao existente, somente apos
  aprovacao e investigacao dos efeitos atuais de abordagem/cache.
- [Relatorio de blocklist](docs/FRONTEND_BLOCKLIST.md).

### Notas existentes no detalhe React (06/10/2026)

- GET/POST `/api/v1/leads/{place_id}/notas`, contratos tipados, autoria pela sessão,
  timestamp do backend, texto estrito/vazio/limite/extra e lead inexistente validados.
- Histórico/formulário no detalhe, HTML como texto escapado, UTC, feedback/retry,
  sem edição/exclusão ou evento/tarefa/follow-up. Legado preservado.
- Cache exclusivo de notas: resposta confirmada por ID, cancelamento/reconsulta,
  sem optimistic update/reload. Retry automático de POST desativado; falha ambígua
  exige verificar histórico antes de reenviar. Filtros/rota/contexto preservados.
- Validação: Ruff/format/mypy, 248 Python, 40 Vitest, lint/TypeScript/contratos/build,
  10 E2E desktop/mobile; XSS e autoria falsificada verificados no navegador.
- Opt-out/blocklist aprovado e entregue no corte acima.
  Refresh Google real e demais capacidades comerciais não alterados.
- [Relatório de notas](docs/FRONTEND_NOTAS.md).

### Primeira mutação React: status existente (06/10/2026)

- PATCH `/api/v1/leads/{place_id}/status`, enum dos seis valores atuais,
  autenticação/origem, DTO de detalhe após commit pelo repositório existente.
- Controle reutilizável no detalhe, confirmação pelo backend, feedback/retry e
  nenhuma atualização otimista. Opções do controle/filtro geradas do OpenAPI.
- Detalhe atualizado pelo DTO; listas ativas/inativas e dashboard reconsultados;
  leitura antiga cancelada, 401 expira sessão, resposta tardia após logout ignorada.
- Filtros/contexto preservados; lead que mudou de status sai do filtro anterior.
- Validação: Ruff/format/mypy, 226 testes Python, 28 Vitest, contratos/lint/
  TypeScript/build e 8 E2E desktop/mobile; capturas revisadas.
- Legado preservado. Notas existentes aprovadas e entregues no corte acima.
  Nenhuma expansão de CRM ou outra mutação. Refresh Google real segue pendente.
- [Relatório de status](docs/FRONTEND_STATUS.md).

### Detalhe/auditoria read-only React (06/10/2026)

- GET `/api/v1/leads/{place_id}` com Pydantic/OpenAPI, dados persistidos e
  score efetivo compartilhado com lista/modal; GET sem escrita ou geração/cache.
- Página `/app/leads/:id`, contatos/evidências/sinais/metadados existentes,
  estados de consulta, links seguros e contexto completo da lista na URL.
- Refresh/acesso direto e retorno mantendo filtros/ordenação/página/limite.
- Validação: Ruff/format/mypy, 210 testes Python, 17 Vitest, contratos/build/lint/
  TypeScript e 4 E2E desktop/mobile; capturas revisadas.
- Legado preservado. Modal antigo pode gerar/gravar abordagem ao abrir;
  proposta de ação POST explícita registrada, não implementada.
- Status existente e invalidação de cache aprovados e entregues no corte acima.
  Refresh Google real segue pendente.
- [Relatório de detalhe read-only](docs/FRONTEND_DETALHE_READ_ONLY.md).

### Fundação React/Vite e primeiro corte (06/10/2026)

- React/TypeScript/Tailwind em `/app`, painel Jinja preservado em `/`.
- API `/api/v1`: login, sessão, logout, dashboard e lista paginada somente leitura.
- Consultas HTML/JSON e política de cookie compartilhadas; contratos Pydantic
  geram tipos TypeScript pelo OpenAPI, com verificação de divergência.
- Filtros/ordenação/página na URL, cache TanStack, estados de consulta e layout responsivo.
- Validação: Ruff/mypy, 203 testes Python, 10 frontend, build/lint/typecheck e
  2 fluxos Playwright desktop/mobile. Dockerfile adaptado, imagem ainda não validada.
- Refresh Google real segue pendente. Nenhum P1, mutação comercial ou CRM novo.
- Detalhe/auditoria somente leitura aprovado e entregue no corte acima.
- [Relatório da entrega](docs/FRONTEND_PRIMEIRO_CORTE.md).

### P0 validado e decisão de frontend (06/10/2026)

- Corrigidos contratos HTMX de status/filtros/modais, score NULL e paginação,
  fechamento HTML, JavaScript do modal, escape de notas e rota de bloqueio.
- Autenticação exige `MAPSCOUT_USERS` e `MAPSCOUT_SECRET_KEY`; sem defaults públicos.
- A rotina Google preserva `checado_em` e sinaliza refresh pendente. Refresh real
  ainda não implementado; 60 dias é regra interna, não garantia de conformidade.
- Python 3.12 e dependências de `uv.lock`: Ruff, formatação, mypy e 182 testes
  aprovados pelos comandos equivalentes a `make check`.
- Recomendação futura: React/Vite/TypeScript/Tailwind, preservando FastAPI e o
  domínio, via contratos JSON e migração incremental. Nenhum P1/frontend novo iniciado.
- Relatório completo: [P0 e decisão de frontend](docs/P0_E_DECISAO_FRONTEND.md).

- Fonte complementar: Overpass API (OpenStreetMap), gratuita e sem restrição
  de armazenamento. Útil para cruzar e validar.
- Verificação antifalso-positivo: antes de abordar dizendo "vi que você não tem
  site", buscar o nome do negócio na web. Errar isso queima o contato.
- Registrar taxa de resposta por nível de presença e por categoria, para
  recalibrar os pesos do score com dado real em vez de palpite.
