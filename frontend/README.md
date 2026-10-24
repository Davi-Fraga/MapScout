# MapScout: primeiro corte React

React/Vite/TypeScript/Tailwind com React Router e TanStack Query.
O frontend consulta FastAPI; nenhum score ou diagnostico e calculado aqui.
O legado continua em `/`, o build novo em `/app` e a API em `/api/v1`.

## Desenvolvimento

Na raiz, preparar Python 3.12 com `uv sync` e executar:

Antes do servidor, escolher um SQLite descartavel absoluto e prepara-lo
explicitamente com `mapscout preparar-banco --arquivo <caminho-absoluto>`.
Definir DATABASE_URL para o mesmo destino e PYTHON_DOTENV_DISABLED=1 no ambiente.
Importar FastAPI nao cria schema; startup recusa banco ausente/incompativel.
Ver [procedimento Linux/Windows e container](../deploy/PREPARACAO_SQLITE.md).
MAPSCOUT_SCHEDULER e desativado por padrao; desenvolvimento e preview nao devem
ativar rotinas. Opt-in operacional separado exige o valor exato ativado.

```powershell
uv run python -m uvicorn mapscout.web.app:app --host 127.0.0.1 --port 8000
```

Em outro terminal, em `frontend/` (Node 22.12+):

```powershell
npm ci
npm run dev
```

Abrir `http://127.0.0.1:5173/app`. O proxy do Vite preserva Host e envia `/api`
para a porta 8000; login/logout validam a origem correspondente. Usar o mesmo
hostname no navegador, evitando misturar `localhost` e `127.0.0.1` nos testes.
O link do painel antigo aponta para a porta 8000 durante desenvolvimento.

A autenticacao usa `MAPSCOUT_USERS` e `MAPSCOUT_SECRET_KEY` existentes, com cookie
HttpOnly. Nao ha credenciais padrao no servidor da aplicacao. Configure-as no
ambiente do backend antes de iniciar; nenhuma chave Google e necessaria para
apenas consultar a base existente. Segredos nao usam prefixo VITE nem ficam no JS.

Para usar o build no proprio FastAPI:

```powershell
npm run build
```

Abrir `http://127.0.0.1:8000/app`; manter a API em execucao. O Dockerfile realiza
o build numa etapa Node e copia os assets para o runtime Python. Nao inicia um
servidor Node em producao. Manter HTTPS e configurar confianca no proxy correto;
nenhuma configuracao CORS aberta foi adicionada.

## Contratos e checks

```powershell
npm run types:generate
npm run types:check
npm run typecheck
npm run lint
npm test
npm run build
```

O gerador importa `app.openapi()` em processo isolado, com banco em memoria e
carregamento de dotenv desativado. `src/types/api.d.ts` e gerado e versionado;
nao editar manualmente. O executavel padrao e o da `.venv`; `MAPSCOUT_PYTHON`
permite usar outro caminho de Python 3.12. `types:check` detecta divergencias.
Execute os checks Python do Makefile separadamente; eles foram preservados.

## Navegador e preview isolado

```powershell
npx playwright install chromium
npm run test:browser
```

Alternativa no Windows com Chrome ja instalado:

```powershell
$env:MAPSCOUT_BROWSER_CHANNEL = 'chrome'
npm run test:browser
```

O comando primeiro reconstrui o build e depois inicia um servidor temporario na
porta 8765. Esse servidor usa `scripts/preview_frontend.py`, banco descartavel,
61 empresas de teste e credenciais exclusivas `preview` / `preview-local`.
Nao carrega `.env`, nao modifica `mapscout.db` e nao chama Places/crawler.
As capturas ficam em `frontend/test-results/`, fora do Git.

Preview manual, sem usar dados reais (na raiz):

```powershell
.venv\Scripts\python.exe scripts/preview_frontend.py --port 8766
```

Abrir `/app` nessa porta. Esse preview e apenas ferramenta de teste; o frontend
normal sempre usa o banco configurado do FastAPI, sem dados de demonstracao no JS.

## Limites desta entrega

Dashboard, lista somente leitura, filtros, ordenacao e paginacao. URL preserva
filtros, ordenacao, pagina e limite; aplicar filtros reinicia a pagina. Estados
de consulta incluem loading/error/empty e recuperacao. Score exibido e o da API.

Detalhe/auditoria somente leitura disponivel em `/app/leads/:id`. Abrir pelo nome
na lista preserva seus parametros na URL do detalhe; refresh e retorno mantem o
contexto. GET nao gera abordagem, classifica, enriquece ou grava cache.

Status existente pode ser alterado no detalhe, somente apos confirmacao do backend.
PATCH retorna DTO completo; detalhe e atualizado e listas/dashboard sao reconsultados,
incluindo filtros inativos. Sem reload/optimistic update. Opcoes de status tambem
sao geradas pelo OpenAPI em `src/types/status-options.ts`; nao editar manualmente.

Notas existentes disponiveis no detalhe: historico e adicao com autoria/timestamp
do backend, texto comum escapado e limite gerado em `src/types/note-constraints.ts`.
GET/POST usam `/api/v1/leads/:id/notas`; apenas o cache desse historico e reconsultado.
Sem optimistic update/reload. Nao ha retry automatico de adicao: em falha ambigua,
verificar historico antes de reenviar evita duplicacoes acidentais.

Opt-out existente no detalhe: GET/POST `/api/v1/leads/:id/block`, confirmacao
com identificadores normalizados pelo backend e marca persistente nas listas.
Place ID, telefone ou dominio proprio podem excluir correspondencias da exportacao;
dominios de plataformas compartilhadas nao bloqueiam outros perfis por dominio.
Nao remove registros, nao altera coleta/status/contagens. Sem desbloqueio, optimistic
update ou retry automatico do POST (repositorio atual nao e idempotente).
Revalida familias de detalhe/listas/bloqueio; nao revalida notas ou metricas intactas.
O preview oferece `/__preview__/export` autenticado, fora do OpenAPI de producao,
para consultar o exportador real em bytes sem gerar abordagens/escrever arquivo.

Abordagem existente no detalhe: GET consulta cache valido; POST explicito gera.
Textos escapados, copiar WhatsApp/email e link manual apenas com telefone valido.
Sem envio automatico ou mudanca automatica de status. Cache invalido exige geracao
explicita; falha ambigua exige verificar estado antes de repetir.

Exportacao CSV/JSON na lista: previa com filtros efetivos, contagens e todos os
resultados, independentemente da pagina. Se faltar abordagem, checkbox explicita
autoriza geracao/cache limitada ao total confirmado. Cache completo permite
exportar sem geracao. Backend aplica blocklist; arquivo isolado por requisicao.
GET legado de modal/exportacao tambem nao gera; faltantes direcionam ao React.
TanStack Query revalida abordagens/previas apos mutacoes, sem reload/optimistic.

Operacoes existentes em `/app/operacoes`: iniciar varredura/enriquecimento dos
pendentes, consultar progresso/quota/historico de varreduras e solicitar
cancelamento cooperativo somente da varredura. Polling 1s ativo / 5s ocioso,
estado reconstruido pelo backend apos refresh/login, sem fila ou persistencia
nova de enriquecimento. Restart nao transforma SearchJob antigo em execucao ativa.
Mudancas persistidas invalidam dados afetados; notas permanecem intactas.
Relatorio e limites em `../docs/FRONTEND_OPERACOES.md`.

Preview operacional usa HTTP mockado e enriquecimento controlado, sem Places/sites
reais. Quota/auditoria/runner/TaskManager/REST e gravacao no banco temporario sao
exercitados de verdade pelos E2E desktop/mobile.

Kanban existente em `/app/kanban`: seis colunas, contagens reais, paginas
independentes (25 registros por coluna, maximo de 100), mesmos filtros/ordenacoes
da lista. Status confirmado pelo PATCH existente; nenhum drag-and-drop ou envio.
Contexto na URL sobrevive a detalhe/refresh/login; paginas esvaziadas sao
reconciliadas pela API. Historicos fora do enum ficam em uma secao explicita,
paginada, sem criar etapa comercial. Cache sincroniza status/blocklist/operacoes.
Consulta em memoria e limites documentados em `../docs/FRONTEND_KANBAN.md`.

Configuracoes/automacoes existentes em `/app/configuracoes`: allowlist somente
leitura com origem, dois agendamentos reais, limite/intervalo/proxima execucao,
execucao ativa e ultimo resultado conhecido neste processo. POST sincrono com
confirmacao, sem retry/optimistic; resposta perdida exige verificacao antes de
repetir. Scheduler/manual/Operacoes compartilham a reserva existente. Revisoes
de escritas sincronizam apenas os dados afetados. Sem edicao/toggles/fila/historico
novo; restart perde resultados em memoria, sem simular refresh Google.
Relatorio, riscos HTTP e inventario completo do legado em
`../docs/FRONTEND_CONFIGURACOES_AUTOMACOES.md`.

Rascunho WhatsApp editavel no detalhe: somente local, sem sobrescrever original/
AiCache. Copia/link usam texto ajustado; troca de lead/fonte/refresh descarta o
rascunho. Alteracoes humanas nao passam automaticamente pela ancoragem.
Presets antigos de categoria/cidade agora preenchem Operacoes, sem iniciar.
Entrada livre/centro manual e validacoes continuam disponiveis.
Outras conveniencias legadas foram dispensadas pelo usuario e nao bloqueiam
paridade. Inspecao de prontidao, seguranca/infra e plano de virada (nao executado)
em `../docs/PRONTIDAO_REACT_E_CONVENIENCIAS.md`. `/` continua no legado.
Refresh Google real permanece nao implementado. Relatorio completo em
`../docs/FRONTEND_EXPORTACAO_ABORDAGEM.md`.
Nenhum Opportunity Engine, novo scoring ou CRM foi adicionado.
