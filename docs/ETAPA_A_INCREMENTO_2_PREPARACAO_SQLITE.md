# Etapa A — Incremento 2: preparação explícita do SQLite

Data: 23/10/2026. Branch: `codex/preparacao-deploy`; HEAD preservado: `b4f1bed`.
Implementação limitada ao comando de preparação e seus testes. Não houve commit,
push, pull, checkout, reset, alteração de inicialização operacional ou Docker.

## Entrega e arquivos

- Modificado: [src/mapscout/cli.py](../src/mapscout/cli.py), adicionando parser,
  despacho, mensagens e códigos de retorno do novo subcomando.
- Criado: [src/mapscout/db/preparation.py](../src/mapscout/db/preparation.py),
  com `preparar_sqlite_explicito` e validação do destino.
- Criado: [tests/test_sqlite_preparation.py](../tests/test_sqlite_preparation.py),
  com 33 casos de teste, incluindo subprocessos confinados.
- Criado: este relatório.

Não foram modificados `web.app`, `db.session`, migrações, scheduler, regras do
Opportunity Engine, políticas do piloto, Dockerfile, Compose ou procedimentos
operacionais. Os dois arquivos do Incremento 1 também permanecem intactos.

## Comando e confirmação do destino

Exemplos fictícios, não executados. O diretório precisa existir previamente.
Com a CLI disponível na venv:

```bash
mapscout preparar-banco --arquivo '/caminho/absoluto/mapscout-dev/artificial.sqlite'
```

No Windows/PowerShell, com caminho local absoluto:

```powershell
mapscout preparar-banco --arquivo 'C:\Temp\MapScoutDev\artificial.sqlite'
```

Atualização de um SQLite artificial já existente e offline:

```bash
mapscout preparar-banco \
  --arquivo '/caminho/absoluto/mapscout-dev/artificial.sqlite' \
  --atualizar-existente \
  --confirmar-arquivo '/caminho/absoluto/mapscout-dev/artificial.sqlite'
```

`--confirmar-arquivo` deve repetir exatamente o caminho canônico nativo do
destino; opção ausente ou diferente recusa a atualização antes de abrir o arquivo.
A mensagem de recusa informa o caminho canônico esperado. A confirmação é do
destino, não um hash do conteúdo nem autorização para operação sobre dados reais.

Código de retorno: 0 para sucesso; 2 para argumentos inválidos, recusa ou falha.
O comando não carrega dotenv e ignora DATABASE_URL para escolher o destino.
Não oferece caminho padrão nem provisiona diretórios.

## Garantias implementadas

1. Caminho absoluto local obrigatório; recusa '..', controles, destino diretório
   e componentes de diretório ausentes/não diretórios. Caminhos UNC/dispositivo
   e nomes Windows reservados/ambíguos/streams alternativos são recusados.
2. Verifica cada componente com lstat; recusa symlinks, junctions, reparse points
   e arquivos com múltiplos hardlinks.
3. Novo arquivo: os.open com O_CREAT|O_EXCL, sem truncamento, modo POSIX 0600.
   O_NOFOLLOW é usado onde disponível. Tentativa concorrente perde sem sobrescrever.
4. Atualização: requer arquivo existente e confirmação exata; abre sem O_CREAT.
   Compara a identidade antes/depois da abertura para detectar substituição.
5. Recusa arquivos auxiliares preexistentes -wal, -shm e -journal, incluindo
   symlinks e links pendentes. Não os apaga, recupera ou realiza checkpoint.
6. URI produzida por Path.as_uri preserva espaços, Unicode, %, # e outros
   caracteres válidos no sistema. SQLite abre com mode=rw&uri=true: não recria
   silenciosamente um destino que desapareceu após a criação exclusiva.
7. Revalida caminho e identidade do arquivo antes e depois de abrir conexões,
   usando listeners locais da engine. Mantém o descritor original aberto.
8. Reutiliza criar_engine e preparar_banco existentes, incluindo tabelas,
   normalização e migrações atuais; não duplica regras nem cria outro schema.
9. Libera engine e descritor em finally, inclusive em falhas de preparação.
   Não apaga artefatos parciais nem promete rollback das migrações já confirmadas.

O destino deve estar offline em diretório controlado pelo operador. As checagens
de identidade não equivalem a confinamento contra troca maliciosa contínua de
diretórios/arquivos por outro processo. O_EXCL protege a disputa pela criação;
não é um lock global de manutenção para bancos existentes.

## Importação de FastAPI: distinção comprovada

O novo caminho não importa `mapscout.web.app`, não instancia FastAPI e não importa
os módulos de serviços `mapscout.tasks`, APScheduler ou Uvicorn nos subprocessos
de teste. Um finder bloqueia essas importações; um profile hook barra o construtor
da aplicação FastAPI. Os subprocessos concluíram sem violar essas barreiras.

**A biblioteca fastapi ainda é uma dependência transitiva existente.**
`db.session` importa `db.opportunity_sql`, que importa regras/destinos do Engine,
que utilizam `web.security`; esse módulo importa HTTPException e Request de
fastapi. Assim, não se afirma ausência absoluta do pacote fastapi em sys.modules.
Isso é diferente de importar/criar a aplicação e executar seu preparo de banco.
Eliminar essa dependência exigiria refatorar módulos compartilhados além do
escopo autorizado. Não foram alteradas regras nem políticas para ocultá-la.

## Testes e resultados

Rodada final isolada: **42 passed, 3 xfailed em 14,80s**.

- Incremento 2: **33 aprovados**, sem skips ou falhas inesperadas.
- Incremento 1: **9 aprovados e os mesmos 3 xfail estritos**.
- Ruff check e format --check: aprovados nos três arquivos Python da entrega.
- Mypy: aprovado nos três arquivos Python da entrega.

Cobertura dos casos novos:

- criação real e presença de todas as tabelas registradas em SQLModel.metadata;
- ausência de fallback e de banco criado no cwd quando o destino é outra pasta;
- recusa de existente por padrão e de confirmação ausente/incorreta, com bytes
  preservados; atualização artificial confirmada migra/normaliza preservando CRM;
- caminho relativo, vazio, URI em vez de caminho, '..', argumento obrigatório,
  diretório ausente, diretório como destino e atualização de arquivo ausente;
- symlink de arquivo existente/pendente, symlink em diretório e hardlink;
- nomes com espaço, Unicode, % e #;
- fechamento real de descritores e conexões SQLite no sucesso e no erro;
- falha na criação da engine, erro SQLite em arquivo artificial inválido e
  preservação de artefato após falha parcial simulada;
- corrida injetada antes da criação exclusiva e substituição antes da conexão;
- dois processos concorrentes: exatamente um sucesso e uma recusa, banco íntegro;
- recusa de auxiliares preexistentes e de journal redirecionado por symlink;
- CLI real em processo novo, sob barreiras de importação, escrita e rede.

Os xfail continuam demonstrando que importar web.app cria banco, modifica schema/
dados antigos e conecta ao banco já preparado. `preparar_banco(_engine)` continua
na importação, conforme solicitado. Não foi tentado tornar esses testes verdes.

Nas primeiras verificações houve apontamentos de Ruff (formatação, linha longa,
import não utilizado e anotações do wrapper de os.open) e de Mypy (referências a
imports não reexportados pelo módulo de preparação). Foram corrigidos; nenhuma
falha inesperada permaneceu na rodada final. A primeira bateria funcional do
comando já havia passado nos 29 casos então existentes.

## Isolamento e reprodução da rodada

Somente SQLite artificial em diretórios exclusivos de /tmp. Os testes não usam
o conftest compartilhado, não invocam TestClient ou lifespan e não iniciam
servidores/rotinas. As fixtures locais também substituem a autouse homônima que
importaria web.app. Rede é bloqueada nas fixtures e nos subprocessos; ambiente,
HOME, caches e temporários são explícitos. Bytecode e cache do pytest desativados.

Comando efetivamente usado (diretório exclusivo desta execução; não reutilizar
basetemp de outra execução, pois pytest gerencia seu conteúdo):

As ocorrências de `<DIRETORIO_PRIVADO>` abaixo são placeholders editoriais, não caminhos literais. Para reproduzir, execute da raiz do repositório e substitua o placeholder por um diretório descartável novo.

```bash
env -i PATH=/usr/bin:/bin \
  HOME=<DIRETORIO_PRIVADO> \
  PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
  PYTHON_DOTENV_DISABLED=1 DATABASE_URL=sqlite:///:memory: \
  PYTHONPATH=src \
  TMPDIR=<DIRETORIO_PRIVADO> \
  .venv/bin/python -B -m pytest \
  --noconftest -p no:cacheprovider -c /dev/null \
  --basetemp=<DIRETORIO_PRIVADO>/round3 \
  tests/test_sqlite_preparation.py \
  tests/test_import_startup.py \
  -q -r xX --tb=short
```

Ruff executado sem cache; Mypy usou cache exclusivo no mesmo diretório temporário.
Não foram executados make check, suite geral, testes de coleta/enriquecimento,
Playwright, Docker Compose ou instalação/download de dependências.

## Linux, Windows e limites da validação

Linux/Fedora: comportamento validado nesta rodada, inclusive links e concorrência.
Windows: implementação usa pathlib, os.open/O_BINARY, detecção de reparse points
e URI file com caminho de unidade, mas **não foi executada em Windows**. Não há
certificação de locks, ACLs, junctions ou drivers de filesystem desse sistema.
O teste de substituição admite que Windows bloqueie rename enquanto o descritor
está aberto. Symlink/hardlink podem exigir permissões e produzir skip nesse host.

UNC, caminhos de dispositivo, links/reparse points e atualização com auxiliares
pendentes são recusas deliberadas em ambos os ambientes, não suporte de rede.
O modo 0600 não configura ACL Windows. Na confirmação, usar o caminho canônico
nativo informado pelo comando; grafia alternativa de separadores pode ser recusada.

## Git e continuidade

Os 49 arquivos não rastreados anteriores foram inventariados com SHA256 antes
da implementação; a conferência final confirmou todos presentes e com os mesmos
hashes. Estado final: apenas src/mapscout/cli.py modificado entre rastreados,
52 arquivos não rastreados (os 49 anteriores mais os três novos listados acima)
e nenhum arquivo staged. HEAD/branch permanecem os mesmos. git diff --check passou.

Incrementos 3/4 e posteriores não foram iniciados. Remover preparo do import
ainda exige ajustar em conjunto fixtures, preview e entrada operacional conforme
o inventário do Incremento 1. A preparação explícita está disponível para revisão;
não autoriza uso do banco original, atualização de backups ou mudanças de deploy.
