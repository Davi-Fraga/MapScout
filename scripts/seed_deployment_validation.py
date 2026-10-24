"""Dados artificiais somente no banco descartavel do override de validacao."""

import os


def main() -> None:
    """Exige ambiente explicitamente descartavel antes de importar o repositorio."""
    if os.environ.get("DATABASE_URL") != "sqlite:////data/validation-mapscout.db":
        raise RuntimeError(
            "Seed permitido somente no banco /data/validation-mapscout.db"
        )
    if os.environ.get("MAPSCOUT_DEPLOYMENT_VALIDATION") != "1":
        raise RuntimeError("Use somente o override compose.validation.yaml")
    from mapscout.db.models import Place
    from mapscout.db.readiness import validar_banco_preparado
    from mapscout.db.repo import upsert_place
    from mapscout.db.session import abrir_sessao, criar_engine

    engine = criar_engine()
    try:
        validar_banco_preparado(engine)
        with abrir_sessao(engine) as sessao:
            for index in range(30):
                place_id = f"deployment-{index:02d}"
                if sessao.get(Place, place_id) is None:
                    upsert_place(
                        sessao,
                        Place(
                            place_id=place_id,
                            display_name=f"Lead artificial {index:02d}",
                            cidade="Campinas",
                            presence_level=0,
                            score=0,
                        ),
                    )
            if sessao.get(Place, "deployment-validation") is None:
                upsert_place(
                    sessao,
                    Place(
                        place_id="deployment-validation",
                        display_name="Lead artificial de validacao",
                        cidade="Campinas",
                        presence_level=0,
                        score=0,
                    ),
                )
            sessao.commit()
        print("Lead artificial pronto; nenhuma rede externa foi acessada.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
