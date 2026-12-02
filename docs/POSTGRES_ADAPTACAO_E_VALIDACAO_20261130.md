# PostgreSQL — adaptação e validação artificial

Data: 30/11/2026. Escopo aprovado: adaptar e provar persistência PostgreSQL
descartável, mantendo SQLite, FastAPI, React e regras dos Cortes 1–7. Não houve
push, criação de projeto Supabase, alteração de serviço Render ou uso de dados
reais. Não é validação de produção.

## Implementação

- Driver psycopg já constava do lock; nenhuma atualização de dependências.
- Catálogo PostgreSQL reutiliza BASE/projeção `quality-v1` e funções puras de
  fingerprint, snapshots/contexto e blocklist. Valores temporários por consulta
  são vinculados como JSON; não há cache persistido, extensão, tabela temporária
  ou detector em GET. Filtros/qualidade/contagens precedem LIMIT/OFFSET.
- Duas etapas no mesmo snapshot REPEATABLE READ. SQL preserva lower ASCII e
  ordenação binária do SQLite, inclusive nomes acentuados. Booleanos/null e
  timestamps conservam contratos. Hidratação das referências continua por página.
- Reserva de escrita usa `LOCK TABLE places IN SHARE ROW EXCLUSIVE MODE` antes
  do snapshot de leitura: serializa quota, UUID e cadeias append-only; rollback
  termina snapshot anterior somente se não há escritas pendentes. Um SELECT de
  advisory lock poderia fixar snapshot antigo durante a espera, por isso não foi
  adotado. Não representa coordenação distribuída do TaskManager.
- Cobertura reutiliza a resolução existente; PostgreSQL lê histórico técnico
  selecionado e escolhe assessment atual/latest pelas mesmas funções puras.
- Startup PostgreSQL somente valida schema em transação read-only. Bootstrap
  offline explícito exige banco/schema identificados e schema vazio do operador.
  O marcador técnico versionado não contém estado comercial. Modos restritos
  mantêm allowlist e verificam jobs residuais sem alterar tabelas.
- Conexões remotas exigem TLS `verify-full`. SQLite e seus mecanismos originais
  permanecem disponíveis. Não se executou transferência de banco pessoal.

Arquivos principais: `db/session.py`, `db/transactions.py`,
`db/postgres_discovery.py`, `db/opportunity_discovery.py`,
`db/opportunity_coverage.py`, `db/process_evidence.py`, `db/repo.py`,
`db/opportunities.py`, `web/pilot_policy.py`, `scripts/prepare_postgres.py`,
`scripts/preview_frontend.py`, cinco módulos `tests/test_postgres_*` e
[runbook operacional](../deploy/POSTGRES.md). Nenhum contrato REST ou componente
funcional React foi alterado por esta adaptação.

## Falhas encontradas e corrigidas

1. JSON/UDF SQLite, MIN/MAX escalares, parâmetros null sem tipo e timestamps
   retornados como datetime exigiam tradução PostgreSQL. A camada compartilha
   domínio e trata somente diferenças de persistência/apresentação de contrato.
2. Lower/collation Unicode poderiam mudar IDs/ordem entre bancos; tradução ASCII
   e collation C preservam comportamento existente, comprovado por comparação.
3. Reserva de escrita precisa ocorrer antes de fixar snapshot; concorrência
   real com leitura anterior, commit/rollback e UUID foi testada.
4. Dump/restore PostgreSQL reescreve casts de arrays literais em CHECK. A assinatura
   estrita inicial recusava schema restaurado equivalente. Normalização limitada
   dessa forma comprovada e assinatura de modelo estável corrigem a comparação;
   mudança de literal/coluna/constraint continua sendo divergência. Marcador v2;
   marcadores artificiais anteriores são recusados, nunca regravados no startup.
5. Preflight restrito passou a normalizar os três prefixos já aceitos pelo
   projeto (`postgres://`, `postgresql://`, `postgresql+psycopg://`), preservando
   todos os controles e evitando recusa indevida do alias abreviado.

## Banco e recuperação efetivamente testados

Fixture exclusiva `mapscout-pgproof-b0edae5a4a4f`, imagem PostgreSQL 16 Alpine
identificada localmente por SHA256 `57c72fd2a128e416c7fcc499958864df5301e940bca0a56f58fddf30ffc07777`.
Publicação somente 127.0.0.1:15437, volume/rede próprios, label de ownership.
Credenciais artificiais, schemas UUID removidos por suas próprias fixtures.
Demais projetos/volumes preservados.

Backup nativo custom-format e restore em destino artificial novo:
`mapscout_backup` → `mapscout_restore`, schema `mapscout_app_v2`. Cinco registros
originais (empresa, nota, assessment, oportunidade e revisão humana): igualdade
exata de todas as tabelas/modelos, IDs, autorias, datas e catálogo; ambos passaram
preflight read-only em processo separado. Arquivo preservado fora do repositório:
`mapscout-pgproof-b0edae5a4a4f/artificial-backup-v2.dump`.
Não é ensaio de recuperação Supabase remoto.

Usuário runtime artificial NOSUPERUSER/NOCREATEDB/NOCREATEROLE/NOINHERIT:
preflight, lock, SELECT, INSERT de nota via repositório/sequência e UPDATE de
status passaram. CREATE, DELETE e alteração do marcador negados com SQLSTATE
42501. Testes realizados após comparar o restore, portanto o destino recebeu
uma nota/status artificiais adicionais nessa prova de permissões.

Imagem candidata construída do código atual:
`mapscout:postgres-validation-20261130`, SHA256
`24631777872744803516ef52a6c4c475f2fa60fc9500d12821b404432d4da909`.
UID/GID 10001, filesystem read-only, capabilities removidas, worker único;
backend sem publicação de porta. Inicialização real em modo consulta com
`lifespan=off`, banco PostgreSQL e credencial runtime passou. React estático,
rotas diretas, autenticação, Origin e negação de operações passaram por HTTP
interno. Não há preview/seeds/endpoints de teste no processo dessa prova.

TLS PostgreSQL ativado somente na fixture própria, certificado artificial
curto gerado offline. Imagem candidata conectou com `verify-full`; consulta
`pg_stat_ssl` confirmou criptografia. CA ausente e hostname divergente no mesmo
servidor alcançável foram rejeitados. Isso não valida a CA/pooler do Supabase.

Proxy Nginx artificial adicional, sem modificar o proxy local anterior:
127.0.0.1:11444, backend sem host port e confiança somente no IP desse proxy.
HTTPS verificado com CA explícita (sem ignorar erros), rota SPA, login/sessão,
Secure/HttpOnly/SameSite=Lax, Origin ausente/incorreto, POST de nota proibido,
logout protegido204 e sessão posterior401 passaram. São probes HTTP/TLS reais,
não E2E de navegador nessa URL. O primeiro probe esperava erroneamente200 no
logout; foi corrigido para o contrato existente204, sem mudança de aplicação.
Host incorreto foi recusado pelo proxy; headers forwarded enviados diretamente
por uma origem não confiável não conseguiram forjar HTTPS/Origin (403).
Nenhuma alegação de egress negado/certificação de isolamento foi feita: esta
rede é fixture de conectividade, sem integração externa nem dados reais.

Após o último ajuste de TLS, a imagem foi reconstruída e o backend artificial
recriado; os probes HTTPS foram repetidos com sucesso. Reinício real do PostgreSQL
no volume próprio preservou 1 empresa, 2 notas e 1 revisão humana. A política
também rejeita override remoto por parâmetros `host`/`hostaddr` sem verify-full;
quatro testes novos não realizam conexão. Reinício cloud/redeploy Render continua
pendente e não é inferido deste resultado local.

## Benchmark pareado local

Mesmo conjunto artificial: 1.000 oportunidades distribuídas nos 12 tipos,
500 qualificações, SQLite em memória e PostgreSQL Docker loopback. Consulta
completa incluindo preparação e hidratação; uma leitura de aquecimento e três
leituras medidas por recorte, sem instrumentação. Não é comparação em hardware
idêntico de banco/latência: PostgreSQL envolve processo/container/transporte.

| Recorte | SQLite mediana [mín–máx] ms | PostgreSQL mediana [mín–máx] ms |
| --- | --- | --- |
| Primeira página | 154,571 [141,716–164,689] | 171,526 [161,970–215,491] |
| Página 40 | 132,257 [129,920–139,861] | 205,410 [145,467–234,813] |
| Serviço seletivo | 28,334 [27,943–32,347] | 92,815 [89,431–102,387] |
| Filtro vazio | 2,308 [2,300–2,545] | 20,638 [19,092–21,923] |

Resultados integrais preservados em `benchmark.json` privado. Todas as DTOs
comparadas coincidiram. Medianas locais abaixo de 500 ms, **mas regressão >20%**
na página profunda e recortes seletivo/vazio. Filtro vazio ultrapassa 5 ms.
A exceção do Corte 7 SQLite não se aplica automaticamente a este adaptador.
Não se declara atendimento integral da referência percentual nem desempenho
Supabase/Render certificado. Não foram repetidos cenários 10k/20k/100k: a prova
nova é restrita ao uso inicial, sem promessa interativa para grandes bases.

Limitação: preparação O(inputs selecionados), histórico/cobertura e OFFSET,
serialização de escritores, memória e RTT do banco remoto. Nenhum índice,
scoring/ranking, cache persistido ou regra comercial novo para perseguir números.

## Validação final

Após o último ajuste de código:

- Ruff check e format: aprovados (215 arquivos no format).
- Mypy: aprovado, 137 arquivos.
- Pytest completo com PostgreSQL artificial habilitado: **1.074 aprovados**, em
  418,34 s na última rodada. Inclui 92 casos PostgreSQL; demais 982 gerais/SQLite.
  Um warning de
  depreciação Starlette/httpx, sem upgrade de dependência para silenciá-lo.
- ESLint, TypeScript e `types:check`: aprovados; contratos não mudaram.
- Vitest completo: **268 aprovados**, 24 arquivos, 117,93 s na última rodada,
  maxWorkers=2; variação sob execução simultânea com os demais testes.
- Build Vite: aprovado; build Docker real com dependências frozen: aprovado.
- Smoke adicional descartável: false→true→null→false conservados distintamente
  no PostgreSQL, catálogo/detalhe iguais ao SQLite em todos os quatro contextos.
- Playwright completo geral: **184 aprovados**, Chrome desktop e mobile, build
  estável: SQLite/legado46 (3,0 min), SQLite/React46 (2,5 min),
  PostgreSQL/legado46 (2,9 min), PostgreSQL/React46 (4,8 min). Autenticação,
  contexto, mutações, operações simuladas, exportação, lotes, idempotência,
  histórico, blocklist e quality-v1 cobertos pelos cenários existentes.
- Build host repetido depois de terminar o navegador: aprovado, arquivos index,
  CSS e JS byte a byte iguais ao build utilizado pelos 184 E2E (SHA256 comparado).
  Nenhum build foi executado durante essa matriz final.

As configurações dedicadas `playwright.infra.config.ts` e
`playwright.piloto.config.ts` não foram reexecutadas integralmente neste corte.
HTTPS foi comprovado por probes reais da imagem candidata/Nginx/PostgreSQL;
modos restritos por preflight, testes backend e Vitest. Resultados TLS/piloto
anteriores continuam históricos e não certificam uma nova implantação cloud.

`make` não está instalado neste host. Foram executados diretamente todos os
comandos equivalentes do Makefile (Ruff/format/Mypy/Pytest), sem recriar a .venv
do projeto nem alterar os locks. Runtime de validação externo: Python3.12.16
Windows; imagem usa Python3.12.15 fixado pelo Dockerfile. Não foi recriada .venv
do projeto. Dependências locais foram restauradas pelo lock frozen; sem upgrades.

Falhas de execução da validação, preservadas sem mascaramento: primeira rodada
Vitest concorrente teve três falhas (timeouts e interferência subsequente de mock)
e passou integralmente com dois workers. Uma rodada E2E SQLite teve45/46: o agente
executou build concorrente, Vite recriou dist e o refresh encontrou "Build
frontend indisponivel" (capturado no error-context). A organização da execução
foi corrigida: build concluído antes de iniciar novas suítes, sem mudar testes,
timeouts ou comportamento da aplicação para obter verde.

## Gates externos e recomendação

Supabase ainda sem projeto exclusivo: CA, endpoint/pooler session, search_path,
ACLs/Data API, persistência cloud, pausa/free tier, backup remoto e latência
continuam sem validação no provedor. Runbook exige falha fechada, sem relaxar TLS.
Render continua com auto-deploy efetivo On Commit na main; push segue bloqueado.

Dados reais permanecem NO-GO: confirmar chave/API, uso/SKUs gratuitos e limites
com R$0; validar permissões de armazenamento, derivados, exportação, retenção e
backups conforme a fonte. Trocar SQLite por PostgreSQL não resolve essas questões.

Subagentes Gauss, Kierkegaard e Hilbert iniciaram frentes independentes, mas
encerraram por limite de uso antes da revisão final. O agente principal assumiu,
revisou e integrou o trabalho; não se declara revisão independente concluída.

Próximo gate: revisar esta prova e autorizar separadamente projeto vazio gratuito
e teste cloud artificial, após controlar auto-deploy. Nenhuma coleta, piloto
real, contato, Corte 8 ou deploy foi iniciado.

**Parecer: GO para encerrar a prova PostgreSQL local artificial e solicitar o
próximo gate cloud artificial; NO-GO para push/deploy e dados reais agora.**
As regressões medidas não foram aprovadas em nome do usuário e não são tratadas
como certificação de performance remota. Não houve commit nesta etapa.

Após as provas, containers auxiliares app/proxy foram removidos mediante
conferência de label de ownership; PostgreSQL próprio parado, volume/rede e
evidências preservados. Instância artificial anterior localhost:11443 preservada
e saudável, ainda SQLite/imagem do corte anterior. Não se alterou produção.
