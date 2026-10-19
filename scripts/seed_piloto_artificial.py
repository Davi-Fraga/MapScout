"""Explicit OFFLINE artificial fixtures; never imported by the running app."""

import argparse
import json
import os
import sqlite3
from pathlib import Path
from uuid import uuid4


def seed(database: Path, confirmed: bool) -> dict[str, object]:
    """Prepare new synthetic snapshots and histories with production repositories."""
    if not confirmed or os.environ.get("PYTHON_DOTENV_DISABLED") != "1":
        raise ValueError(
            "Explicit artificial confirmation and dotenv disabled required"
        )
    if os.environ.get("MAPSCOUT_MODO_REVISAO", "desativado") != "desativado":
        raise ValueError("Seed is offline, before restricted app startup")
    if (
        not database.is_absolute()
        or not database.name.startswith("piloto-")
        or database.exists()
        or database.is_symlink()
        or not database.parent.is_dir()
    ):
        raise ValueError("Use a NEW absolute piloto- file in a dedicated directory")
    if os.name == "posix":
        os.chmod(database.parent, 0o700)
    fd = os.open(database, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(fd)
    from sqlmodel import select

    from mapscout.db.models import Blocklist, LeadOpportunity, Place
    from mapscout.db.opportunities import avaliar_lead
    from mapscout.db.opportunity_history import (
        consultar_acompanhamento,
        registrar_acompanhamento,
    )
    from mapscout.db.process_evidence import avaliar_relato, salvar_relato
    from mapscout.db.session import abrir_sessao, criar_engine, preparar_banco
    from mapscout.opportunities.process_evidence import (
        ProcessContent,
        ProcessEvaluationRequest,
        ProcessRequest,
    )
    from mapscout.opportunities.qualification import HumanReviewRequest

    engine = criar_engine(f"sqlite:///{database.as_posix()}")
    manifest: dict[str, object] = {"artificial": True, "technical": [], "human": []}
    try:
        preparar_banco(engine)
        with abrir_sessao(engine) as session:
            technical = []
            for index in range(32):
                place_id = f"piloto-tech-{index:02}"
                place = Place(
                    place_id=place_id,
                    display_name=f"ARTIFICIAL Tecnico {index:02}",
                    cidade="PilotoArtificial",
                    presence_level=0,
                    score=0,
                )
                session.add(place)
                session.commit()
                assessment = avaliar_lead(session, place_id, "seed-artificial")
                assert assessment.oportunidades
                opportunity = assessment.oportunidades[0].id
                tracking = consultar_acompanhamento(
                    session, opportunity, "seed-artificial"
                )
                registrar_acompanhamento(
                    session,
                    opportunity,
                    "seed-artificial",
                    HumanReviewRequest(
                        request_id=uuid4(),
                        confirmar=True,
                        contexto=tracking.contexto,
                        decisao="insuficiente",
                        observacao="Revisao artificial offline",
                    ),
                )
                if index == 1:
                    place.website_uri = "https://piloto.invalid/antigo"
                    session.add(place)
                if index == 2:
                    session.add(
                        Blocklist(place_id=place_id, motivo="Bloqueio artificial")
                    )
                session.commit()
                technical.append({"place_id": place_id, "opportunity_id": opportunity})
            manifest["technical"] = technical
            human = []
            for index in range(2):
                place_id = f"piloto-human-{index:02}"
                session.add(
                    Place(
                        place_id=place_id,
                        display_name=f"ARTIFICIAL Humano {index:02}",
                        cidade="PilotoArtificial",
                        score=0,
                    )
                )
                session.commit()
                content = ProcessContent(
                    processo="Registro artificial de pedidos",
                    necessidade_relatada=(
                        "<script>window.pilotoXss=true</script> Consolidacao artificial"
                    ),
                    canal_fonte="outro",
                    servico_candidato="sistema_personalizado",
                )
                record = salvar_relato(
                    session,
                    place_id,
                    "seed-artificial",
                    ProcessRequest(
                        request_id=uuid4(), confirmar_declaracao=True, conteudo=content
                    ),
                )
                assert record.raiz_id is not None
                assessment = avaliar_relato(
                    session,
                    record.raiz_id,
                    "seed-artificial",
                    ProcessEvaluationRequest(
                        revisao_id=record.id, contexto=record.contexto, confirmar=True
                    ),
                )
                assert assessment.oportunidades
                if index == 1:
                    salvar_relato(
                        session,
                        place_id,
                        "seed-artificial",
                        ProcessRequest(
                            request_id=uuid4(),
                            confirmar_declaracao=True,
                            operacao="corrigir",
                            alvo_id=record.id,
                            contexto=record.contexto,
                            motivo="Atualizacao artificial sem reavaliar",
                            conteudo=content.model_copy(
                                update={"processo": "Processo artificial alterado"}
                            ),
                        ),
                        record.raiz_id,
                    )
                human.append(
                    {
                        "place_id": place_id,
                        "opportunity_id": assessment.oportunidades[0].id,
                        "root_id": record.raiz_id,
                    }
                )
            manifest["human"] = human
            for item in session.exec(select(LeadOpportunity)).all():
                item.abordagem_json = '{"mensagem":"PILOTO_CACHE_NAO_EXPOR"}'
                session.add(item)
            session.commit()
        with sqlite3.connect(database) as connection:
            if (
                connection.execute("PRAGMA integrity_check").fetchall() != [("ok",)]
                or connection.execute("PRAGMA foreign_key_check").fetchall()
            ):
                raise ValueError("Fixture integrity/FK failed")
    finally:
        engine.dispose()
    os.chmod(database, 0o600)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--confirm-artificial", action="store_true")
    args = parser.parse_args()
    print(json.dumps(seed(args.database, args.confirm_artificial), sort_keys=True))
