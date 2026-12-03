# Render: ingresso fixo aprovado e recuperação artificial — 02/12/2026

Atualização em 03/12: publicação artificial, HTTPS, jornada pública, restart e
rollback compatível executados. Ver [resultado posterior](RENDER_ARTIFICIAL_PUBLICADO_20261203.md).
Os bloqueios abaixo representam o checkpoint histórico; dados reais seguem NO-GO.

## Escopo e autorização

O usuário aprovou a alternativa de ingresso: origem pública fixa, Host estrito,
cookies Secure, nenhum forwarded header confiado e limite global de10 tentativas
de login por minuto. Preservados os contratos, quality-v1, histórico, blocklist,
consulta/qualificacao e coordenação por processo. O deploy autorizado continua
exclusivamente artificial/consulta, gratuito e condicionado aos testes.

Este registro atualiza os bloqueios de ingresso e backup descritos em
[prontidão anterior](PRONTIDAO_RENDER_20261202.md), sem apagar as evidências.
Não autoriza dados reais, Places, contato, Corte8 ou merge em main.

## Implementação

- `MAPSCOUT_RENDER_PROXY_POLICY=fixed-origin-no-forwarded-v1` e
  `MAPSCOUT_PUBLIC_ORIGIN=https://mapscout.onrender.com`, ambos obrigatórios.
- Perfil parcial, origem diferente, modo diferente de consulta ou presença de
  `FORWARDED_ALLOW_IPS`, inclusive vazio, impedem essa inicialização.
- Entrypoint mantém worker1, lifespan off, quota0, scheduler off, banco/schema
  explícitos e TLS verify-full. Usa `--no-proxy-headers`, sem wildcard de proxies.
- Middleware ASGI externo exige exatamente um Host literal
  `mapscout.onrender.com`, inclusive no healthcheck. Não usa X-Forwarded-Host,
  X-Forwarded-For, X-Forwarded-Proto ou Forwarded para decisões de segurança.
- Origem confiável é marcada pelo servidor no scope, nunca obtida de header.
  POST exige valor literal de Origin, sem porta alternativa, barra final,
  fragmentos, esquema em maiúsculas ou duplicidade. Fallback genérico preservado.
- Cookies permanecem Secure/HttpOnly/SameSite=Lax com HTTP interno, sem mudar o
  scheme ou inventar o IP real. HTML e REST compartilham a política de cookie.
- Login HTML/REST usa um único bucket em memória nesse perfil. Limite10/minuto,
  Retry-After e expiração existentes preservados; não há bloqueio permanente.
- O limite é compartilhado entre operadores e pode causar indisponibilidade de
  login para todos durante a janela. Reinício perde esse estado. Não há proteção
  distribuída nem identificação confiável do visitante.
- A allowlist consulta continua negando operações, geração e mutações de domínio;
  o novo ingresso não habilita handlers HTML ou legados proibidos nesse modo.

## Revisão e testes

Peirce implementou entrypoint/manifesto/testes de configuração; arquiteto integrou
middleware, sessão e testes HTTP. Erdos revisou o diff em leitura e apontou a
comparação normalizada de Origin. Corrigida para comparação literal no perfil
fixo, com negativos para barra, `?`, `#` e esquema maiúsculo.

Um teste novo acionou lifespan indevidamente pelo contexto TestClient. Corrigida
somente a fixture para respeitar lifespan off; a restrição de produção permanece.
A rodada global iniciada antes desse ajuste foi interrompida, sem ser contada
como aprovação. A rodada final completa foi concluída antes do commit/publicação.

A primeira rodada global concluída expôs3 falhas de startup por vazamento de
ambiente entre fixtures: monkeypatch interno era desfeito antes do monkeypatch
do teste, que restaurava os valores artificiais do perfil. Corrigida a fixture
para usar uma única pilha de undo. A sequência entrypoint/startup foi repetida
com sucesso; nova suíte completa aprovada. Nenhuma flexibilização de produção.

Resultados finais desta continuação:

| Verificação | Resultado |
|---|---|
| Ruff / format | Aprovados;244 arquivos formatados |
| Mypy | Aprovado;152 arquivos |
| Pytest completo |1464 aprovados,4 skips;1468 casos; exit0 |
| Skips | Symlinks indisponíveis no host Windows; OSError, sem falha ocultada |
| ESLint / TypeScript / types:check | Aprovados |
| Vitest / build |268/268 em24 arquivos; build aprovado |
| Playwright completo |184/184; desktop/mobile, SQLite/PostgreSQL, legado/React |
| Imagem Docker real | UID10001; worker1, lifespan off e no-proxy-headers comprovados |

Imagem `sha256:06aa51d021262360f5128400d27ed4396a17fc93aed9ea888de2eda5e8972763`.
Prova HTTP efetiva nessa imagem, com PostgreSQL cloud exclusivamente artificial:
login, cookie Secure sobre HTTP interno, sessão/logout, catálogo/SPA, Host falso,
Origin incorreto, limite global e allowlist. Container sem porta publicada;
conclusão não depende da publicação Docker Desktop. Comparação integral da origem
cloud com o baseline após os probes manteve16 tabelas e sequências idênticas.
Também passou a repetição da imagem usando somente a CA oficial do projeto.

Aviso de depreciação Starlette/httpx permanece documentado, sem upgrade amplo.
Falhas de instrumentação (atributo SSL do cliente e ausência do campo PID em
docker top) foram corrigidas nos scripts privados; não motivaram alterações
na aplicação, schema, TLS ou topologia.

Testes cobrem Host duplicado, Host falso com forwarded headers, Origin
ausente/duplicado/falso, cookies sob HTTP interno, sessão/logout, limite global
entre peers distintos, HTML/REST, expiração, autenticação e allowlist consulta.
Os testes de fronteira TLS externa/HTTP interno são simulados em ASGI e
complementados por prova HTTP da imagem; não equivalem a HTTPS real do Render.

## Backup atualizado e restauração

A conexão nativa voltou a funcionar, sem alterar VPN, DNS, firewall, TLS ou
infraestrutura global. Causa da falha anterior permanece não demonstrada.
O status ACTIVE_HEALTHY e os checks do conector não foram usados como substituto
da prova de conexão PostgreSQL nativa.

Backup nativo PostgreSQL17, TLS verify-full e CA aprovada. Snapshot exportado
mantido por transação REPEATABLE READ READ ONLY e usado pelo pg_dump, com leitura
comparativa no mesmo snapshot. `SET TRANSACTION READ ONLY` executado explicitamente:
opções de startup do cliente não garantem essa configuração no pooler.

- 34 leads e38 revisões humanas, exclusivamente artificiais.
- 16 tabelas, incluindo o marcador técnico; não confundir com15 tabelas de domínio.
- 72908 bytes; SHA256
  `07e1613f30ac9597993f67545fa9e484368ee518b37a35eb6fd2ed9cdf2cb6bb`.
- `pg_restore --list` aprovado; não tratado como prova suficiente isoladamente.
- Restauração efetiva em banco novo/vazio, container, rede e volume próprios,
  com confirmação de identidade e labels. Sem `--clean` nem alteração na origem.
- Comparação integral das16 tabelas e sequências, preservando IDs, autoria,
  datas, snapshots e correções/anulações.
- ACLs reaplicadas com o script existente: runtime sem CREATE, DELETE, TRUNCATE,
  atualização de históricos imutáveis ou escrita no marcador.
- Preflight read-only do schema aprovado pelo runtime restaurado.
- Reinício do destino e nova comparação integral aprovados.

O acesso do host à porta publicada exclusivamente na rede internal encontrou a
limitação já documentada do Docker Desktop. Não se alterou a topologia nem se
reabriram diagnósticos de transporte. Restore e verificação foram concluídos
com cliente na própria rede internal, sem publicar portas adicionais. Isso prova
recuperação do dump no destino artificial, não o ingresso do Render.

Arquivos, dumps, passwords artificiais e evidências completas ficam em diretório
privado fora do Git. Recursos anteriores foram preservados.

## CA e preparação do serviço

Controle pareado confirmou que o runtime conecta com o bundle aprovado e
verify-full; somente certifi foi rejeitado por verificação de certificado.
Não foi usado sslmode=require, CA arbitrária ou verificação desabilitada.
Também validada isoladamente a CA pública oficial do projeto (1367 bytes),
SHA256 `700723581420dd1ac98fd7e9ac529f0ef210eadcaf87fc868a3ad7d114c2f3b7`,
com verify-full e transação read-only. Será fornecida como `supabase-ca.pem`, acessível em
`/etc/secrets/supabase-ca.pem`. Sua leitura pelo UID10001 foi testada na imagem.

Render conferido em leitura: serviço existente Free/Virginia, branch main,
Auto-Deploy Off; variáveis DATABASE_URL, GOOGLE_MAPS_API_KEY, MAPSCOUT_USERS e
MAPSCOUT_SECRET_KEY presentes. Seus valores não foram revelados, exportados ou
copiados. Não há grupo de ambiente vinculado nessa tela.
A seção de domínios customizados não concluiu o carregamento; a ausência de
domínio customizado não foi comprovada. O healthcheck real continua como gate.

A preparação de variáveis usa apenas a identidade runtime e credenciais
artificiais já geradas, em arquivo privado; não contém maintenance nem bootstrap.
A chave Google deve ser retirada do ambiente artificial, sem revogação no Google
Cloud. A substituição de credenciais no navegador requer atuação do operador;
nenhum segredo atual será lido para realizar backup de configuração.

## Gates restantes e rollback

Antes de deploy: testes completos/revisão verdes, SHA revisado na branch de
preparação, CA e variáveis privadas configuradas, branch/Docker Command/health
conferidos, Auto-Deploy Off. Ainda é necessário provar HTTPS, sessão, Origin,
refresh, allowlist, latência, reinício e rollback no Render.

Host do healthcheck: a documentação Render informa domínio customizado
verificado quando presente; caso contrário, subdomínio onrender. Nenhum Host
extra será liberado para contornar healthcheck. Se o serviço não fornecer o Host
aprovado, a publicação deve falhar e permanecer bloqueada.

Referências oficiais:
- https://render.com/docs/health-checks
- https://render.com/docs/web-services

O antigo SHA main/SQLite não é rollback compatível presumido para o schema
PostgreSQL. Na falta de artefato compatível conhecido, suspender o serviço; não
restaurar cegamente o banco nem retornar a um SQLite vazio. Backup recuperável
não equivale a rollback do serviço já ensaiado. Dados reais permanecem NO-GO.
