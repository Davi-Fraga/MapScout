export interface paths {
    "/api/v1/exportacoes/previa": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Previa Exportacao
         * @description Consulta filtros e elegibilidade sem gerar texto/cache ou arquivo.
         */
        get: operations["previa_exportacao_api_v1_exportacoes_previa_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/exportacoes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Exportar
         * @description Gera download isolado, com consentimento verificado antes de geracao.
         */
        post: operations["exportar_api_v1_exportacoes_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/leads/{place_id}/abordagem": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Consultar Abordagem
         * @description Consulta somente cache compativel e ancorado, sem gerar ou escrever.
         */
        get: operations["consultar_abordagem_api_v1_leads__place_id__abordagem_get"];
        put?: never;
        /**
         * Gerar Abordagem
         * @description Obtem/gera rascunho atual apenas por acao explicita do usuario.
         */
        post: operations["gerar_abordagem_api_v1_leads__place_id__abordagem_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/login": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Login
         * @description Autentica com as credenciais existentes e estabelece cookie HttpOnly.
         */
        post: operations["login_api_v1_login_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/sessao": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Sessao
         * @description Retorna somente a identidade da sessao validada pelo middleware.
         */
        get: operations["sessao_api_v1_sessao_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/logout": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Logout
         * @description Encerra a sessao atual sem redirecionamento HTML.
         */
        post: operations["logout_api_v1_logout_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/dashboard": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Dashboard
         * @description Consulta metricas existentes sem disparar jobs ou chamadas externas.
         */
        get: operations["dashboard_api_v1_dashboard_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/leads": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Leads
         * @description Filtra leads pela consulta compartilhada com a interface Jinja.
         */
        get: operations["leads_api_v1_leads_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/kanban": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Kanban
         * @description Seleciona uma vez e pagina as seis etapas sem escrita ou geracao.
         */
        get: operations["kanban_api_v1_kanban_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/leads/{place_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Detalhe
         * @description Le apenas dados persistidos e score efetivo, sem gerar abordagem/cache.
         */
        get: operations["detalhe_api_v1_leads__place_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/leads/{place_id}/status": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /**
         * Alterar Status
         * @description Persiste somente o status pelo repositorio existente e retorna o lead.
         */
        patch: operations["alterar_status_api_v1_leads__place_id__status_patch"];
        trace?: never;
    };
    "/api/v1/leads/{place_id}/block": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Bloqueio
         * @description Consulta bloqueio efetivo e identificadores sem gravar ou enriquecer.
         */
        get: operations["bloqueio_api_v1_leads__place_id__block_get"];
        put?: never;
        /**
         * Registrar Bloqueio
         * @description Registra opt-out com a regra e o motivo existentes do painel web.
         */
        post: operations["registrar_bloqueio_api_v1_leads__place_id__block_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/leads/{place_id}/notas": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Notas
         * @description Consulta somente o historico persistido de um lead existente.
         */
        get: operations["notas_api_v1_leads__place_id__notas_get"];
        put?: never;
        /**
         * Adicionar Nota
         * @description Adiciona texto comum com autoria da sessao e timestamp do repositorio.
         */
        post: operations["adicionar_nota_api_v1_leads__place_id__notas_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/oportunidades/cobertura": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Consultar Cobertura
         * @description Consulta o recorte completo ou IDs explicitos, sem detector/escrita.
         */
        get: operations["consultar_cobertura_api_v1_oportunidades_cobertura_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/oportunidades/avaliacoes/lotes/{request_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Recibo
         * @description Reconstrói recibo do autor por leitura exclusiva do SQLite.
         */
        get: operations["recibo_api_v1_oportunidades_avaliacoes_lotes__request_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/oportunidades/avaliacoes/lotes/{request_id}/resolver-pendencia": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Resolver
         * @description Fecha UUID ausente sem cancelar ou iniciar uma execucao.
         */
        post: operations["resolver_api_v1_oportunidades_avaliacoes_lotes__request_id__resolver_pendencia_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/oportunidades/avaliacoes/lotes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Iniciar Lote
         * @description Admite intencao idempotente e agenda no manager unico do processo.
         */
        post: operations["iniciar_lote_api_v1_oportunidades_avaliacoes_lotes_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/oportunidades": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Descoberta
         * @description Consulta catalogo persistido sem avaliar leads nem inicializar rotinas.
         */
        get: operations["descoberta_api_v1_oportunidades_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/leads/{place_id}/oportunidades/historico": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Historico
         * @description Lista oportunidades persistidas, inclusive assessments antigos.
         */
        get: operations["historico_api_v1_leads__place_id__oportunidades_historico_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/oportunidades/{id}/acompanhamento": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Acompanhamento
         * @description Le qualificacao/historico e recibo do usuario sem efeitos colaterais.
         */
        get: operations["acompanhamento_api_v1_oportunidades__id__acompanhamento_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/oportunidades/{id}/revisoes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Revisao
         * @description Registra decisao/correcao/anulacao explicita pela sessao.
         */
        post: operations["revisao_api_v1_oportunidades__id__revisoes_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/oportunidades/{id}/eventos": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Evento
         * @description Registra declaracao comercial sem alterar CRM ou abordagem.
         */
        post: operations["evento_api_v1_oportunidades__id__eventos_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/leads/{place_id}/oportunidades": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Consultar
         * @description Le avaliacao existente sem iniciar processamento.
         */
        get: operations["consultar_api_v1_leads__place_id__oportunidades_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/leads/{place_id}/oportunidades/avaliar": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Executar
         * @description Avalia apenas os dados armazenados, com autor derivado da sessao.
         */
        post: operations["executar_api_v1_leads__place_id__oportunidades_avaliar_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/oportunidades/{id}/abordagem": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Consultar Abordagem
         * @description Le somente cache compativel e ainda permitido.
         */
        get: operations["consultar_abordagem_api_v1_oportunidades__id__abordagem_get"];
        put?: never;
        /**
         * Gerar Abordagem
         * @description Gera explicitamente sob reserva, sem retries ou chamadas externas.
         */
        post: operations["gerar_abordagem_api_v1_oportunidades__id__abordagem_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/leads/{place_id}/relatos": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Lista
         * @description Consulta pontas de necessidades sem avaliar.
         */
        get: operations["lista_api_v1_leads__place_id__relatos_get"];
        put?: never;
        /**
         * Criar
         * @description Registra relato com UUID e autoria da sessao.
         */
        post: operations["criar_api_v1_leads__place_id__relatos_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/leads/{place_id}/relatos/recibos/{request_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Recibo
         * @description Consulta apenas recibo do autor autenticado.
         */
        get: operations["recibo_api_v1_leads__place_id__relatos_recibos__request_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/leads/{place_id}/relatos/recibos/{request_id}/resolver-pendencia": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Resolver
         * @description Fecha admissao ausente atomicamente, sem cancelar registro salvo.
         */
        post: operations["resolver_api_v1_leads__place_id__relatos_recibos__request_id__resolver_pendencia_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/relatos/{id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Detalhe
         * @description Consulta a revisao vigente ou anulacao terminal.
         */
        get: operations["detalhe_api_v1_relatos__id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/relatos/{id}/historico": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Historico
         * @description Consulta revisoes com total SQL incluindo anulacoes.
         */
        get: operations["historico_api_v1_relatos__id__historico_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/relatos/{id}/revisoes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Revisar
         * @description Corrige/anula apenas a ponta vigente sob reserva.
         */
        post: operations["revisar_api_v1_relatos__id__revisoes_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/relatos/{id}/avaliacao": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Avaliacao
         * @description Consulta assessment da revisao exata, inclusive apos resposta perdida.
         */
        get: operations["avaliacao_api_v1_relatos__id__avaliacao_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/relatos/{id}/avaliar": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Avaliar
         * @description Avalia explicitamente sem rede, CRM ou geracao comercial.
         */
        post: operations["avaliar_api_v1_relatos__id__avaliar_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/operacoes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Consultar
         * @description Consulta somente estado, registros e quota, sem gerar trabalho/escritas.
         */
        get: operations["consultar_api_v1_operacoes_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/operacoes/configuracao": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Configuracao
         * @description Consulta cidades locais e zonas recentes sem acessar rede.
         */
        get: operations["configuracao_api_v1_operacoes_configuracao_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/varreduras/{job_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Detalhe
         * @description Consulta registro historico sem reiniciar nem simular progresso perdido.
         */
        get: operations["detalhe_api_v1_varreduras__job_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/varreduras": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Iniciar Varredura
         * @description Inicia varredura existente com quota e exclusao compartilhadas.
         */
        post: operations["iniciar_varredura_api_v1_varreduras_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/enriquecimentos": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Iniciar Enriquecimento
         * @description Inicia apenas o enriquecimento ja existente de leads pendentes.
         */
        post: operations["iniciar_enriquecimento_api_v1_enriquecimentos_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/operacoes/{execucao_id}/cancelamento": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Cancelar
         * @description Solicita cancelamento cooperativo somente da varredura identificada.
         */
        post: operations["cancelar_api_v1_operacoes__execucao_id__cancelamento_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/configuracoes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Configuracoes
         * @description Le apenas valores operacionais permitidos, sem secrets ou escrita.
         */
        get: operations["configuracoes_api_v1_configuracoes_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/automacoes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Automacoes
         * @description Consulta o scheduler existente sem instanciar, iniciar ou registrar.
         */
        get: operations["automacoes_api_v1_automacoes_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/automacoes/{job_id}/executar": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Executar
         * @description Aguarda execucao confirmada; nenhum retry ou alteracao de agendamento.
         */
        post: operations["executar_api_v1_automacoes__job_id__executar_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/partials/leads": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Filtrar Leads Endpoint
         * @description Endpoint HTMX que retorna apenas a tabela de leads filtrada com paginação.
         */
        get: operations["filtrar_leads_endpoint_partials_leads_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/partials/lead/{place_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Detalhar Lead Modal
         * @description Carrega o modal com a auditoria completa, pitches e histórico de anotações.
         */
        get: operations["detalhar_lead_modal_partials_lead__place_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/partials/kanban": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Kanban Endpoint
         * @description Retorna o quadro Kanban com os top leads mais quentes de cada etapa comercial.
         */
        get: operations["kanban_endpoint_partials_kanban_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/lead/{place_id}/status": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Atualizar Status Lead Endpoint
         * @description Atualiza o estágio e devolve o fragmento correspondente ao alvo HTMX.
         */
        post: operations["atualizar_status_lead_endpoint_api_lead__place_id__status_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/leads/{place_id}/status": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Atualizar Status Lead Endpoint
         * @description Atualiza o estágio e devolve o fragmento correspondente ao alvo HTMX.
         */
        post: operations["atualizar_status_lead_endpoint_api_leads__place_id__status_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/leads/{place_id}/notas": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Adicionar Nota Endpoint
         * @description Adiciona anotação de contato e histórico ao lead.
         */
        post: operations["adicionar_nota_endpoint_api_leads__place_id__notas_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/lead/{place_id}/block": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Bloquear Lead Endpoint
         * @description Registra opt-out definitivo do lead e remove da visualização.
         */
        post: operations["bloquear_lead_endpoint_api_lead__place_id__block_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/leads/{place_id}/block": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Bloquear Lead Endpoint
         * @description Registra opt-out definitivo do lead e remove da visualização.
         */
        post: operations["bloquear_lead_endpoint_api_leads__place_id__block_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/exportar": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Exportar Csv Endpoint
         * @description Baixa CSV com cache valido sem gerar abordagens durante o GET.
         */
        get: operations["exportar_csv_endpoint_exportar_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/partials/jobs/status": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Obter Status Job
         * @description Devolve o componente HTML com o progresso do job ativo em tempo real.
         */
        get: operations["obter_status_job_partials_jobs_status_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/favicon.ico": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Favicon Endpoint
         * @description Devolve favicon SVG direto para evitar erros 404 no console.
         */
        get: operations["favicon_endpoint_favicon_ico_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/cidades/busca": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Buscar Cidades Endpoint
         * @description Busca cidades brasileiras por nome e devolve coordenadas geográficas.
         */
        get: operations["buscar_cidades_endpoint_api_cidades_busca_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/geo/deslocamento": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Geo Deslocamento Endpoint
         * @description Calcula novo par lat/lng deslocando centro em km.
         */
        get: operations["geo_deslocamento_endpoint_api_geo_deslocamento_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/partials/modal/varrer": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Modal Nova Varredura
         * @description Retorna o modal de configuração para iniciar uma nova varredura.
         */
        get: operations["modal_nova_varredura_partials_modal_varrer_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/jobs/varrer": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Iniciar Varredura Endpoint
         * @description Dispara uma varredura geográfica em background e devolve o banner de status.
         */
        post: operations["iniciar_varredura_endpoint_api_jobs_varrer_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/jobs/enriquecer": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Iniciar Enriquecimento Endpoint
         * @description Dispara o diagnóstico e enriquecimento de presença digital em background.
         */
        post: operations["iniciar_enriquecimento_endpoint_api_jobs_enriquecer_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/jobs/cancelar": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Cancelar Job Endpoint
         * @description Cancela a tarefa em segundo plano em execução.
         */
        post: operations["cancelar_job_endpoint_api_jobs_cancelar_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/partials/automacoes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Modal Automacoes
         * @description Retorna o modal com as tarefas agendadas e histórico do APScheduler.
         */
        get: operations["modal_automacoes_partials_automacoes_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/automacoes/{job_id}/executar": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Disparar Automacao Endpoint
         * @description Dispara a execução imediata sob demanda de uma rotina do APScheduler.
         */
        post: operations["disparar_automacao_endpoint_api_automacoes__job_id__executar_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/login": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Login Page
         * @description Renderiza a página de login ou redireciona para o painel se já logado.
         */
        get: operations["login_page_login_get"];
        put?: never;
        /**
         * Login Post
         * @description Valida as credenciais enviadas e estabelece a sessão segura.
         */
        post: operations["login_post_login_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/logout": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Logout Confirmacao
         * @description Exibe confirmacao sem alterar a sessao no GET.
         */
        get: operations["logout_confirmacao_logout_get"];
        put?: never;
        /**
         * Logout Endpoint
         * @description Encerra a sessão do usuário limpando o cookie seguro.
         */
        post: operations["logout_endpoint_logout_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/health": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Ping Endpoint
         * @description Endpoint de healthcheck para monitoramento e keep-alive do Render.
         */
        get: operations["ping_endpoint_health_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ping": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Ping Endpoint
         * @description Endpoint de healthcheck para monitoramento e keep-alive do Render.
         */
        get: operations["ping_endpoint_ping_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        /**
         * AbordagemLead
         * @description Rascunho de abordagem comercial personalizada ancorada em dados reais.
         */
        AbordagemLead: {
            /**
             * Gancho Comercial
             * @description A dor central identificada na presença digital da empresa.
             */
            gancho_comercial: string;
            /**
             * Justificativa
             * @description Por que abordar esta empresa, citando campo real.
             */
            justificativa: string;
            /**
             * Mensagem Whatsapp
             * @description Mensagem direta e consultiva para contato no WhatsApp.
             */
            mensagem_whatsapp: string;
            /**
             * Mensagem Email
             * @description E-mail consultivo de diagnóstico rápido (se houver e-mail).
             */
            mensagem_email?: string | null;
        };
        /**
         * AbordagemRequest
         * @description Confirmacao explicita sem prompts, evidencias ou textos do cliente.
         */
        AbordagemRequest: {
            /**
             * Confirmar
             * @constant
             */
            confirmar: true;
        };
        /**
         * AbordagemResponse
         * @description Estado do rascunho atual e link calculado somente para telefone valido.
         */
        AbordagemResponse: {
            /**
             * Estado
             * @enum {string}
             */
            estado: "cache_valido" | "gerada" | "ausente" | "cache_invalido";
            abordagem: components["schemas"]["AbordagemLead"] | null;
            /** Whatsapp Url */
            whatsapp_url: string | null;
        };
        /**
         * AssessmentResponse
         * @description Estado reconstruido do banco, inclusive apos restart.
         */
        AssessmentResponse: {
            /**
             * Estado
             * @enum {string}
             */
            estado: "nunca_avaliado" | "atual" | "obsoleta" | "incompativel";
            /** Id */
            id?: number | null;
            /** Criado Em */
            criado_em?: string | null;
            /** Autor */
            autor?: string | null;
            /** Rules Version */
            rules_version?: string | null;
            /** Snapshot */
            snapshot?: components["schemas"]["AssessmentSnapshot"] | components["schemas"]["HumanProcessSnapshot"] | null;
            /** Oportunidades */
            oportunidades?: components["schemas"]["OpportunityResponse"][];
        };
        /**
         * AssessmentSnapshot
         * @description Decisao pura e evidencias minimas, sem HTML ou dado comercial sensivel.
         */
        AssessmentSnapshot: {
            /**
             * Schema Version
             * @default 1
             * @enum {integer}
             */
            schema_version: 1 | 2 | 3;
            /**
             * Resultado
             * @enum {string}
             */
            resultado: "avaliado" | "insuficiente" | "inconclusivo";
            /** Motivo */
            motivo: string;
            /** Evidencias */
            evidencias: components["schemas"]["Evidence"][];
            /** Limitacoes */
            limitacoes?: string[];
            /** Tipos */
            tipos?: string[];
            /** Familias */
            familias?: {
                [key: string]: string;
            };
        };
        /**
         * AutomacoesResponse
         * @description Estado do processo atual; ausencia de resultado nao prova nunca executado.
         */
        AutomacoesResponse: {
            /** Processo Id */
            processo_id: string;
            /**
             * Scheduler Estado
             * @enum {string}
             */
            scheduler_estado: "executando" | "pausado" | "parado";
            /** Operacao Incompativel */
            operacao_incompativel: boolean;
            /** Rotinas */
            rotinas: components["schemas"]["RotinaResponse"][];
            /**
             * Historico Persistido
             * @constant
             */
            historico_persistido: false;
        };
        /**
         * BatchItemResponse
         * @description Recibo individual persistido, nunca sucesso presumido.
         */
        BatchItemResponse: {
            /** Place Id */
            place_id: string;
            /** Ordem */
            ordem: number;
            /** Estado */
            estado: string;
            /** Assessment Id */
            assessment_id: number | null;
            /** Oportunidades */
            oportunidades: number;
            /** Encerrado Em */
            encerrado_em: string | null;
        };
        /**
         * BatchRequest
         * @description Intencao congelada e confirmada, nunca filtros dinamicos de execucao.
         */
        BatchRequest: {
            /**
             * Confirmar
             * @constant
             */
            confirmar: true;
            /**
             * Request Id
             * Format: uuid
             */
            request_id: string;
            /** Place Ids */
            place_ids: string[];
            /** Hash Previa */
            hash_previa: string;
            /** Rules Version */
            rules_version: string;
        };
        /**
         * BatchResponse
         * @description Execucao persistida do autor autenticado com resultados paginados.
         */
        BatchResponse: {
            /**
             * Request Id
             * Format: uuid
             */
            request_id: string;
            /** Estado */
            estado: string;
            /** Processo Id */
            processo_id: string;
            /** Rules Version */
            rules_version: string;
            /**
             * Iniciado Em
             * Format: date-time
             */
            iniciado_em: string;
            /** Encerrado Em */
            encerrado_em: string | null;
            /** Total */
            total: number;
            /** Resolvidos */
            resolvidos: number;
            /** Contagens */
            contagens: {
                [key: string]: number;
            };
            /** Pagina */
            pagina: number;
            /** Paginas */
            paginas: number;
            /** Items */
            items: components["schemas"]["BatchItemResponse"][];
            /** Leads Alterados */
            leads_alterados?: string[];
            /** Oportunidades Afetadas */
            oportunidades_afetadas?: number[];
        };
        /**
         * BloqueioRequest
         * @description Confirmacao explicita sem identificadores ou motivo arbitrarios.
         */
        BloqueioRequest: {
            /**
             * Confirmar
             * @constant
             */
            confirmar: true;
        };
        /**
         * BloqueioResponse
         * @description Estado efetivo consultado pela mesma regra utilizada na exportacao.
         */
        BloqueioResponse: {
            /** Bloqueado */
            bloqueado: boolean;
            registro: components["schemas"]["RegistroBloqueioResponse"] | null;
            identificadores: components["schemas"]["IdentificadoresBloqueioResponse"];
        };
        /**
         * CidadeResponse
         * @description Coordenadas locais de cidades ja oferecidas pelo formulario legado.
         */
        CidadeResponse: {
            /** Nome */
            nome: string;
            /** Uf */
            uf: string;
            /** Lat */
            lat: number;
            /** Lng */
            lng: number;
        };
        /**
         * CommercialEventRequest
         * @description Resultado declarado, sem funil obrigatorio nem inferencia financeira.
         */
        CommercialEventRequest: {
            /**
             * Request Id
             * Format: uuid
             */
            request_id: string;
            /**
             * Confirmar
             * @constant
             */
            confirmar: true;
            /**
             * Operacao
             * @default registrar
             * @enum {string}
             */
            operacao: "registrar" | "corrigir" | "anular";
            /** Alvo Id */
            alvo_id?: number | null;
            /** Motivo */
            motivo?: string | null;
            /** Observacao */
            observacao?: string | null;
            /** Contexto */
            contexto: string;
            /**
             * Confirmar Historico
             * @default false
             */
            confirmar_historico: boolean;
            /** Tipo */
            tipo?: ("contato_realizado" | "resposta_recebida" | "conversa_comercial" | "proposta_apresentada" | "negocio_fechado" | "oportunidade_perdida") | null;
            /** Canal */
            canal?: ("whatsapp" | "email" | "telefone" | "presencial" | "videoconferencia" | "outro") | null;
        };
        /**
         * ConfiguracaoItemResponse
         * @description Valor nao sensivel e sua origem, sem expor variaveis arbitrarias.
         */
        ConfiguracaoItemResponse: {
            /** Nome */
            nome: string;
            /** Valor */
            valor: number;
            /** Unidade */
            unidade: string;
            /**
             * Origem
             * @enum {string}
             */
            origem: "ambiente" | "padrao" | "codigo";
        };
        /**
         * ConfiguracaoOperacionalResponse
         * @description Cidades e zonas existentes, sem adicionar geocodificacao externa.
         */
        ConfiguracaoOperacionalResponse: {
            /** Cidades */
            cidades: components["schemas"]["CidadeResponse"][];
            /** Zonas */
            zonas: components["schemas"]["ZonaResponse"][];
        };
        /**
         * ConfiguracoesResponse
         * @description Configuracoes existentes, sem endpoint de edicao ou persistencia nova.
         */
        ConfiguracoesResponse: {
            /** Items */
            items: components["schemas"]["ConfiguracaoItemResponse"][];
            /**
             * Editavel
             * @default false
             * @constant
             */
            editavel: false;
            /**
             * Refresh Google
             * @default nao_implementado
             * @constant
             */
            refresh_google: "nao_implementado";
        };
        /**
         * CoverageItem
         * @description Estado observado sem executar detectores.
         */
        CoverageItem: {
            /** Place Id */
            place_id: string;
            /** Nome */
            nome: string;
            /**
             * Estado
             * @enum {string}
             */
            estado: "atual" | "nunca_avaliado" | "obsoleta" | "incompativel";
            /** Bloqueado */
            bloqueado: boolean;
        };
        /**
         * CoverageResponse
         * @description Particoes por lead e limite explicito, sem promessa comercial.
         */
        CoverageResponse: {
            /** Rules Version */
            rules_version: string;
            /** Total */
            total: number;
            /** Ausentes */
            ausentes: string[];
            /** Contagens */
            contagens: {
                [key: string]: number;
            };
            /** Elegiveis */
            elegiveis: {
                [key: string]: number;
            };
            /** Executavel */
            executavel: boolean;
            /**
             * Limite
             * @default 100
             */
            limite: number;
            /** Hash Previa */
            hash_previa: string | null;
            /** Items */
            items: components["schemas"]["CoverageItem"][];
        };
        /**
         * DashboardResponse
         * @description Metricas atuais e cidades disponiveis para os filtros.
         */
        DashboardResponse: {
            /** Total Leads */
            total_leads: number;
            /** Sem Site */
            sem_site: number;
            /** Site Fraco Ou Fora */
            site_fraco_ou_fora: number;
            /** Em Prospeccao */
            em_prospeccao: number;
            /** Cidades */
            cidades: string[];
            /**
             * Refresh Google
             * @default nao_implementado
             * @constant
             */
            refresh_google: "nao_implementado";
        };
        /**
         * DiscoveryFilters
         * @description Filtros autoritativos para COUNT e pagina SQL da mesma selecao.
         */
        DiscoveryFilters: {
            /** Origem Evidencia */
            origem_evidencia?: ("tecnica" | "relato_humano") | null;
            /** Familia */
            familia?: ("revisao_tecnica" | "destino_digital" | "manutencao_tecnica_web" | "sistemas_personalizados" | "automacao_processos" | "integracao_sistemas" | "evolucao_sistema_existente") | null;
            /** Tipo */
            tipo?: ("revisao_link_http404" | "revisao_destino_sem_url" | "revisao_destino_whatsapp" | "revisao_destino_social" | "revisao_destino_agregador" | "revisao_destino_marketplace" | "revisao_destino_subdominio" | "revisao_viewport_mobile" | "levantamento_sistema_sob_medida" | "levantamento_automacao_tarefa" | "levantamento_integracao_fluxo" | "levantamento_manutencao_evolucao") | null;
            /** Servico */
            servico?: ("revisao_link" | "revisao_destino" | "revisao_mobile" | "sistema_personalizado" | "automacao_processo" | "integracao_sistemas" | "manutencao_evolucao") | null;
            /** Qualificacao */
            qualificacao?: ("nao_avaliada" | "sem_decisao_atual" | "confirmada" | "descartada" | "insuficiente") | null;
            /** Proximo Passo */
            proximo_passo?: ("nao_abordar" | "verificar" | "qualificar" | "considerar_abordagem") | null;
            /** Disponibilidade Operacional */
            disponibilidade_operacional?: ("bloqueada" | "suspensa_contexto" | "permitida_pelas_verificacoes_locais") | null;
            /** Evento Declarado */
            evento_declarado?: ("contato_realizado" | "resposta_recebida" | "conversa_comercial" | "proposta_apresentada" | "negocio_fechado" | "oportunidade_perdida") | null;
            /**
             * Estado
             * @default atual
             * @enum {string}
             */
            estado: "atual" | "obsoleta" | "todos";
            /** Busca */
            busca?: string | null;
            /** Cidade */
            cidade?: string | null;
            /**
             * Pagina
             * @default 1
             */
            pagina: number;
            /**
             * Limite
             * @default 25
             */
            limite: number;
            /**
             * Ordenacao
             * @default recentes
             * @enum {string}
             */
            ordenacao: "recentes" | "nome_asc";
        };
        /**
         * DiscoveryItem
         * @description Referencia contextual de uma hipotese, nao autorizacao para contato.
         */
        DiscoveryItem: {
            oportunidade: components["schemas"]["OpportunityResponse"];
            /** Place Id */
            place_id: string;
            /** Nome */
            nome: string;
            /** Cidade */
            cidade: string | null;
            /** Assessment Id */
            assessment_id: number;
            /** Criado Em */
            criado_em: string;
            /** Rules Version */
            rules_version: string;
            /**
             * Origem
             * @default tecnica
             * @enum {string}
             */
            origem: "tecnica" | "relato_humano";
            /**
             * Estado
             * @enum {string}
             */
            estado: "atual" | "obsoleta" | "incompativel";
            /**
             * Qualificacao
             * @enum {string}
             */
            qualificacao: "nao_avaliada" | "sem_decisao_atual" | "confirmada" | "descartada" | "insuficiente";
            /** Motivo */
            motivo: string;
            /** Limitacoes */
            limitacoes: string[];
            qualidade: components["schemas"]["OpportunityQuality"];
        };
        /**
         * DiscoveryResponse
         * @description Totais reais do recorte de oportunidades ja persistidas.
         */
        DiscoveryResponse: {
            filtros: components["schemas"]["DiscoveryFilters"];
            /** Opcoes */
            opcoes: components["schemas"]["OpportunityResponse"][];
            /** Items */
            items: components["schemas"]["DiscoveryItem"][];
            /** Total */
            total: number;
            /** Leads Distintos */
            leads_distintos: number;
            /** Pagina */
            pagina: number;
            /** Paginas */
            paginas: number;
            /** Limite */
            limite: number;
        };
        /**
         * EnriquecimentoRequest
         * @description Enriquecimento manual dos pendentes, sem adicionar modo forcar do CLI.
         */
        EnriquecimentoRequest: {
            /** Limite */
            limite?: number | null;
            /**
             * Concorrencia
             * @default 5
             */
            concorrencia: number;
        };
        /**
         * ErroExecucaoRotinaResponse
         * @description Falha sanitizada com resultado consultavel quando houve tentativa.
         */
        ErroExecucaoRotinaResponse: {
            /** Detail */
            detail: string;
            resultado?: components["schemas"]["ExecucaoRotinaResponse"] | null;
        };
        /**
         * ErroResponse
         * @description Erro de autenticacao, origem ou disponibilidade retornado pela API.
         */
        ErroResponse: {
            /** Detail */
            detail: string;
        };
        /**
         * Evidence
         * @description Referencia a um campo local sem fabricar proveniencia de coleta.
         */
        Evidence: {
            /** Campo */
            campo: string;
            /** Valor */
            valor: boolean | string | number | null;
            /**
             * Origem
             * @default cadastro_local
             * @constant
             */
            origem: "cadastro_local";
            /**
             * Estado
             * @enum {string}
             */
            estado: "registrado" | "desconhecido";
            /** Observado Em */
            observado_em?: string | null;
        };
        /**
         * ExecucaoRotinaResponse
         * @description Identidade, timestamps e resultado nao duravel de uma tentativa.
         */
        ExecucaoRotinaResponse: {
            /** Execucao Id */
            execucao_id: string;
            /** Processo Id */
            processo_id: string;
            /**
             * Rotina Id
             * @enum {string}
             */
            rotina_id: "conformidade_google" | "rechecar_sites_caidos";
            /**
             * Origem
             * @enum {string}
             */
            origem: "manual" | "agendada";
            /**
             * Estado
             * @enum {string}
             */
            estado: "executando" | "concluido" | "parcialmente_concluido" | "ignorado_conflito" | "falhou";
            /**
             * Iniciado Em
             * Format: date-time
             */
            iniciado_em: string;
            /** Encerrado Em */
            encerrado_em: string | null;
            /** Itens Avaliados */
            itens_avaliados: number;
            /** Itens Processados */
            itens_processados: number;
            /** Falhas */
            falhas: number;
            /** Pendencias */
            pendencias: number;
            /** Observacao */
            observacao: ("refresh_pendente" | "sem_pendencias" | "reanalise" | "interrompida" | "falha_interna") | null;
        };
        /**
         * ExecutarRotinaRequest
         * @description Consentimento ligado ao processo observado, sem parametros alteraveis.
         */
        ExecutarRotinaRequest: {
            /**
             * Confirmar
             * @constant
             */
            confirmar: true;
            /** Processo Id */
            processo_id: string;
        };
        /**
         * ExportacaoFiltros
         * @description Mesmos filtros da lista; pagina/limite/ordenacao nao limitam o arquivo.
         */
        ExportacaoFiltros: {
            /** Busca */
            busca?: string | null;
            /** Cidade */
            cidade?: string | null;
            /** Nivel */
            nivel?: number | null;
            status_lead?: components["schemas"]["StatusLead"] | null;
            /**
             * Min Score
             * @default 0
             */
            min_score: number;
            /**
             * Pagina
             * @default 1
             */
            pagina: number;
            /**
             * Limite
             * @default 50
             */
            limite: number;
            /**
             * Ordenacao
             * @default score_desc
             * @enum {string}
             */
            ordenacao: "score_desc" | "nome_asc" | "recentes";
        };
        /**
         * ExportacaoPreviaResponse
         * @description Contagens atuais, sem gerar cache e sem limitar a pagina da lista.
         */
        ExportacaoPreviaResponse: {
            filtros: components["schemas"]["ExportacaoFiltros"];
            /** Elegiveis */
            elegiveis: number;
            /** Bloqueados */
            bloqueados: number;
            /** Com Abordagem */
            com_abordagem: number;
            /** Sem Abordagem */
            sem_abordagem: number;
            /**
             * Escopo
             * @default todos_resultados_filtrados
             * @constant
             */
            escopo: "todos_resultados_filtrados";
            /**
             * Ordenacao Arquivo
             * @default score_desc
             * @constant
             */
            ordenacao_arquivo: "score_desc";
        };
        /**
         * ExportacaoRequest
         * @description Arquivo completo com consentimento separado para geracao faltante.
         */
        ExportacaoRequest: {
            filtros: components["schemas"]["ExportacaoFiltros"];
            /**
             * Formato
             * @enum {string}
             */
            formato: "csv" | "json";
            /**
             * Gerar Abordagens
             * @default false
             */
            gerar_abordagens: boolean;
            /**
             * Max Geracoes
             * @default 0
             */
            max_geracoes: number;
        };
        /**
         * FalhaComercialResponse
         * @description Falha tipada sem dados de excecao ou caminhos internos.
         */
        FalhaComercialResponse: {
            /** Detail */
            detail: string;
            /**
             * Codigo
             * @enum {string}
             */
            codigo: "consentimento_necessario" | "falha_geracao" | "falha_ancoragem";
        };
        /** HTTPValidationError */
        HTTPValidationError: {
            /** Detail */
            detail?: components["schemas"]["ValidationError"][];
        };
        /**
         * HistoricalOpportunities
         * @description Historico de oportunidades existentes do lead.
         */
        HistoricalOpportunities: {
            /** Items */
            items: components["schemas"]["HistoricalOpportunity"][];
            /** Total */
            total: number;
            /** Pagina */
            pagina: number;
            /** Paginas */
            paginas: number;
        };
        /**
         * HistoricalOpportunity
         * @description Referencia paginada para acessar assessments antigos sem heranca.
         */
        HistoricalOpportunity: {
            /** Id */
            id: number;
            /** Assessment Id */
            assessment_id: number;
            /**
             * Criado Em
             * Format: date-time
             */
            criado_em: string;
            /** Atual */
            atual: boolean;
            /**
             * Tipo
             * @default revisao_link_http404
             */
            tipo: string;
        };
        /**
         * HistoryPage
         * @description Pagina independente com total de registros incluindo correcoes.
         */
        HistoryPage: {
            /** Items */
            items: components["schemas"]["HistoryRecord"][];
            /** Total */
            total: number;
            /** Pagina */
            pagina: number;
            /** Paginas */
            paginas: number;
        };
        /**
         * HistoryRecord
         * @description Registro auditavel com raiz logica e atribuicao autoritativa.
         */
        HistoryRecord: {
            /** Id */
            id: number;
            /** Opportunity Id */
            opportunity_id: number;
            /** Assessment Id */
            assessment_id: number;
            /** Place Id */
            place_id: string;
            /**
             * Request Id
             * Format: uuid
             */
            request_id: string;
            /**
             * Operacao
             * @enum {string}
             */
            operacao: "registrar" | "corrigir" | "anular";
            /** Raiz Id */
            raiz_id: number;
            /** Alvo Id */
            alvo_id: number | null;
            /** Decisao */
            decisao?: ("confirmada" | "descartada" | "insuficiente") | null;
            /** Tipo */
            tipo?: ("contato_realizado" | "resposta_recebida" | "conversa_comercial" | "proposta_apresentada" | "negocio_fechado" | "oportunidade_perdida") | null;
            /** Canal */
            canal?: ("whatsapp" | "email" | "telefone" | "presencial" | "videoconferencia" | "outro") | null;
            /** Observacao */
            observacao: string | null;
            /** Motivo */
            motivo: string | null;
            /** Autor */
            autor: string;
            /**
             * Registrado Em
             * Format: date-time
             */
            registrado_em: string;
            /** Contexto */
            contexto: string;
            /** Vigente */
            vigente: boolean;
            /** Historico */
            historico: boolean;
        };
        /**
         * HumanEvidence
         * @description Valor declarado, nunca apresentado como campo observado do cadastro.
         */
        HumanEvidence: {
            /** Campo */
            campo: string;
            /** Valor */
            valor: string | boolean | null;
            /**
             * Origem
             * @default relato_empresa
             * @constant
             */
            origem: "relato_empresa";
            /**
             * Estado
             * @enum {string}
             */
            estado: "registrado" | "desconhecido";
            /** Observado Em */
            observado_em?: string | null;
        };
        /**
         * HumanProcessSnapshot
         * @description Snapshot humano separado dos schemas tecnicos historicos.
         */
        HumanProcessSnapshot: {
            /**
             * Schema Version
             * @default 1
             * @constant
             */
            schema_version: 1;
            /**
             * Origem
             * @default relato_empresa
             * @constant
             */
            origem: "relato_empresa";
            /** Raiz Id */
            raiz_id: number;
            /** Revisao Id */
            revisao_id: number;
            conteudo: components["schemas"]["ProcessContent"];
            /** Autor Relato */
            autor_relato: string;
            /**
             * Registrado Em
             * Format: date-time
             */
            registrado_em: string;
            /**
             * Resultado
             * @enum {string}
             */
            resultado: "avaliado" | "insuficiente" | "inconclusivo";
            /** Motivo */
            motivo: string;
            /** Evidencias */
            evidencias: components["schemas"]["HumanEvidence"][];
            /** Limitacoes */
            limitacoes?: string[];
            /** Tipos */
            tipos?: string[];
            /** Familias */
            familias?: {
                [key: string]: string;
            };
        };
        /**
         * HumanReviewRequest
         * @description Decisao humana, nunca comprovacao automatica de necessidade.
         */
        HumanReviewRequest: {
            /**
             * Request Id
             * Format: uuid
             */
            request_id: string;
            /**
             * Confirmar
             * @constant
             */
            confirmar: true;
            /**
             * Operacao
             * @default registrar
             * @enum {string}
             */
            operacao: "registrar" | "corrigir" | "anular";
            /** Alvo Id */
            alvo_id?: number | null;
            /** Motivo */
            motivo?: string | null;
            /** Observacao */
            observacao?: string | null;
            /** Contexto */
            contexto: string;
            /**
             * Confirmar Historico
             * @default false
             */
            confirmar_historico: boolean;
            /** Decisao */
            decisao?: ("confirmada" | "descartada" | "insuficiente") | null;
        };
        /**
         * IdentificadoresBloqueioResponse
         * @description Identificadores do lead e aplicabilidade do dominio segundo o backend.
         */
        IdentificadoresBloqueioResponse: {
            /** Place Id */
            place_id: string;
            /** Telefone E164 */
            telefone_e164: string | null;
            /** Dominio */
            dominio: string | null;
            /** Dominio Aplicavel */
            dominio_aplicavel: boolean;
        };
        /**
         * KanbanColunaResponse
         * @description Uma das seis etapas comerciais existentes.
         */
        KanbanColunaResponse: {
            /** Items */
            items: components["schemas"]["LeadResponse"][];
            /** Total */
            total: number;
            /** Pagina */
            pagina: number;
            /** Total Paginas */
            total_paginas: number;
            status: components["schemas"]["StatusLead"];
        };
        /**
         * KanbanPaginaResponse
         * @description Pagina reconciliada com o total real do conjunto selecionado.
         */
        KanbanPaginaResponse: {
            /** Items */
            items: components["schemas"]["LeadResponse"][];
            /** Total */
            total: number;
            /** Pagina */
            pagina: number;
            /** Total Paginas */
            total_paginas: number;
        };
        /**
         * KanbanResponse
         * @description Quadro completo em contagens, limitado por pagina apenas nos registros.
         */
        KanbanResponse: {
            /** Colunas */
            colunas: components["schemas"]["KanbanColunaResponse"][];
            inconsistencias: components["schemas"]["KanbanPaginaResponse"];
            /** Total */
            total: number;
            /** Limite */
            limite: number;
            /**
             * Ordenacao
             * @enum {string}
             */
            ordenacao: "score_desc" | "nome_asc" | "recentes";
        };
        /**
         * LeadDetalheResponse
         * @description Auditoria persistida, distinguindo valores registrados dos resolvidos.
         */
        LeadDetalheResponse: {
            /** Place Id */
            place_id: string;
            /** Bloqueado */
            bloqueado: boolean;
            /** Display Name */
            display_name: string;
            /** Cidade */
            cidade: string | null;
            /** Formatted Address */
            formatted_address: string | null;
            /** Website Uri */
            website_uri: string | null;
            /** National Phone Number */
            national_phone_number: string | null;
            /** Rating */
            rating: number | null;
            /** User Rating Count */
            user_rating_count: number | null;
            /** Presence Level */
            presence_level: number | null;
            /** Presence Evidence */
            presence_evidence: string | null;
            /** Status Lead */
            status_lead: string;
            /** Score */
            score: number;
            /**
             * Coletado Em
             * Format: date-time
             */
            coletado_em: string;
            /**
             * Checado Em
             * Format: date-time
             */
            checado_em: string;
            /** Presence Level Registrado */
            presence_level_registrado: number | null;
            /** Score Registrado */
            score_registrado: number | null;
            /** Website Status Code */
            website_status_code: number | null;
            /** Has Ssl */
            has_ssl: boolean | null;
            /** Has Mobile Viewport */
            has_mobile_viewport: boolean | null;
            /** Copyright Year */
            copyright_year: number | null;
            /** Emails */
            emails: string | null;
            /** Instagram Url */
            instagram_url: string | null;
            /** Facebook Url */
            facebook_url: string | null;
            /** Whatsapp Url */
            whatsapp_url: string | null;
            /** Tech Detected */
            tech_detected: string | null;
            /** Enriquecido Em */
            enriquecido_em: string | null;
            /** Business Status */
            business_status: string | null;
            /** Google Maps Uri */
            google_maps_uri: string | null;
            /** Primary Type Display Name */
            primary_type_display_name: string | null;
        };
        /**
         * LeadResponse
         * @description Projecao somente leitura de um lead com score resolvido no backend.
         */
        LeadResponse: {
            /** Place Id */
            place_id: string;
            /** Bloqueado */
            bloqueado: boolean;
            /** Display Name */
            display_name: string;
            /** Cidade */
            cidade: string | null;
            /** Formatted Address */
            formatted_address: string | null;
            /** Website Uri */
            website_uri: string | null;
            /** National Phone Number */
            national_phone_number: string | null;
            /** Rating */
            rating: number | null;
            /** User Rating Count */
            user_rating_count: number | null;
            /** Presence Level */
            presence_level: number | null;
            /** Presence Evidence */
            presence_evidence: string | null;
            /** Status Lead */
            status_lead: string;
            /** Score */
            score: number;
            /**
             * Coletado Em
             * Format: date-time
             */
            coletado_em: string;
            /**
             * Checado Em
             * Format: date-time
             */
            checado_em: string;
        };
        /**
         * LeadsResponse
         * @description Pagina de leads, contagem filtrada e ordenacao efetiva.
         */
        LeadsResponse: {
            /** Items */
            items: components["schemas"]["LeadResponse"][];
            /** Total */
            total: number;
            /** Pagina */
            pagina: number;
            /** Limite */
            limite: number;
            /** Total Paginas */
            total_paginas: number;
            /**
             * Ordenacao
             * @enum {string}
             */
            ordenacao: "score_desc" | "nome_asc" | "recentes";
        };
        /**
         * LoginRequest
         * @description Credenciais enviadas ao login, nunca retornadas ao cliente.
         */
        LoginRequest: {
            /** Usuario */
            usuario: string;
            /** Senha */
            senha: string;
        };
        /**
         * NotaRequest
         * @description Texto comum de nota, sem autoria ou timestamp escolhidos pelo cliente.
         */
        NotaRequest: {
            /** Texto */
            texto: string;
        };
        /**
         * NotaResponse
         * @description Nota persistida com identidade, autoria e instante UTC do backend.
         */
        NotaResponse: {
            /** Id */
            id: number;
            /** Place Id */
            place_id: string;
            /** Autor */
            autor: string;
            /** Texto */
            texto: string;
            /**
             * Criado Em
             * Format: date-time
             */
            criado_em: string;
        };
        /**
         * NotasResponse
         * @description Historico existente em ordem cronologica reversa.
         */
        NotasResponse: {
            /** Items */
            items: components["schemas"]["NotaResponse"][];
        };
        /**
         * OperacaoResponse
         * @description Estado real da ultima operacao em memoria neste processo.
         */
        OperacaoResponse: {
            /** Execucao Id */
            execucao_id: string | null;
            /** Processo Id */
            processo_id: string;
            /** Job Id */
            job_id: number | null;
            /** Tipo */
            tipo: ("varredura" | "enriquecimento" | "avaliacao_local") | null;
            /**
             * Status
             * @enum {string}
             */
            status: "idle" | "running" | "completed" | "partially_completed" | "failed" | "cancelled" | "paused_quota";
            /** Ativa */
            ativa: boolean;
            /** Mensagem */
            mensagem: string;
            /** Progresso Atual */
            progresso_atual: number;
            /** Total */
            total: number;
            /** Porcentagem */
            porcentagem: number;
            /** Detalhes */
            detalhes: {
                [key: string]: string | number;
            };
            /** Iniciado Em */
            iniciado_em: string | null;
            /** Encerrado Em */
            encerrado_em: string | null;
            /** Cancelamento Solicitado */
            cancelamento_solicitado: boolean;
            /** Pode Cancelar */
            pode_cancelar: boolean;
            /** Monitor Ativo */
            monitor_ativo: boolean;
            /** Revisao Dados */
            revisao_dados: number;
            /** Leads Alterados */
            leads_alterados: string[];
            /** Contatos Alterados */
            contatos_alterados: string[];
            /**
             * Revisao Assessments
             * @default 0
             */
            revisao_assessments: number;
            /** Assessments Alterados */
            assessments_alterados?: string[];
            /** Oportunidades Assessments */
            oportunidades_assessments?: number[];
        };
        /**
         * OperacoesResponse
         * @description Operacao em memoria, registros disponiveis e quota da base atual.
         */
        OperacoesResponse: {
            operacao: components["schemas"]["OperacaoResponse"];
            /** Varreduras */
            varreduras: components["schemas"]["VarreduraResponse"][];
            quota: components["schemas"]["QuotaResponse"];
        };
        /**
         * OpportunityApproachResponse
         * @description Estados de cache e elegibilidade da abordagem isolada.
         */
        OpportunityApproachResponse: {
            /**
             * Estado
             * @enum {string}
             */
            estado: "ausente" | "cache_valido" | "cache_invalido" | "gerada" | "obsoleta" | "insuficiente" | "bloqueada";
            abordagem?: components["schemas"]["AbordagemLead"] | null;
            /** Whatsapp Url */
            whatsapp_url?: string | null;
        };
        /**
         * OpportunityQuality
         * @description Projecao efemera e explicavel de uma oportunidade especifica.
         */
        OpportunityQuality: {
            /**
             * Projection Version
             * @default quality-v1
             * @constant
             */
            projection_version: "quality-v1";
            /** Opportunity Id */
            opportunity_id: number;
            /** Assessment Id */
            assessment_id: number;
            /** Contexto */
            contexto: string;
            /**
             * Proximo Passo
             * @enum {string}
             */
            proximo_passo: "nao_abordar" | "verificar" | "qualificar" | "considerar_abordagem";
            /**
             * Disponibilidade Operacional
             * @enum {string}
             */
            disponibilidade_operacional: "bloqueada" | "suspensa_contexto" | "permitida_pelas_verificacoes_locais";
            /**
             * Fonte
             * @enum {string}
             */
            fonte: "cadastro_local" | "relato_empresa";
            /**
             * Estado Contexto
             * @enum {string}
             */
            estado_contexto: "atual" | "obsoleto" | "incompativel";
            /**
             * Completude
             * @enum {string}
             */
            completude: "suficiente_para_hipotese" | "insuficiente" | "inconclusiva" | "desconhecida";
            /**
             * Contradicao
             * @enum {string}
             */
            contradicao: "declarada" | "nao_registrada" | "desconhecida";
            /** Revisao Humana */
            revisao_humana: string;
            /** Revisao Id */
            revisao_id?: number | null;
            /** Bloqueio Id */
            bloqueio_id?: number | null;
            /**
             * Relevancia Servico
             * @enum {string}
             */
            relevancia_servico: "hipotese_tecnica" | "correspondencia_declarada" | "desconhecida";
            /**
             * Viabilidade
             * @default desconhecida
             * @constant
             */
            viabilidade: "desconhecida";
            /**
             * Consentimento
             * @default desconhecido
             * @constant
             */
            consentimento: "desconhecido";
            /**
             * Situacao Externa
             * @default desconhecida
             * @constant
             */
            situacao_externa: "desconhecida";
            /** Eventos */
            eventos?: components["schemas"]["QualityEvent"][];
            /**
             * Possui Eventos Historicos
             * @default false
             */
            possui_eventos_historicos: boolean;
            /** Motivos */
            motivos: components["schemas"]["QualityReason"][];
            /** Limitacoes */
            limitacoes: string[];
            /** Desconhecidos */
            desconhecidos?: string[];
        };
        /**
         * OpportunityResponse
         * @description Hipotese comercial, distinta do fato e da necessidade comprovada.
         */
        OpportunityResponse: {
            /** Id */
            id: number;
            /**
             * Tipo
             * @default revisao_link_http404
             */
            tipo: string;
            /**
             * Familia
             * @default revisao_tecnica
             */
            familia: string;
            /**
             * Servico Id
             * @default revisao_link
             */
            servico_id: string;
            /**
             * Fato
             * @default O cadastro deste lead registra HTTP 404 na analise do site.
             */
            fato: string;
            /**
             * Inferencia
             * @default O destino cadastrado pode justificar uma revisao, a confirmar.
             */
            inferencia: string;
            /**
             * Confianca
             * @default limitada
             * @constant
             */
            confianca: "limitada";
            /**
             * Motivo Confianca
             * @default Sem comprovante da URL analisada ou da situacao atual.
             */
            motivo_confianca: string;
            /**
             * Servico
             * @default Revisao de link ou pagina do site
             */
            servico: string;
        };
        /**
         * ProcessContent
         * @description Sintese minima de uma necessidade, com desconhecidos explicitos.
         */
        ProcessContent: {
            /**
             * Schema Version
             * @default 1
             * @constant
             */
            schema_version: 1;
            /**
             * Origem
             * @default relato_empresa
             * @constant
             */
            origem: "relato_empresa";
            /** Processo */
            processo?: string | null;
            /** Necessidade Relatada */
            necessidade_relatada?: string | null;
            /** Servico Candidato */
            servico_candidato?: ("sistema_personalizado" | "automacao_processo" | "integracao_sistemas" | "manutencao_evolucao") | null;
            /**
             * Canal Fonte
             * @enum {string}
             */
            canal_fonte: "telefone" | "email" | "whatsapp" | "presencial" | "videoconferencia" | "outro";
            /** Relatado Em */
            relatado_em?: string | null;
            /** Ferramentas */
            ferramentas?: string[] | null;
            /** Desconhecidos */
            desconhecidos?: ("escopo" | "frequencia" | "ferramentas" | "viabilidade" | "interesse")[];
            /** Proxima Verificacao */
            proxima_verificacao?: string | null;
            /** Tarefa Repetitiva */
            tarefa_repetitiva?: boolean | null;
            /** Intervencao Manual */
            intervencao_manual?: boolean | null;
            /** Ferramenta Origem */
            ferramenta_origem?: string | null;
            /** Ferramenta Destino */
            ferramenta_destino?: string | null;
            /** Transferencia Ou Retrabalho */
            transferencia_ou_retrabalho?: string | null;
            /** Sistema Existente */
            sistema_existente?: string | null;
            /** Demanda Relatada */
            demanda_relatada?: string | null;
            /** Demanda Recorrente */
            demanda_recorrente?: boolean | null;
            /** Contradicao Identificada */
            contradicao_identificada?: string | null;
        };
        /**
         * ProcessEvaluationRequest
         * @description Avaliacao explicita de uma revisao imutavel.
         */
        ProcessEvaluationRequest: {
            /** Revisao Id */
            revisao_id: number;
            /** Contexto */
            contexto: string;
            /**
             * Confirmar
             * @constant
             */
            confirmar: true;
        };
        /**
         * ProcessPage
         * @description Pagina SQL de raizes ou revisoes, sem avaliar automaticamente.
         */
        ProcessPage: {
            /** Items */
            items: components["schemas"]["ProcessRecord"][];
            /** Total */
            total: number;
            /** Pagina */
            pagina: number;
            /** Paginas */
            paginas: number;
        };
        /**
         * ProcessRecord
         * @description Revisao ou barreira confirmada pelo servidor.
         */
        ProcessRecord: {
            /** Id */
            id: number;
            /** Place Id */
            place_id: string;
            /** Raiz Id */
            raiz_id: number | null;
            /** Alvo Id */
            alvo_id: number | null;
            /**
             * Operacao
             * @enum {string}
             */
            operacao: "registrar" | "corrigir" | "anular" | "nao_admitido";
            /**
             * Request Id
             * Format: uuid
             */
            request_id: string;
            conteudo: components["schemas"]["ProcessContent"] | null;
            /** Motivo */
            motivo: string | null;
            /** Autor */
            autor: string;
            /**
             * Registrado Em
             * Format: date-time
             */
            registrado_em: string;
            /** Contexto */
            contexto: string;
            /** Vigente */
            vigente: boolean;
        };
        /**
         * ProcessRequest
         * @description Intencao idempotente de criacao/correcao/anulacao, com autor no servidor.
         */
        ProcessRequest: {
            /**
             * Request Id
             * Format: uuid
             */
            request_id: string;
            /**
             * Confirmar Declaracao
             * @constant
             */
            confirmar_declaracao: true;
            /**
             * Operacao
             * @default registrar
             * @enum {string}
             */
            operacao: "registrar" | "corrigir" | "anular";
            /** Alvo Id */
            alvo_id?: number | null;
            /** Contexto */
            contexto?: string | null;
            /** Motivo */
            motivo?: string | null;
            conteudo?: components["schemas"]["ProcessContent"] | null;
        };
        /**
         * QualityEvent
         * @description Declaracao vigente, sem inferir ocorrencia, funil ou receita.
         */
        QualityEvent: {
            /** Id */
            id: number;
            /** Tipo */
            tipo: string;
            /** Registrado Em */
            registrado_em: string;
        };
        /**
         * QualityReason
         * @description Motivo escalar com referencias, sem copiar observacoes privadas.
         */
        QualityReason: {
            /** Codigo */
            codigo: string;
            /** Descricao */
            descricao: string;
            /** Referencias */
            referencias?: number[];
        };
        /**
         * QuotaResponse
         * @description Contagem autoritativa do dia UTC e limite configurado.
         */
        QuotaResponse: {
            /** Chamadas Hoje */
            chamadas_hoje: number;
            /** Teto Diario */
            teto_diario: number;
            /** Restantes */
            restantes: number;
            /** Rate Limit Rps */
            rate_limit_rps: number;
            /** Dia Utc */
            dia_utc: string;
        };
        /**
         * RegistroBloqueioResponse
         * @description Registro existente, sem inventar autoria ausente no modelo.
         */
        RegistroBloqueioResponse: {
            /** Id */
            id: number;
            /** Place Id */
            place_id: string | null;
            /** Telefone E164 */
            telefone_e164: string | null;
            /** Dominio */
            dominio: string | null;
            /** Motivo */
            motivo: string;
            /**
             * Data
             * Format: date-time
             */
            data: string;
        };
        /**
         * RotinaResponse
         * @description Registro efetivo separado da execucao e do ultimo resultado em memoria.
         */
        RotinaResponse: {
            /**
             * Id
             * @enum {string}
             */
            id: "conformidade_google" | "rechecar_sites_caidos";
            /** Nome */
            nome: string;
            /** Registrada */
            registrada: boolean;
            /** Pendente Registro */
            pendente_registro: boolean;
            /** Pausada */
            pausada: boolean;
            /** Intervalo Segundos */
            intervalo_segundos: number | null;
            /** Proxima Execucao */
            proxima_execucao: string | null;
            /** Limite */
            limite: number;
            execucao: components["schemas"]["ExecucaoRotinaResponse"] | null;
            ultimo_resultado: components["schemas"]["ExecucaoRotinaResponse"] | null;
        };
        /**
         * SessaoResponse
         * @description Identidade autenticada sem expor o cookie de sessao.
         */
        SessaoResponse: {
            /** Usuario */
            usuario: string;
        };
        /**
         * StatusLead
         * @description Estagios existentes do lead, sem introduzir transicoes comerciais.
         * @enum {string}
         */
        StatusLead: "novo" | "contatado" | "em_conversa" | "proposta" | "fechado" | "perdido";
        /**
         * StatusLeadRequest
         * @description Alteracao explicita de apenas um status ja suportado pelo dominio.
         */
        StatusLeadRequest: {
            status_lead: components["schemas"]["StatusLead"];
        };
        /**
         * TrackingResponse
         * @description Estado derivado de todo o historico, nao apenas da pagina carregada.
         */
        TrackingResponse: {
            /** Opportunity Id */
            opportunity_id: number;
            /** Assessment Id */
            assessment_id: number;
            /** Place Id */
            place_id: string;
            /** Contexto */
            contexto: string;
            /** Atual */
            atual: boolean;
            /** Snapshot */
            snapshot: components["schemas"]["AssessmentSnapshot"] | components["schemas"]["HumanProcessSnapshot"] | null;
            /**
             * Incompatibilidade
             * @default false
             */
            incompatibilidade: boolean;
            qualificacao: components["schemas"]["HistoryRecord"] | null;
            revisoes: components["schemas"]["HistoryPage"];
            eventos: components["schemas"]["HistoryPage"];
            reconciliado?: components["schemas"]["HistoryRecord"] | null;
            qualidade: components["schemas"]["OpportunityQuality"];
        };
        /** ValidationError */
        ValidationError: {
            /** Location */
            loc: (string | number)[];
            /** Message */
            msg: string;
            /** Error Type */
            type: string;
            /** Input */
            input?: unknown;
            /** Context */
            ctx?: Record<string, never>;
        };
        /**
         * VarreduraRequest
         * @description Parametros atuais do formulario com validacao geografica no backend.
         */
        VarreduraRequest: {
            /** Categoria */
            categoria: string;
            /** Cidade */
            cidade: string;
            /** Lat */
            lat?: number | null;
            /** Lng */
            lng?: number | null;
            /**
             * Raio Km
             * @default 5
             */
            raio_km: number;
            /**
             * Passo M
             * @default 1000
             */
            passo_m: number;
        };
        /**
         * VarreduraResponse
         * @description Registro persistido, independente de existir execucao neste processo.
         */
        VarreduraResponse: {
            /** Id */
            id: number;
            /** Query */
            query: string;
            /** Cidade */
            cidade: string;
            /** Estado */
            estado: string;
            /** Total Encontrado */
            total_encontrado: number;
            /** Total Processado */
            total_processado: number;
            /** Iniciado Em */
            iniciado_em: string | null;
            /** Concluido Em */
            concluido_em: string | null;
            /** Execucao Ativa */
            execucao_ativa: boolean;
            /** Erro */
            erro: string | null;
        };
        /**
         * ZonaResponse
         * @description Resumo persistido da memoria geografica ja exibida no legado.
         */
        ZonaResponse: {
            /** Cidade */
            cidade: string;
            /** Categoria */
            categoria: string;
            /** Total Encontrados */
            total_encontrados: number;
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    previa_exportacao_api_v1_exportacoes_previa_get: {
        parameters: {
            query?: {
                busca?: string | null;
                cidade?: string | null;
                nivel?: number | null;
                status_lead?: components["schemas"]["StatusLead"] | null;
                min_score?: number;
                pagina?: number;
                limite?: number;
                ordenacao?: "score_desc" | "nome_asc" | "recentes";
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ExportacaoPreviaResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    exportar_api_v1_exportacoes_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ExportacaoRequest"];
            };
        };
        responses: {
            /** @description Arquivo de leads, sem caminho interno. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/csv": string;
                    "application/json": string;
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FalhaComercialResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FalhaComercialResponse"];
                };
            };
        };
    };
    consultar_abordagem_api_v1_leads__place_id__abordagem_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                place_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AbordagemResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    gerar_abordagem_api_v1_leads__place_id__abordagem_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                place_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AbordagemRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AbordagemResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FalhaComercialResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FalhaComercialResponse"];
                };
            };
        };
    };
    login_api_v1_login_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["LoginRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SessaoResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    sessao_api_v1_sessao_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SessaoResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    logout_api_v1_logout_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    dashboard_api_v1_dashboard_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DashboardResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    leads_api_v1_leads_get: {
        parameters: {
            query?: {
                busca?: string | null;
                cidade?: string | null;
                nivel?: number | null;
                status_lead?: components["schemas"]["StatusLead"] | null;
                min_score?: number;
                pagina?: number;
                limite?: number;
                ordenacao?: "score_desc" | "nome_asc" | "recentes";
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LeadsResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    kanban_api_v1_kanban_get: {
        parameters: {
            query?: {
                busca?: string | null;
                cidade?: string | null;
                nivel?: number | null;
                status_lead?: components["schemas"]["StatusLead"] | null;
                min_score?: number;
                ordenacao?: "score_desc" | "nome_asc" | "recentes";
                limite?: number;
                pagina_novo?: number;
                pagina_contatado?: number;
                pagina_em_conversa?: number;
                pagina_proposta?: number;
                pagina_fechado?: number;
                pagina_perdido?: number;
                pagina_inconsistentes?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["KanbanResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    detalhe_api_v1_leads__place_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                place_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LeadDetalheResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    alterar_status_api_v1_leads__place_id__status_patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                place_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StatusLeadRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LeadDetalheResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    bloqueio_api_v1_leads__place_id__block_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                place_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BloqueioResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    registrar_bloqueio_api_v1_leads__place_id__block_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                place_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["BloqueioRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BloqueioResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    notas_api_v1_leads__place_id__notas_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                place_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["NotasResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    adicionar_nota_api_v1_leads__place_id__notas_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                place_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NotaRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["NotaResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    consultar_cobertura_api_v1_oportunidades_cobertura_get: {
        parameters: {
            query?: {
                busca?: string | null;
                cidade?: string | null;
                nivel?: number | null;
                status_lead?: components["schemas"]["StatusLead"] | null;
                min_score?: number;
                pagina?: number;
                limite?: number;
                ordenacao?: "score_desc" | "nome_asc" | "recentes";
                place_ids?: string[] | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CoverageResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    recibo_api_v1_oportunidades_avaliacoes_lotes__request_id__get: {
        parameters: {
            query?: {
                pagina?: number;
                limite?: number;
            };
            header?: never;
            path: {
                request_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BatchResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    resolver_api_v1_oportunidades_avaliacoes_lotes__request_id__resolver_pendencia_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                request_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["BloqueioRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BatchResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    iniciar_lote_api_v1_oportunidades_avaliacoes_lotes_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["BatchRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BatchResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    descoberta_api_v1_oportunidades_get: {
        parameters: {
            query?: {
                origem_evidencia?: ("tecnica" | "relato_humano") | null;
                familia?: ("revisao_tecnica" | "destino_digital" | "manutencao_tecnica_web" | "sistemas_personalizados" | "automacao_processos" | "integracao_sistemas" | "evolucao_sistema_existente") | null;
                tipo?: ("revisao_link_http404" | "revisao_destino_sem_url" | "revisao_destino_whatsapp" | "revisao_destino_social" | "revisao_destino_agregador" | "revisao_destino_marketplace" | "revisao_destino_subdominio" | "revisao_viewport_mobile" | "levantamento_sistema_sob_medida" | "levantamento_automacao_tarefa" | "levantamento_integracao_fluxo" | "levantamento_manutencao_evolucao") | null;
                servico?: ("revisao_link" | "revisao_destino" | "revisao_mobile" | "sistema_personalizado" | "automacao_processo" | "integracao_sistemas" | "manutencao_evolucao") | null;
                qualificacao?: ("nao_avaliada" | "sem_decisao_atual" | "confirmada" | "descartada" | "insuficiente") | null;
                proximo_passo?: ("nao_abordar" | "verificar" | "qualificar" | "considerar_abordagem") | null;
                disponibilidade_operacional?: ("bloqueada" | "suspensa_contexto" | "permitida_pelas_verificacoes_locais") | null;
                evento_declarado?: ("contato_realizado" | "resposta_recebida" | "conversa_comercial" | "proposta_apresentada" | "negocio_fechado" | "oportunidade_perdida") | null;
                estado?: "atual" | "obsoleta" | "todos";
                busca?: string | null;
                cidade?: string | null;
                pagina?: number;
                limite?: number;
                ordenacao?: "recentes" | "nome_asc";
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DiscoveryResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    historico_api_v1_leads__place_id__oportunidades_historico_get: {
        parameters: {
            query?: {
                pagina?: number;
                tamanho?: number;
            };
            header?: never;
            path: {
                place_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HistoricalOpportunities"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    acompanhamento_api_v1_oportunidades__id__acompanhamento_get: {
        parameters: {
            query?: {
                pagina_revisoes?: number;
                pagina_eventos?: number;
                tamanho?: number;
                request_id?: string | null;
            };
            header?: never;
            path: {
                id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TrackingResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    revisao_api_v1_oportunidades__id__revisoes_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["HumanReviewRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HistoryRecord"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    evento_api_v1_oportunidades__id__eventos_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CommercialEventRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HistoryRecord"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    consultar_api_v1_leads__place_id__oportunidades_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                place_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssessmentResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    executar_api_v1_leads__place_id__oportunidades_avaliar_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                place_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["BloqueioRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssessmentResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    consultar_abordagem_api_v1_oportunidades__id__abordagem_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OpportunityApproachResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    gerar_abordagem_api_v1_oportunidades__id__abordagem_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["BloqueioRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OpportunityApproachResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    lista_api_v1_leads__place_id__relatos_get: {
        parameters: {
            query?: {
                pagina?: number;
                limite?: number;
            };
            header?: never;
            path: {
                place_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProcessPage"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    criar_api_v1_leads__place_id__relatos_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                place_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ProcessRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProcessRecord"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    recibo_api_v1_leads__place_id__relatos_recibos__request_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                place_id: string;
                request_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProcessRecord"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    resolver_api_v1_leads__place_id__relatos_recibos__request_id__resolver_pendencia_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                place_id: string;
                request_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["BloqueioRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProcessRecord"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    detalhe_api_v1_relatos__id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProcessRecord"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    historico_api_v1_relatos__id__historico_get: {
        parameters: {
            query?: {
                pagina?: number;
                limite?: number;
            };
            header?: never;
            path: {
                id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProcessPage"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    revisar_api_v1_relatos__id__revisoes_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ProcessRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProcessRecord"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    avaliacao_api_v1_relatos__id__avaliacao_get: {
        parameters: {
            query?: {
                revisao_id?: number | null;
            };
            header?: never;
            path: {
                id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssessmentResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    avaliar_api_v1_relatos__id__avaliar_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ProcessEvaluationRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssessmentResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    consultar_api_v1_operacoes_get: {
        parameters: {
            query?: {
                limite?: number;
                desde_revisao?: number;
                desde_assessments?: number;
                processo_id?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OperacoesResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    configuracao_api_v1_operacoes_configuracao_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ConfiguracaoOperacionalResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    detalhe_api_v1_varreduras__job_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                job_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["VarreduraResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    iniciar_varredura_api_v1_varreduras_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["VarreduraRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OperacaoResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    iniciar_enriquecimento_api_v1_enriquecimentos_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["EnriquecimentoRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OperacaoResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    cancelar_api_v1_operacoes__execucao_id__cancelamento_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                execucao_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["BloqueioRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OperacaoResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    configuracoes_api_v1_configuracoes_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ConfiguracoesResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    automacoes_api_v1_automacoes_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AutomacoesResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
        };
    };
    executar_api_v1_automacoes__job_id__executar_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                job_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ExecutarRotinaRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ExecucaoRotinaResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroExecucaoRotinaResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErroExecucaoRotinaResponse"];
                };
            };
        };
    };
    filtrar_leads_endpoint_partials_leads_get: {
        parameters: {
            query?: {
                busca?: string | null;
                cidade?: string | null;
                nivel?: number | null;
                status_lead?: components["schemas"]["StatusLead"] | null;
                min_score?: number;
                pagina?: number;
                limite?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/html": string;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    detalhar_lead_modal_partials_lead__place_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                place_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/html": string;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    kanban_endpoint_partials_kanban_get: {
        parameters: {
            query?: {
                busca?: string | null;
                cidade?: string | null;
                nivel?: number | null;
                min_score?: number;
                limite_por_coluna?: number;
                status_lead?: components["schemas"]["StatusLead"] | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/html": string;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    atualizar_status_lead_endpoint_api_lead__place_id__status_post: {
        parameters: {
            query?: {
                status?: string | null;
            };
            header?: never;
            path: {
                place_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/html": string;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    atualizar_status_lead_endpoint_api_leads__place_id__status_post: {
        parameters: {
            query?: {
                status?: string | null;
            };
            header?: never;
            path: {
                place_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/html": string;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    adicionar_nota_endpoint_api_leads__place_id__notas_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                place_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/html": string;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    bloquear_lead_endpoint_api_lead__place_id__block_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                place_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/html": string;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    bloquear_lead_endpoint_api_leads__place_id__block_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                place_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/html": string;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    exportar_csv_endpoint_exportar_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    obter_status_job_partials_jobs_status_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/html": string;
                };
            };
        };
    };
    favicon_endpoint_favicon_ico_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    buscar_cidades_endpoint_api_cidades_busca_get: {
        parameters: {
            query?: {
                q?: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    }[];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    geo_deslocamento_endpoint_api_geo_deslocamento_get: {
        parameters: {
            query: {
                lat: number;
                lng: number;
                direcao: "norte" | "sul" | "leste" | "oeste" | "nordeste" | "noroeste" | "sudeste" | "sudoeste";
                distancia_km?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: number;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    modal_nova_varredura_partials_modal_varrer_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/html": string;
                };
            };
        };
    };
    iniciar_varredura_endpoint_api_jobs_varrer_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/html": string;
                };
            };
        };
    };
    iniciar_enriquecimento_endpoint_api_jobs_enriquecer_post: {
        parameters: {
            query?: {
                limite?: number | null;
                concorrencia?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/html": string;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    cancelar_job_endpoint_api_jobs_cancelar_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/html": string;
                };
            };
        };
    };
    modal_automacoes_partials_automacoes_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/html": string;
                };
            };
        };
    };
    disparar_automacao_endpoint_api_automacoes__job_id__executar_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                job_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/html": string;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    login_page_login_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/html": string;
                };
            };
        };
    };
    login_post_login_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/html": string;
                };
            };
        };
    };
    logout_confirmacao_logout_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    logout_endpoint_logout_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    ping_endpoint_health_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: string;
                    };
                };
            };
        };
    };
    ping_endpoint_ping_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: string;
                    };
                };
            };
        };
    };
}
