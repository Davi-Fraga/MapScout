# PostgreSQL privado — preparo e recuperação

Este caminho é adicional ao SQLite. Não transfere bancos existentes. A aprovação
inicial cobria somente PostgreSQL descartável com dados artificiais. Em
01/12/2026, foi autorizado projeto Supabase Free exclusivo e ensaio cloud
artificial; push, deploy público e uso de dados reais continuam separados.

## Identidade, transporte e acesso

- Um processo Uvicorn (`--workers 1`) e uma réplica operacional. O lock de escrita
  no banco não transforma TaskManager/APScheduler em serviços distribuídos.
- Somente FastAPI conecta ao PostgreSQL. React mantém contratos REST e cookies;
  não recebe conexão, senha, chave Supabase ou acesso direto ao Data API.
- Banco/projeto exclusivo, schema privado explícito, fora dos schemas expostos
  ao Data API. Não conceder acesso a `anon`, `authenticated` ou `PUBLIC`.
- Conexão remota exige `sslmode=verify-full`, hostname correto e CA confiável
  (`sslrootcert` quando necessário). Nunca substituir por `require` para contornar
  erro de certificado. A prova local loopback sem TLS não certifica Supabase.
- Avaliar pooler em modo **session** quando IPv4 for necessário. Não assumir
  compatibilidade do modo transaction ou passagem de `options` pelo pooler.
  O preflight exige `current_schemas(false) = [SCHEMA, pg_catalog]` e deve falhar
  fechado se o pooler não respeitar o search_path. Validar com o endpoint real
  somente após autorização, sem relaxar a política.

No ensaio Supabase de 01/12/2026, Supavisor session ignorou o parâmetro de
startup `options`: o preflight recusou corretamente o search_path padrão.
A configuração nativa do papel, feita pela administração autorizada no banco
exclusivo, resolveu sem enfraquecer a validação:

```sql
ALTER ROLE mapscout_maintenance IN DATABASE postgres
    SET search_path TO mapscout_app, pg_catalog;
ALTER ROLE mapscout_runtime IN DATABASE postgres
    SET search_path TO mapscout_app, pg_catalog;
```

Esses valores devem ser adaptados somente a um destino explicitamente aprovado.
Conexões já existentes no pooler podem conservar o valor anterior: renovar
somente conexões próprias, sem transações, e comprovar o preflight por conexões
novas antes de iniciar. Nunca aceitar schemas extras para contornar o erro.

Credenciais somente no ambiente/secrets do host. Não colar URLs com senha em
chat, logs, código ou histórico de shell. As variáveis não sensíveis necessárias:

```text
PYTHON_DOTENV_DISABLED=1
MAPSCOUT_POSTGRES_SCHEMA=mapscout_app
MAPSCOUT_POSTGRES_REVIEW_DATABASE=postgres
MAPSCOUT_AUTOMACOES_AUTOMATICAS=desabilitadas
MAPSCOUT_INTERFACE_PRINCIPAL=react
```

`DATABASE_URL` deve ser injetada privadamente. O nome do banco deve coincidir
exatamente com a conexão. Modos `consulta`/`qualificacao` mantêm sua allowlist,
autenticação e exigência de `--lifespan off`. Isso não torna a aplicação read-only:
`qualificacao` permite somente as mutações já previstas na política.

## Entrypoint Render ARTIFICIAL — preparo de 02/12/2026

O comando deste perfil é `python scripts/start_render_artificial.py`, tanto em
PowerShell quanto em Linux. Não usa shell para montar argumentos, fallback de
porta ou subprocesso intermediário: após o guard, `os.execv(sys.executable, ...)`
substitui o processo por `python -m uvicorn mapscout.web.app:app`, vinculado a
`0.0.0.0:$PORT`, com `--workers 1 --lifespan off --proxy-headers` e uma lista
explícita de proxies confiáveis. Argumentos extras são recusados. O entrypoint
é exclusivo deste perfil; não altera os padrões dos outros modos.

**Estado: preparado localmente, publicação bloqueada.** Este trabalho não acessou
Render, banco, credenciais ou CA cloud e não comprovou o ingresso. O rótulo
ARTIFICIAL identifica o perfil restrito; não certifica a procedência dos dados.
O operador deve comprovar separadamente que o destino contém somente fixtures
aprovadas, com backup atualizado e restore ensaiado em destino novo.

O guard exige, sem completar valores ausentes:

| Variável | Regra neste perfil |
|---|---|
| `PYTHON_DOTENV_DISABLED` | Exatamente `1`, antes de qualquer importação da aplicação |
| `MAPSCOUT_MODO_REVISAO` | Exatamente `consulta` |
| `MAPSCOUT_TETO_CHAMADAS_DIA` | Texto bruto exatamente `0`; ausente, vazio, inválido, `00`, `+0`, `-0`, `0.0` e espaços são recusados antes do parser com fallback500 |
| `MAPSCOUT_AUTOMACOES_AUTOMATICAS` | Exatamente `desabilitadas` |
| `MAPSCOUT_INTERFACE_PRINCIPAL` | Exatamente `react` |
| `DATABASE_URL` | PostgreSQL/psycopg remoto, usuário/senha e banco explícitos; `sslmode=verify-full` e `sslrootcert` absoluto para arquivo CA legível e válido |
| `MAPSCOUT_POSTGRES_SCHEMA` | Schema privado explícito, pelo validador existente |
| `MAPSCOUT_POSTGRES_REVIEW_DATABASE` | Nome explícito idêntico ao banco da URL |
| `MAPSCOUT_USERS` / `MAPSCOUT_SECRET_KEY` | Autenticação própria, estável, injetada privadamente; usuários devem ser reconhecidos pelo parser existente |
| `PORT` | Inteiro decimal ASCII de 1 a 65535, sem fallback, sinais ou espaços |
| `FORWARDED_ALLOW_IPS` | IPs/CIDRs explícitos, separados por vírgula; sem `*`, redes `/0`, nomes DNS, itens vazios ou escopos IPv6 |
| `MAPSCOUT_RENDER_PROXY_POLICY` | `validated-for-existing-service`, somente após a comprovação descrita abaixo |

Não fornecer `GOOGLE_MAPS_API_KEY`, `GOOGLE_PLACES_API_KEY`, `PLACES_API_KEY`,
nenhuma variável `OPENAI_*`, nem `MAPSCOUT_POSTGRES_ALLOW_SCHEMA_INIT`, inclusive
com valor vazio/`0`. Overrides `UVICORN_*` e variáveis `PG*` também são recusados:
a conexão vem somente da URL, evitando herança de service/host/TLS libpq. Na
query da URL só são aceitos `sslmode`, `sslrootcert` e `connect_timeout` positivo,
sem repetições. `host`, `hostaddr`, `service` e `options` não podem sobrepor o
destino ou search_path. Exigir hostname FQDN ou IP público; SQLite, loopback,
IPv4 abreviado/inteiro e IPs não públicos são recusados.

O guard local reutiliza os leitores de configuração/autenticação e a
normalização/validação de schema existentes, sem importar `mapscout.web.app` ou
abrir conexão. Ele valida a leitura/formato da CA; não comprova sua origem
oficial nem testa hostname/TLS remoto. Após exec, a própria aplicação mantém
`validar_banco_revisao`/`validar_schema_postgres`: conexão read-only, search_path,
marcador, schema e ausência de trabalhos residuais. Falha impede o startup;
nenhum bootstrap é autorizado. Os testes unitários não executam essa etapa remota.
Erros do entrypoint têm mensagem fixa, sem URL, valores privados ou traceback.

### Integração pendente da imagem e serviço existente

`render.yaml` passa a referenciar o serviço **existente** `mapscout`, Virginia,
Free, uma instância, branch `codex/preparacao-deploy`, Auto-Deploy Off e healthcheck
`/health`. A referência anterior a Oregon não autoriza migração ou recriação.
Confirmar a associação com o serviço atual antes de qualquer aplicação do
Blueprint; não criar serviço, banco, disco ou plano pago. Remover chaves antigas
do ambiente do serviço: sua ausência no YAML não prova que foram removidas do
Render. A chave de sessão passa a ser fornecida de modo estável por canal privado,
sem geração/rotação implícita no Blueprint. `PORT` é injetada pelo host.

**Bloqueio de imagem:** o Dockerfile atual só copia dois outros scripts. O
integrador, responsável pelo Dockerfile, precisa incluir na etapa runtime:

```dockerfile
COPY scripts/start_render_artificial.py /app/scripts/start_render_artificial.py
```

Este ajuste não foi feito aqui por exclusividade de arquivos. Até sua integração,
o `dockerCommand` falhará por arquivo ausente. Antes da publicação, validar a
imagem final não privilegiada, presença do script, comando efetivo e montagem da
CA pública oficial fora do Git/contexto de build. Não usar o CMD antigo como
contorno: ele permite SQLite e não fixa lifespan off. Manter uma réplica e pool
5/overflow0, sem ampliar timeout como correção de concorrência.

### Gate de proxy — pendente, falha fechada

Nenhum IP/CIDR do Render foi comprovado nesta tarefa e nenhum foi presumido no
Blueprint. Não preencher `FORWARDED_ALLOW_IPS` com faixas de saída do serviço,
endereços de clientes, loopback por suposição ou `*`. O operador precisa reunir
documentação oficial vigente **e evidência no serviço existente** sobre o peer
imediato, preservação de Host, término TLS, saneamento de X-Forwarded-For/Proto
e impedimento de acesso direto que contorne esse ingresso. A lista restrita deve
corresponder aos proxies efetivamente confiáveis. Somente depois registrar
`MAPSCOUT_RENDER_PROXY_POLICY=validated-for-existing-service`; essa variável é
uma atestação operacional, não prova automática nem descoberta de rede.

Sem documentação/evidência suficientes ou se a política não puder ser
implementada com segurança no serviço atual, manter essas variáveis ausentes:
o guard recusa iniciar. A sintaxe válida de um CIDR não certifica sua pertença
ao Render. Não liberar a publicação mudando o guard ou confiando em todos.
Com ingresso comprovado, a validação autenticada no host deve confirmar cookies
Secure/HttpOnly/Lax, login/logout, 401/403, Origin/CSRF e rejeição de headers
forjados por clientes não confiáveis, inclusive rotas diretas desktop/mobile.

### Verificação e rollback

O teste focal, com o Python/dependências locais já preparados, é portátil:

```text
python -m pytest tests/test_render_artificial_preflight.py -q
python -m ruff check scripts/start_render_artificial.py tests/test_render_artificial_preflight.py
python -m ruff format --check scripts/start_render_artificial.py tests/test_render_artificial_preflight.py
python -m mypy scripts/start_render_artificial.py tests/test_render_artificial_preflight.py
```

Executar com `PYTHON_DOTENV_DISABLED=1`, `DATABASE_URL=sqlite:///:memory:` e
`PYTHONPATH=src` definidos no ambiente do processo de testes; as fixtures do
entrypoint isolam um ambiente artificial próprio, bloqueiam sockets e substituem
exec/validação criptográfica da CA no caminho válido; os casos de CA malformada
usam o parser SSL real com arquivo artificial. Não iniciam Uvicorn nem usam banco remoto.
As verificações completas do projeto/imagem/E2E e a revisão independente cabem
à integração; `make check` verde continua obrigatório antes de commit/push.

Deploy permanece manual, condicionado a esses gates e à autorização operacional;
este recorte não faz commit/push, merge em main, alteração cloud ou coleta real.
Registrar SHA, modo, schema/banco não sensíveis e configuração revisada antes do
ensaio. Rollback só para artefato comprovadamente compatível com esse PostgreSQL
e com as mesmas restrições. Se não houver versão compatível conhecida, suspender
o serviço. Não restaurar cegamente o antigo SHA/SQLite ou executar restore com
`--clean` no banco ativo; recuperação de dados usa destino novo validado.

## Bootstrap explícito, nunca pelo servidor

1. Confirmar projeto exclusivo, schema ausente/vazio e backup quando aplicável.
2. Usar identidade de manutenção proprietária do schema, com permissão de DDL.
3. Injetar as variáveis acima e `MAPSCOUT_POSTGRES_ALLOW_SCHEMA_INIT=1`.
4. Executar com Python 3.12 e dependências do lock:

```powershell
python scripts/prepare_postgres.py --confirm-empty-schema postgres/mapscout_app
```

5. Remover `MAPSCOUT_POSTGRES_ALLOW_SCHEMA_INIT` do ambiente de execução.
6. Configurar usuário runtime sem superuser/createdb/createrole e sem propriedade
   das tabelas: USAGE no schema; SELECT/INSERT/UPDATE nas tabelas de domínio;
   USAGE/SELECT nas sequências; somente SELECT em `_mapscout_schema`.
   Não conceder CREATE, DELETE, TRUNCATE ou escrita no marcador ao runtime.
7. Verificar ACLs, inclusive eventuais grants/default privileges herdados do
   provedor. O bootstrap revoga PUBLIC; isso não comprova ausência de concessões
   específicas preexistentes a outros papéis no ambiente cloud.
8. Iniciar somente depois do preflight read-only. Schema incompatível interrompe
   a inicialização: não há migração, reparo ou atualização automática do marcador.

Para o schema e papéis aprovados no ensaio, [postgres_runtime.sql](postgres_runtime.sql)
deve ser executado **como proprietário real do schema**, não como runtime nem
pressupondo que o usuário administrativo do provedor possa alterar os default
privileges de outro papel. Além das revogações gerais, o script impede UPDATE
das tabelas de auditoria append-only. Verificar os grants efetivos depois.

O pool da aplicação PostgreSQL tem cinco conexões e nenhum overflow, por engine
e por processo. O ensaio usa limite de 15 conexões no papel runtime e cinco no
papel de manutenção. São orçamentos locais à instância artificial, não prova de
capacidade para múltiplos workers. Não aumentar réplicas: TaskManager e scheduler
continuam coordenados por processo. Esperas do pool podem somar-se à latência
cloud; o timeout da aplicação não foi ampliado para mascarar essa condição.

O limite três passou no modo restrito, mas causou timeout no E2E operacional;
cinco foi a mitigação de capacidade inicial. A correção de02/12 transfere as
unidades completas de SQL dos caminhos async operacionais para threads,
incluindo admissão, lote, quota e persistência. O teste HTTP com as cinco
conexões realmente ocupadas verifica health responsivo, liberação, timeout e
recuperação por nova operação. Não amplia pool nem timeout para obter aprovação.
As provas locais não certificam capacidade, latência ou concorrência no Render.

A importação da aplicação não prepara o schema. SQLite exige preparação
explícita pela CLI; PostgreSQL exige bootstrap autorizado fora do servidor e
validação read-only do marcador/estrutura. O scheduler tem uma única autoridade:
`MAPSCOUT_SCHEDULER=ativado|desativado`, padrão desativado. A variável anterior
`MAPSCOUT_AUTOMACOES_AUTOMATICAS` permanece somente como alias compatível;
valores inválidos ou contraditórios impedem a inicialização.

`_mapscout_schema` é um marcador técnico versionado, não cache nem estado comercial.
Sua versão 2 inclui hashes do modelo e da estrutura refletida. O ajuste de casts
de arrays literais cobre a reescrita equivalente comprovada pelo pg_dump/restore.
Marcadores antigos/incompatíveis não são atualizados silenciosamente.

## Backup e restore nativos

Usar clientes PostgreSQL compatíveis com a versão do servidor; autenticação via
ambiente seguro ou passfile privado (nunca senha na linha de comando). Exemplos
abaixo pressupõem conexão já fornecida por variáveis libpq, destino novo e schema
confirmado. Não usar `--clean` no banco ativo.

```powershell
if (Test-Path -LiteralPath 'D:\backup-privado\mapscout-novo.dump') { throw 'Destino existente' }
pg_dump --format=custom --schema=mapscout_app --no-owner --no-acl --file='D:\backup-privado\mapscout-novo.dump'
if ($LASTEXITCODE -ne 0) { throw 'Falha no backup' }
pg_restore --list 'D:\backup-privado\mapscout-novo.dump'
```

Para restaurar: parar a aplicação; confirmar explicitamente banco **novo e vazio**
de destino e sua identidade; trocar a conexão de manutenção para esse destino;
executar com `--dbname` explícito e o arquivo confirmado. Sem `--dbname`,
pg_restore apenas emite SQL; variáveis libpq não substituem essa opção.
Exemplo a executar somente depois de confirmar o destino novo/autorizado:

```powershell
if (-not $env:PGHOST -or -not $env:PGDATABASE) { throw 'Identifique host e banco de destino' }
pg_restore --dbname="$env:PGDATABASE" --exit-on-error --single-transaction --no-owner --no-acl 'D:\backup-privado\mapscout-novo.dump'
if ($LASTEXITCODE -ne 0) { throw 'Falha na restauracao; nao iniciar aplicacao' }
```

Aplicar ACLs privadas novamente, pois `--no-acl` não as
restaura. Validar schema, constraints, contagens, referências, sequências,
IDs/autoria/timestamps e catálogo antes de iniciar. `pg_restore --list` sozinho
não é prova de integridade: ensaiar recuperação e comparar os registros.

Preservar backup e banco anterior. Rollback de código só é seguro com schema
compatível. Não apontar versão antiga automaticamente para schema novo e não
retornar a SQLite vazio alegando que dados PostgreSQL foram preservados. A flag
de interface muda apenas a entrada React/legado, não o banco.

## Limites conhecidos

Catálogo usa as mesmas funções puras e projeção de domínio: prepara entradas
em memória e as vincula como JSON à consulta PostgreSQL. Filtros, contagens,
qualidade e paginação são calculados antes de LIMIT/OFFSET. Custo cresce com os
inputs/histórico selecionados; não equivale a custo proporcional à página.
Cobertura também pode ler o histórico técnico selecionado. REPEATABLE READ
mantém as duas etapas no mesmo snapshot. O lock transacional serializa operações
críticas de quota/idempotência/histórico e libera em commit/rollback.

Free tiers não garantem disponibilidade, permanência dos limites ou custo zero
das APIs externas. Pausa do banco, restore cloud, CA/pooler e latência de rede
continuam gates próprios antes de publicação. Não ativar coleta para testá-los.
