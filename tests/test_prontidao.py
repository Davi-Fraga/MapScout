"""Verificacoes locais de persistencia para preparar a transicao, sem deploy."""

from pathlib import Path

import pytest
from sqlalchemy.exc import OperationalError

from mapscout.db.models import Place
from mapscout.db.repo import (
    adicionar_blocklist,
    adicionar_nota_lead,
    atualizar_status_lead,
    chamadas_hoje,
    esta_bloqueado,
    listar_notas_lead,
    reservar_api_call,
    upsert_place,
)
from mapscout.db.session import abrir_sessao, criar_engine, preparar_banco


def test_sqlite_reaberto_preserva_dados_e_quota(tmp_path: Path) -> None:
    """Reabre arquivo isolado com nova engine, sem depender da memoria anterior."""
    url = f"sqlite:///{(tmp_path / 'isolado.db').as_posix()}"
    engine = criar_engine(url)
    preparar_banco(engine)
    with abrir_sessao(engine) as sessao:
        upsert_place(sessao, Place(place_id="persistido", display_name="Persistido"))
        sessao.commit()
        atualizar_status_lead(sessao, "persistido", "contatado")
        adicionar_nota_lead(sessao, place_id="persistido", texto="Nota", autor="admin")
        adicionar_blocklist(sessao, place_id="persistido", motivo="Teste")
        sessao.commit()
    reservar_api_call(engine, teto=2, field_mask="places.id")
    engine.dispose()
    reaberta = criar_engine(url)
    try:
        preparar_banco(reaberta)
        with abrir_sessao(reaberta) as sessao:
            place = sessao.get(Place, "persistido")
            assert place is not None and place.status_lead == "contatado"
            assert listar_notas_lead(sessao, "persistido")[0].texto == "Nota"
            assert esta_bloqueado(sessao, place) is not None
            assert chamadas_hoje(sessao) == 1
    finally:
        reaberta.dispose()


def test_diretorio_sqlite_deve_existir(tmp_path: Path) -> None:
    """Comprova que provisioning do diretorio nao e feito pela engine."""
    diretorio = tmp_path / "nao_criado"
    engine = criar_engine(f"sqlite:///{(diretorio / 'base.db').as_posix()}")
    try:
        with pytest.raises(OperationalError):
            preparar_banco(engine)
        assert not diretorio.exists()
    finally:
        engine.dispose()
