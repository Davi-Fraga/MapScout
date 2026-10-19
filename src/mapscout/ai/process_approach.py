"""Abordagem deterministica fundamentada exclusivamente no relato vigente."""

from fastapi import HTTPException
from sqlmodel import Session

from mapscout.ai.schemas import AbordagemLead
from mapscout.db.models import LeadOpportunity, OpportunityAssessment, Place, agora_utc
from mapscout.db.process_evidence import human_current
from mapscout.db.repo import esta_bloqueado
from mapscout.opportunities.process_evidence import (
    LIMITS,
    HumanProcessSnapshot,
    canonical_hash,
)
from mapscout.opportunities.process_rules import avaliar_processo
from mapscout.opportunities.schemas import ler_snapshot


def _campos_ancorados(
    place: Place, snapshot: HumanProcessSnapshot
) -> dict[str, str | None]:
    """Define os campos exatos permitidos pela declaracao e seus limites."""
    c = snapshot.conteudo
    data = (
        f" em {c.relatado_em.isoformat()}"
        if c.relatado_em
        else " (data da conversa desconhecida)"
    )
    fato = (
        "Em um relato registrado pelo operador como declaracao da empresa "
        f"por {c.canal_fonte}{data}."
    )
    if c.processo is not None:
        fato += f" Processo relatado: {c.processo}."
    if c.necessidade_relatada is not None:
        fato += f" Necessidade relatada: {c.necessidade_relatada}."
    for label, value in [
        ("Ferramenta de origem", c.ferramenta_origem),
        ("Ferramenta de destino", c.ferramenta_destino),
        ("Transferencia/retrabalho", c.transferencia_ou_retrabalho),
        ("Sistema existente", c.sistema_existente),
        ("Demanda declarada", c.demanda_relatada),
    ]:
        if value is not None:
            fato += f" {label} relatado: {value}."
    if c.demanda_recorrente is True:
        fato += " A recorrencia foi declarada, nao comprovada independentemente."
    limites = " ".join(LIMITS)
    message = (
        f"Ola, equipe da {place.display_name}. {fato} {limites} "
        "Esse fluxo continua assim? Se fizer sentido, podemos verificar qual "
        "solucao e adequada, inclusive alternativas existentes."
    )
    return {
        "gancho_comercial": "Verificacao da necessidade relatada",
        "justificativa": f"{fato} {limites}",
        "mensagem_whatsapp": message,
        "mensagem_email": f"Assunto: Verificacao do processo relatado\n\n{message}"
        if place.emails
        else None,
    }


def texto_humano(place: Place, snapshot: HumanProcessSnapshot) -> AbordagemLead:
    """Cria a abordagem somente na acao POST explicita."""
    return AbordagemLead.model_validate(_campos_ancorados(place, snapshot))


def consultar_abordagem_humana(
    sessao: Session,
    oportunidade: LeadOpportunity,
    assessment: OpportunityAssessment,
    place: Place,
    gerar: bool,
) -> tuple[str, AbordagemLead | None, Place]:
    """Revalida contexto, ancoragem e bloqueio; GET nao cria cache."""
    estado = (
        "obsoleta"
        if not human_current(sessao, assessment)
        else "bloqueada"
        if esta_bloqueado(sessao, place)
        else "ausente"
    )
    if estado == "obsoleta":
        if gerar:
            raise HTTPException(409, "Abordagem obsoleta.")
        return estado, None, place
    snapshot = ler_snapshot(assessment.rules_version, assessment.snapshot_json)
    if (
        not isinstance(snapshot, HumanProcessSnapshot)
        or oportunidade.tipo not in snapshot.tipos
    ):
        estado = "insuficiente"
    if estado != "ausente":
        if gerar:
            raise HTTPException(409, f"Abordagem {estado}.")
        return estado, None, place
    assert isinstance(snapshot, HumanProcessSnapshot)
    if gerar:
        expected = avaliar_processo(
            snapshot.raiz_id,
            snapshot.revisao_id,
            snapshot.conteudo,
            snapshot.autor_relato,
            snapshot.registrado_em,
        )
        if oportunidade.tipo not in expected.tipos:
            raise HTTPException(409, "Relato insuficiente para esta abordagem.")
    if not gerar and not oportunidade.abordagem_json:
        return "ausente", None, place
    digest = canonical_hash(
        [
            "human-approach-v1",
            oportunidade.id,
            assessment.input_hash,
            snapshot.model_dump(mode="json"),
            place.display_name,
            place.emails,
            place.national_phone_number,
        ]
    )
    if oportunidade.abordagem_json:
        try:
            cached = AbordagemLead.model_validate_json(oportunidade.abordagem_json)
            if (
                oportunidade.abordagem_hash == digest
                and cached.model_dump() == _campos_ancorados(place, snapshot)
            ):
                return "cache_valido", cached, place
        except ValueError:
            pass
        estado = "cache_invalido"
    if not gerar:
        return estado, None, place
    canonical = texto_humano(place, snapshot)
    oportunidade.abordagem_json = canonical.model_dump_json()
    oportunidade.abordagem_hash = digest
    oportunidade.abordagem_em = agora_utc()
    sessao.add(oportunidade)
    return "gerada", canonical, place
