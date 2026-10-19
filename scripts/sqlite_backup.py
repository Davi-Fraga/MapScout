"""Backup SQLite consistente e restore offline para um destino novo explicito."""

import argparse
import os
import sqlite3
from contextlib import closing
from pathlib import Path


def verificar_integridade(conexao: sqlite3.Connection) -> None:
    """Rejeita bancos que nao passam pelo integrity_check completo do SQLite."""
    if conexao.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("Banco SQLite sem integridade; operacao interrompida.")


def copiar_banco(origem: Path, destino: Path) -> None:
    """Copia pela API SQLite para um arquivo novo, sem sobrescrever existentes."""
    if not origem.is_absolute() or not destino.is_absolute():
        raise ValueError("Origem e destino devem ser caminhos absolutos.")
    origem = origem.resolve(strict=True)
    if destino.is_symlink() or destino.exists():
        raise FileExistsError("Destino ja existe; nenhuma sobrescrita permitida.")
    if not origem.is_file() or not destino.parent.is_dir():
        raise ValueError("Origem deve ser arquivo e diretorio de destino deve existir.")
    if any(
        Path(str(destino) + sufixo).exists() for sufixo in ("-wal", "-shm", "-journal")
    ):
        raise FileExistsError("Destino possui arquivos auxiliares SQLite.")
    with closing(sqlite3.connect(origem.as_uri() + "?mode=ro", uri=True)) as fonte:
        verificar_integridade(fonte)
        fd = os.open(destino, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
        try:
            with closing(sqlite3.connect(destino)) as copia:
                fonte.backup(copia)
                verificar_integridade(copia)
            with destino.open("r+b") as arquivo:
                os.fsync(arquivo.fileno())
        except Exception:
            destino.unlink(missing_ok=True)
            raise


def restaurar_banco(
    origem: Path, destino: Path, *, aplicacao_parada: bool, confirmacao: str
) -> None:
    """Exige confirmacao do destino e parada declarada; nunca restaura por cima."""
    if not aplicacao_parada or confirmacao != str(destino):
        raise ValueError("Pare a aplicacao e confirme exatamente o caminho de destino.")
    copiar_banco(origem, destino)


def main() -> None:
    """Executa backup ou restore sem importar a aplicacao nem inicializar seu banco."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("acao", choices=("backup", "restore"))
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--application-stopped", action="store_true")
    parser.add_argument("--confirm-restore", default="")
    args = parser.parse_args()
    try:
        if args.acao == "restore":
            restaurar_banco(
                args.source,
                args.destination,
                aplicacao_parada=args.application_stopped,
                confirmacao=args.confirm_restore,
            )
        else:
            copiar_banco(args.source, args.destination)
    except (ValueError, OSError, sqlite3.Error) as erro:
        parser.exit(1, f"Operacao recusada: {erro}\n")
    print("Integridade verificada; copia concluida sem sobrescrita.")


if __name__ == "__main__":
    main()
