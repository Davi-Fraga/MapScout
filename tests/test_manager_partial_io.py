"""Commits parciais devem publicar apenas os leads realmente salvos."""

import pytest
from sqlalchemy.engine import Engine
from sqlmodel import Session

from mapscout.db.models import Place, agora_utc
from mapscout.db.repo import salvar_place_enriquecido
from mapscout.tasks.manager import TaskManager


async def test_partial_enrichment_notifies_confirmed_commits(
    engine_memoria: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    places = [Place(place_id=f"partial-{i}", display_name="ARTIFICIAL") for i in (1, 2)]
    with Session(engine_memoria) as session:
        for place in places:
            session.add(place)
        session.commit()
        for place in places:
            session.refresh(place)
            session.expunge(place)
    for place in places:
        place.website_status_code = 200
        place.enriquecido_em = agora_utc()

    async def enrich(*args: object, **kwargs: object) -> list[Place]:
        return places

    def save(session: Session, place: Place) -> None:
        if place.place_id == "partial-2":
            raise RuntimeError("ARTIFICIAL: falha apos primeiro commit")
        salvar_place_enriquecido(session, place)

    monkeypatch.setattr("mapscout.tasks.manager.enriquecer_lote", enrich)
    monkeypatch.setattr("mapscout.tasks.manager.salvar_place_enriquecido", save)
    manager = TaskManager()
    manager._reiniciar("enriquecimento")
    await manager._executar_enriquecimento(
        engine=engine_memoria, places=places, concorrencia=1
    )
    with Session(engine_memoria) as session:
        first, second = session.get(Place, "partial-1"), session.get(Place, "partial-2")
        assert first is not None and first.website_status_code == 200
        assert second is not None and second.website_status_code is None
    assert manager.status == "failed"
    assert manager.leads_alterados == {"partial-1"}
    assert manager.revisao_dados == 1
