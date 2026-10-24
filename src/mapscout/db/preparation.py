"""Preparação explícita de SQLite local, sem importar a aplicação web."""

from __future__ import annotations

import os
import stat
from pathlib import Path, PureWindowsPath

from sqlalchemy import event

from mapscout.db.session import criar_engine, preparar_banco


def _validar_caminho(arquivo: str) -> Path:
    """Recusa caminhos ambíguos, links e diretórios não provisionados."""
    path = Path(arquivo)
    if (
        not path.is_absolute()
        or not path.name
        or ".." in path.parts
        or any(ord(c) < 32 or ord(c) == 127 for c in arquivo)
        or path.anchor.startswith(("//", "\\\\"))
    ):
        raise ValueError("Informe um caminho absoluto local, sem '..' ou controles.")
    if os.name == "nt" and any(
        ":" in part or part.endswith((" ", ".")) or PureWindowsPath(part).is_reserved()
        for part in path.parts[1:]
    ):
        raise ValueError("Nome Windows reservado, ambíguo ou com stream alternativo.")

    current = Path(path.anchor)
    for part in path.parts[1:]:
        current /= part
        try:
            info = current.lstat()
        except FileNotFoundError:
            if current != path:
                raise ValueError(
                    "O diretório de destino deve existir previamente."
                ) from None
            break
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & (
            stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise ValueError("Symlinks, junctions e reparse points não são permitidos.")
        if current != path and not stat.S_ISDIR(info.st_mode):
            raise ValueError("Um componente do destino não é diretório.")
        if current == path and (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1):
            raise ValueError("O destino deve ser arquivo regular com um único vínculo.")
    canonical = path.resolve(strict=False)
    if canonical != path:
        raise ValueError("O caminho mudou durante a validação; operação recusada.")
    return canonical


def preparar_sqlite_explicito(
    arquivo: str,
    *,
    atualizar_existente: bool = False,
    confirmar_arquivo: str | None = None,
) -> Path:
    """Prepara um arquivo identificado explicitamente, preservando recusas.

    Args:
        arquivo: Caminho absoluto local, com diretório previamente existente.
        atualizar_existente: Autoriza preparar um arquivo já existente e offline.
        confirmar_arquivo: Repetição exata do caminho canônico para atualização.

    Returns:
        Caminho canônico do arquivo preparado.

    Raises:
        ValueError: Destino ambíguo, redirecionado ou sem autorização suficiente.
        OSError: Falha de abertura exclusiva, permissões ou acesso ao arquivo.
        SQLAlchemyError: Falha na preparação; o arquivo pode conter mudanças parciais.

    Mantém o descritor aberto até liberar a engine. O_EXCL protege a criação
    concorrente; mode=rw impede recriação implícita pela conexão SQLite. A pasta
    deve ser controlada pelo operador, sem outros processos alterando seu conteúdo.
    Erros não apagam o arquivo nem tentam reverter migrações já confirmadas.
    """
    path = _validar_caminho(arquivo)
    if atualizar_existente:
        if confirmar_arquivo != str(path):
            raise ValueError(
                "Atualização exige --confirmar-arquivo igual ao caminho canônico: "
                f"{path}"
            )
        try:
            original = path.lstat()
        except FileNotFoundError:
            raise ValueError("Atualização exige um arquivo existente.") from None
    else:
        if confirmar_arquivo is not None:
            raise ValueError("--confirmar-arquivo exige --atualizar-existente.")
        original = None

    for suffix in ("-wal", "-shm", "-journal"):
        try:
            path.with_name(path.name + suffix).lstat()
        except FileNotFoundError:
            continue
        raise ValueError(
            "SQLite com WAL/SHM/journal preexistente recusado. "
            "Use um banco offline sem arquivos auxiliares pendentes."
        )

    flags = os.O_RDWR | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    if not atualizar_existente:
        flags |= os.O_CREAT | os.O_EXCL
    descriptor = os.open(path, flags, 0o600)
    try:
        identity = os.fstat(descriptor)
        if original is not None and not os.path.samestat(original, identity):
            raise ValueError("O arquivo foi substituído durante a abertura.")

        def verificar_identidade(*_args: object) -> None:
            _validar_caminho(str(path))
            if not os.path.samestat(identity, path.lstat()):
                raise ValueError("O destino foi substituído; preparação recusada.")

        verificar_identidade()
        # as_uri codifica espaços, %, # e ? sem convertê-los em parâmetros da URL.
        engine = criar_engine(f"sqlite:///{path.as_uri()}?mode=rw&uri=true")
        try:
            event.listen(engine, "do_connect", verificar_identidade)
            event.listen(engine, "connect", verificar_identidade)
            preparar_banco(engine)
        finally:
            engine.dispose()
    finally:
        os.close(descriptor)
    return path
