# Render artificial — publicação e verificação em 03/12/2026

## Escopo e decisão

Serviço existente `https://mapscout.onrender.com`, plano Free/Virginia,
PostgreSQL exclusivo artificial, modo `consulta`, quota zero, scheduler
desabilitado, um worker, lifespan off e forwarded headers ignorados.
Auto-Deploy permanece Off e a branch é `codex/preparacao-deploy`.
Não houve merge em main, uso de empresas reais, Places ou contato comercial.

GO para consulta artificial autenticada. Dados reais e operação comercial
continuam NO-GO, sujeitos ao gate de fonte, permissões, retenção e custo zero.
Esta publicação pública não certifica isolamento de egress para um piloto real.

## Artefato, configuração e falha corrigida

Código revisado: `6bb0636a3883f5c6e497e9794a7187b387851cee`.
Docker Command: `python scripts/start_render_artificial.py`; healthcheck `/health`.
O operador configurou as credenciais artificiais pelo canal privado. Valores
existentes de credenciais não foram revelados ou copiados.

O primeiro deploy `dep-dc8lrnnlot8c73b61hdg` falhou fechado no preflight.
O certificado público havia sido salvo sem os delimitadores BEGIN/END PEM.
Corrigido somente esse formato, preservando exatamente o corpo da CA aprovada,
sem relaxar TLS ou alterar credenciais. CA de 1367 bytes, SHA256
`700723581420dd1ac98fd7e9ac529f0ef210eadcaf87fc868a3ad7d114c2f3b7`.

O segundo deploy `dep-dc8lukutlv9c73dbd7m0` ficou Live às 09:24 BRT.
Build real no Render, healthcheck GET 200 e log de um processo Uvicorn [1].
O comando/configuração impõem worker único; não foi feita inspeção privilegiada
do sistema operacional do provedor nem prova de coordenação distribuída.

## Verificações efetivamente executadas

- HTTPS público com validação normal de certificado, sem bypass.
- Bootstrap consulta; sessão 401 antes de login e 200 após login válido.
- Origin ausente/incorreto rejeitado no login e logout; credenciais inválidas 401.
- Cookie host-only, Secure, HttpOnly e SameSite=Lax.
- Cabeçalhos X-Forwarded falsos não substituem a origem fixa configurada.
- Catálogo, filtros, paginação, detalhe, acompanhamento e relatos humanos.
- Allowlist nega operações, geração, exportação e mutações fora de consulta.
  Probes negativos usam payloads vazios e conferência prévia do modo restrito.
- Histórico conferido antes/depois dos probes, sem mudança.
- Logout protegido e sessão 401 após logout.
- Chrome real desktop e mobile: login, página 2 do catálogo filtrado, detalhe,
  refresh, retorno à URL contextual, registros técnicos/humanos históricos,
  ausência de formulários de escrita/canais de contato, recuperação de rota
  negada e logout. Nenhuma requisição externa da jornada foi observada.
- Reinício real pelo Render, evento às 09:32 BRT: mesma sessão autenticada
  continuou válida, health 200 e catálogo integralmente idêntico após reinício.
- Entrada `/` respondeu 303 para `/app`.

Uma primeira execução do navegador falhou antes de abrir Chrome: o harness
privado não repassava PROGRAMFILES. Corrigido somente o harness para localizar
o Chrome já instalado; repetição desktop/mobile aprovada. Não houve instalação
nem alteração funcional para resolver essa falha de teste.

### Latência observada

Três leituras completas HTTP aquecidas, incluindo gateway, rede, autenticação,
banco e hidratação: 418,57 / 389,31 / 379,65 ms. Mediana 389,31 ms;
faixa 379,65–418,57 ms. Página com 25 itens e total de 32 oportunidades
na base artificial de 34 leads. Não é benchmark de 1.000 oportunidades,
medição de cold start ou validação de concorrência em produção.
As ressalvas e medições anteriores do Corte 7 permanecem inalteradas.

## Testes completos anteriores sobre o mesmo código funcional

Após a última alteração funcional e das fixtures, em 02/12:

| Verificação | Resultado |
|---|---|
| Ruff / format | aprovados; 244 arquivos |
| Mypy | aprovado; 152 arquivos |
| Pytest | 1464 aprovados, 4 skips por symlink não suportado |
| ESLint / TypeScript / types:check | aprovados |
| Vitest | 268 testes em 24 arquivos aprovados |
| Build React | aprovado |
| Playwright completo | 184 aprovados; desktop/mobile, SQLite/PostgreSQL, legado/React |
| Imagem Docker | UID10001; HTTP interno, TLS PostgreSQL, allowlist e worker validados |

Não se apresenta essa suíte como reexecutada em 03/12. Hoje foram executadas
as provas públicas e de reinício acima. Alterações deste relatório são documentais.
Revisores independentes Peirce/Erdos examinaram a implementação; Hegel preparou
o validador público, com revisão do arquiteto e execução coordenada.

## Persistência, backup e limites do ambiente

Em 02/12 foi produzido dump nativo PostgreSQL17 de snapshot consistente,
com TLS verify-full: 72908 bytes, SHA256
`07e1613f30ac9597993f67545fa9e484368ee518b37a35eb6fd2ed9cdf2cb6bb`.
Restore efetivo em destino novo/vazio e próprio, comparação de 16 tabelas e
sequências, ACLs, preflight runtime e reinício do destino aprovados.
Inclui 34 leads e 38 revisões humanas artificiais. Não se restaurou a origem.

Em 03/12 o acesso PostgreSQL nativo pelo Windows apresentou timeout e o daemon
Docker Linux estava indisponível. Não foram alterados VPN, DNS, firewall ou
Docker global; causa do timeout permanece desconhecida. A prova de restore
de 02/12 não é apresentada como reexecutada hoje. O reinício real do Render
com catálogo e sessão preservados foi testado separadamente.

## Rollback e pendências neste checkpoint

`6bb0636` é o primeiro artefato conhecido compatível com o ingresso atual e
schema PostgreSQL. Não retornar cegamente ao antigo main/SQLite.
Ensaio pendente: publicar uma revisão exclusivamente documental, comprovar que
o código funcional é idêntico, retornar ao artefato conhecido `6bb0636` e
revalidar saúde/sessão/catálogo. Isso ensaia rollback entre artefatos com código
e schema compatíveis; não prova rollback de mudanças futuras de schema.

Falha crítica requer suspender o serviço; não habilitar operações para contornar
restrições. Backup recuperável e restart não são, isoladamente, rollback de versão.
Dados reais, coleta, R1–R6, Corte 8 e deploy operacional irrestrito seguem bloqueados.

Evidências detalhadas e credenciais artificiais permanecem em diretórios privados
fora do Git; somente resultados sanitizados são distribuídos neste relatório.
