"""Prepara schema PostgreSQL novo fora do servidor, com confirmacao explicita."""

import argparse
import os

from mapscout.db.session import criar_engine, preparar_postgres_novo


def main() -> None:
    """Exige ambiente exclusivo e schema vazio sem importar a aplicacao web."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-empty-schema", required=True)
    args = parser.parse_args()
    expected = (
        os.environ.get("MAPSCOUT_POSTGRES_REVIEW_DATABASE", "")
        + "/"
        + os.environ.get("MAPSCOUT_POSTGRES_SCHEMA", "")
    )
    if (
        os.environ.get("PYTHON_DOTENV_DISABLED") != "1"
        or args.confirm_empty_schema != expected
        or expected == "/"
    ):
        parser.error("Desabilite dotenv e confirme exatamente BANCO/SCHEMA.")
    engine = criar_engine()
    try:
        preparar_postgres_novo(engine)
    finally:
        engine.dispose()
    print("Schema novo preparado; nenhuma aplicacao, coleta ou rotina iniciada.")


if __name__ == "__main__":
    main()
