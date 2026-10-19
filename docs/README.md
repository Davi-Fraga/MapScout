# Documentacao distribuida

O checkout distribui o guia de [validacao local](DEPLOY_LOCAL.md) e os resumos
tecnicos selecionados para operacoes, Kanban e exportacao/abordagem.

Relatorios de diagnostico do host, evidencias, logs, capturas e manifesto de
execucoes sao preservados privadamente, nao enviados ao Git automaticamente.
O ROADMAP mantem as decisoes historicas e suas referencias locais; documentos
privados citados ali nao sao requisitos para build ou execucao das suites.

Os baselines de equivalencia SQL/Python necessarios aos testes sao codigo em
`tests/reference_quality_catalog.py` e `tests/reference_quality_sql.py`, nao
artefatos privados em docs/evidencias.
