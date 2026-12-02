# Correcao da abordagem geral e preparacao local — 30/11/2026

Escopo aprovado pelo usuario com fluxo do arquiteto. A aprovacao permite corrigir
e preparar; nao substitui requisitos faltantes para usar Google, dados reais ou
hospedagem publica. Sem Corte8, novas familias, scoring ou alteracoes de CRM.

## Defeito e correcao

No Chrome do operador, uma empresa artificial sem URL/avaliacoes recebia cache
"valido" contendo "otimas referencias" e afirmacao de ausencia de site proprio.
O gerador geral tinha afirmacoes fixas sobre reputacao, problemas atuais,
responsividade e efeitos comerciais. A ancoragem examinava somente algumas
expressoes na justificativa; nao validava o texto copiado completo.

Foram observadas 15 falhas de regressao antes da correcao. O gerador geral agora
usa uma unica funcao pura de texto conservador, distinguindo campo ausente,
URL segura registrada e URL inadequada. Nao atribui origem Google ao registro,
nao repete evidencia livre antiga como diagnostico e nao afirma reputacao,
necessidade ou resultados. Os quatro campos devem corresponder ao texto canonico;
alteracoes de cache em qualquer campo sao rejeitadas. O rascunho humano local
continua livre, explicitamente nao verificado e nao persistido.

O hash de entrada de AiCache mudou de2 para3. Isso nao altera schema de snapshots,
rules_version, assessments, quality-v1 ou cache proprio das oportunidades. GET
apenas sinaliza cache_invalido; POST explicito gera outra linha. Nenhum historico
foi apagado ou migrado. A mudanca invalida todos os caches gerais antigos: a
proxima exportacao pode exigir novo consentimento de geracao.

## Revisao e ajuste operacional necessario

- Banach: preparacao local, Compose, script e roteiro, com escopo de escrita separado.
- Gibbs: revisao em leitura de runtime, checks, Git e hospedagem.
- Peirce: revisao independente da correcao e preparacao; identificou a perda da
  reconciliacao de lotes quando lifespan fica off.
- Carver: ajuste focal de startup e dez testes, com falha anterior comprovada.
- Agente principal: causa, correcao, integracao, suites e ensaios Docker/Chrome.

MAPSCOUT_AUTOMACOES_AUTOMATICAS=desabilitadas permite lifespan operacional ligado
sem APScheduler automatico, preservando reconciliacao e shutdown. Padrao
habilitadas preserva comportamento anterior; valor invalido falha antes da engine.
Consulta/qualificacao mantem exigencia de lifespan off e allowlist existente.
O launcher da nova configuracao aceita apenas consulta/off ou desativado/on.

## Validacao efetivamente executada

- Ambiente Python externo ao checkout, CPython3.12.16 ja instalado. Restauradas
  dependencias EXATAS do uv.lock; tentativa offline nao encontrou todas as wheels,
  e os artefatos faltantes foram baixados do registry. Sem atualizar lock,
  alterar PATH, instalar Python ou reconstruir a .venv do repositorio.
- npm ci com package-lock existente; sem upgrades. Ambiente Docker permanece no
  CPython3.12.15 fixado no Dockerfile. .env nunca foi lido ou escrito.
- Ruff check/format e Mypy aprovados; Pytest completo:982 testes,1 warning de
  deprecacao Starlette/httpx,172,23s na rodada final. Sem instalar httpx2 ou
  alterar dependencias por causa do aviso.
- ESLint, TypeScript, types:check, Vitest268/24 arquivos e build aprovados.
- Playwright geral:46 React e46 legado, desktop/mobile, banco descartavel e
  provedores simulados. Os logs de falha individual simulada sao cenarios esperados.
- Playwright TLS real no Docker:6 React e6 legado, desktop/mobile, aprovados.
  Exportacao JSON baixada e lida pelos testes, total igual a previa elegivel e
  sem as afirmacoes indevidas. A fixture bloqueada foi excluida; o teste deixou
  de presumir31 exportados e passou a respeitar a contagem autoritativa.
- Rollback da entrada React -> legado -> React exercitado no ambiente artificial,
  sem restaurar banco. Estado final HTTPS11443 saudavel e / redirecionando /app.
- Docker build real criou mapscout:correction-20261130,
  sha256:babd446e6fdccd792f6d49901813a6a313ee384fb76e9d63b82d7f1a8fcf157a.
- Chrome do operador em localhost11443: cache anterior rejeitado, geracao local
  explicita, texto conservador exibido e recuperado apos refresh. Nenhum contato.
- SHA256 dos seis modulos alterados conferidos entre checkout e container ativo;
  correspondencia integral. Nao houve alteracao de uv.lock/package-lock.json.

Antes de trocar a imagem artificial existente foi feito backup consistente em
/backups/before-correction-20261130.sqlite, com integridade verificada. A imagem
anterior e o volume foram preservados. Override da imagem fica no diretorio
privado de evidencias, sem alterar o Compose operacional.

## Ensaio adicional da nova configuracao — somente artificial

Projeto exclusivo mapscout-real-local-981672544bc54d2cbaf12cf86e3ae1c6, porta TLS
loopback18877, subnet172.30.81.0/24, certificado de teste novo e autenticacao
ficticia exclusiva; chave Places ausente, quota0, sem dados de empresas reais.
Preflight passivo de porta/subnet antes de criar somente estes recursos.

- Init-db offline usando rede none, arquivo novo absoluto e schema existente.
- UID10001, diretorio700, SQLite600, um worker, backend sem porta publicada.
- TLS validado usando CA explicita, sem desabilitar validacao Node/HTTPS.
- API sem sessao401; login sem Origin ou origem alheia403; login valido200;
  cookie Secure/HttpOnly/SameSite=Lax; sessao/catalogo/React200; logout protegido.
- Consulta nega lista geral, exportacao e nota com403; nenhuma escrita por esses
  pedidos. As mutacoes permitidas seguem a allowlist preexistente.
- Fixture inserida offline pelos repositorios existentes:1 Place,1 nota,
  1 assessment e1 oportunidade artificiais. Reinicio preservou os registros.
- Backup e restore para NOVO destino com backend parado e confirmacao explicita;
  original/backup/restaurado passaram integrity_check e foreign_key_check e
  mantiveram as contagens. Restore nao substituiu banco existente.
- Uma tentativa inicial da fixture omitiu commit do Place antes da nota e falhou
  com FK; a transacao foi revertida e corrigida SOMENTE na fixture descartavel.
  Nao houve correcao de dominio nem relaxamento das FKs.
- Lote residual artificial admitido pelo repositorio, sem iniciar processamento;
  troca para desativado/on reconciliou como interrompido. Consulta HTTP autenticada
  confirmou scheduler parado e todas as rotinas sem registro/execucao.
- Retorno consulta/off restaurou as negacoes403 e autenticacao; os dois containers
  deste projeto foram parados. Volumes/certificados/evidencias foram preservados.

Isso valida o roteiro com fixtures neste host; nao certifica egress isolado,
seguranca de producao, coleta real, outras maquinas ou capacidade de escala.
O bridge operacional permite egress por projeto; nao e firewall deny-all.

## Bloqueadores e proximos passos

1. Definir fonte autorizada, campos, finalidade, retencao e permissoes de uso.
   A [politica oficial Places](https://developers.google.com/maps/documentation/places/web-service/policies)
   restringe armazenamento/cache e fornece excecoes limitadas. Refresh60dias nao
   comprova conformidade. Nao se concluiu admissibilidade juridica/contratual.
2. Operador configura credenciais proprias pelo ambiente privado, sem envia-las
   em chat/arquivo versionado; definir cidade/categoria, teto de chamadas/custo
   e criterio de parada antes da primeira coleta real. Quota0 continua inicial.
3. Render requer login para verificar branch, revisao, autoDeploy e configuracao
   efetiva. Nenhuma alteracao no painel foi feita. render.yaml nao prova o estado
   do servico. Nenhum push foi executado.
4. [Render Free](https://render.com/docs/free) perde SQLite local em reinicio,
   redeploy e spin-down; nao permite disco persistente. NO-GO para usar esta
   hospedagem com dados duraveis. Nao contratar plano nem migrar arquitetura
   automaticamente; decidir alternativa compativel com orcamento posteriormente.

GO para correcao/testes e preparacao artificial. Execucao real e producao ainda
dependem desses gates. Aprovacao funcional dos Cortes1–7, quality-v1, excecao de
ate5ms restrita aos tres filtros vazios e limitacao100mil permanecem inalteradas.
Nao foram produzidos novos benchmarks nem certificacao de concorrencia/producao.

Evidencias privadas: mapscout-correction-20261130, ao lado das evidencias
anteriores no diretorio de visualizacoes Codex do operador. Scripts de probe
contem exclusivamente valores artificiais; nao publicar chaves TLS, volumes,
cookies, traces ou arquivos de download.

Notion search retornou falha de infraestrutura nesta etapa. Este registro esta
no repositorio; nenhuma copia foi salva no Notion.
