"""Reserva nativa antes da leitura para as mutacoes transacionais existentes."""

from sqlalchemy import text
from sqlmodel import Session


def reservar_escrita(sessao: Session) -> None:
    """Serializa escritores antes do snapshot, sem criar tabelas ou filas."""
    dialect = sessao.get_bind().dialect.name
    if dialect == "sqlite":
        sessao.execute(text("BEGIN IMMEDIATE"))
    elif dialect == "postgresql":
        if sessao.in_transaction():
            if sessao.new or sessao.dirty or sessao.deleted:
                raise RuntimeError("Reserva exige transacao sem escritas pendentes.")
            # Flushed ORM/Core writes no longer appear in dirty/new/deleted.
            # A read-only transaction has no assigned PostgreSQL xid. Refuse
            # an assigned xid conservatively rather than roll back sent writes.
            xid = sessao.execute(
                text("SELECT pg_current_xact_id_if_assigned()")
            ).scalar_one()
            if xid is not None:
                raise RuntimeError("Reserva exige transacao sem escritas enviadas.")
            # End a prior read snapshot; never discard pending application writes.
            sessao.rollback()
        # LOCK is a utility statement: no MVCC snapshot is fixed before waiting.
        # SELECT pg_advisory_xact_lock would fix a stale REPEATABLE READ snapshot.
        sessao.execute(text("LOCK TABLE places IN SHARE ROW EXCLUSIVE MODE"))
    else:
        raise RuntimeError("Persistencia nao suportada para reserva de escrita.")
