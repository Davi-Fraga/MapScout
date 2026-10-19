"""Hipoteses locais selecionadas pelo operador, nunca por NLP ou segmento."""

import json
from datetime import datetime
from typing import Literal

from mapscout.opportunities.process_evidence import (
    HUMAN_RULES_VERSION,
    SERVICES,
    HumanEvidence,
    HumanProcessSnapshot,
    ProcessContent,
    canonical_hash,
)


def process_fingerprint(raiz: int, revisao: int, conteudo: ProcessContent) -> str:
    """Versiona a identidade da revisao mesmo quando o texto retorna a A."""
    return canonical_hash(
        [HUMAN_RULES_VERSION, raiz, revisao, conteudo.model_dump(mode="json")]
    )


def avaliar_processo(
    raiz: int,
    revisao: int,
    conteudo: ProcessContent,
    autor: str,
    registrado_em: datetime,
) -> HumanProcessSnapshot:
    """Avalia somente campos declarados do servico escolhido explicitamente."""
    service = conteudo.servico_candidato
    unknown = not service or not conteudo.processo or not conteudo.necessidade_relatada
    sufficient = not unknown
    if service == "automacao_processo":
        unknown = (
            unknown
            or conteudo.tarefa_repetitiva is None
            or conteudo.intervencao_manual is None
        )
        sufficient = (
            sufficient
            and conteudo.tarefa_repetitiva is True
            and conteudo.intervencao_manual is True
        )
    elif service == "integracao_sistemas":
        unknown = unknown or not all(
            [
                conteudo.ferramenta_origem,
                conteudo.ferramenta_destino,
                conteudo.transferencia_ou_retrabalho,
            ]
        )
        sufficient = sufficient and not unknown
    elif service == "manutencao_evolucao":
        unknown = (
            unknown or not conteudo.sistema_existente or not conteudo.demanda_relatada
        )
        sufficient = sufficient and not unknown
    resultado: Literal["avaliado", "insuficiente", "inconclusivo"] = (
        "inconclusivo"
        if conteudo.contradicao_identificada
        else "insuficiente"
        if unknown
        else "avaliado"
    )
    tipos = (
        [SERVICES[service][1]]
        if service and sufficient and resultado == "avaliado"
        else []
    )
    evidencias = []
    for campo, valor in conteudo.model_dump(
        mode="json", exclude={"schema_version", "origem"}
    ).items():
        if isinstance(valor, list):
            valor = json.dumps(valor, ensure_ascii=False)
        evidencias.append(
            HumanEvidence(
                campo=campo,
                valor=valor,
                estado="desconhecido" if valor is None else "registrado",
            )
        )
    return HumanProcessSnapshot(
        raiz_id=raiz,
        revisao_id=revisao,
        conteudo=conteudo,
        autor_relato=autor,
        registrado_em=registrado_em,
        resultado=resultado,
        evidencias=evidencias,
        tipos=tipos,
        familias={SERVICES[service][0]: resultado} if service else {},
        motivo="Contradicao declarada; verifique o relato."
        if conteudo.contradicao_identificada
        else "Relato incompleto para o servico escolhido."
        if unknown
        else "Hipotese baseada em declaracao manual; verificacao humana necessaria."
        if tipos
        else "Sinal necessario negado no relato; nenhuma hipotese deste tipo.",
    )
