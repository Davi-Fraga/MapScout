"""Uma unica autoridade estrita para scheduler e alias legado."""

from __future__ import annotations

import pytest

from mapscout.config import automacoes_automaticas, scheduler_ativado


@pytest.mark.parametrize(
    ("canonical", "legacy", "enabled"),
    [
        (None, None, False),
        ("desativado", None, False),
        ("ativado", None, True),
        (None, "habilitadas", True),
        (None, "desabilitadas", False),
        ("ativado", "habilitadas", True),
        ("desativado", "desabilitadas", False),
    ],
)
def test_scheduler_e_alias_compartilham_autoridade(
    canonical: str | None,
    legacy: str | None,
    enabled: bool,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for key, value in (
        ("MAPSCOUT_SCHEDULER", canonical),
        ("MAPSCOUT_AUTOMACOES_AUTOMATICAS", legacy),
    ):
        if value is None:
            monkeypatch.delenv(key, raising=False)
        else:
            monkeypatch.setenv(key, value)
    assert scheduler_ativado() is enabled
    assert automacoes_automaticas() == ("habilitadas" if enabled else "desabilitadas")


@pytest.mark.parametrize(
    ("canonical", "legacy", "error"),
    [
        ("ativado", "desabilitadas", "MAPSCOUT_SCHEDULER.*MAPSCOUT_AUTOMACOES"),
        ("desativado", "habilitadas", "MAPSCOUT_SCHEDULER.*MAPSCOUT_AUTOMACOES"),
        *[
            (value, "desabilitadas", "MAPSCOUT_SCHEDULER")
            for value in (
                "",
                "true",
                "1",
                "ATIVADO",
                "ativado ",
                " habilitadas",
                "desabilitadas",
            )
        ],
        *[
            ("desativado", value, "MAPSCOUT_AUTOMACOES_AUTOMATICAS")
            for value in ("", "false", "0", "HABILITADAS", "desabilitadas ", "ativado")
        ],
    ],
)
def test_ambas_interfaces_recusam_conflito_e_valores_invalidos(
    canonical: str,
    legacy: str,
    error: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("MAPSCOUT_SCHEDULER", canonical)
    monkeypatch.setenv("MAPSCOUT_AUTOMACOES_AUTOMATICAS", legacy)
    for read in (scheduler_ativado, automacoes_automaticas):
        with pytest.raises(ValueError, match=error):
            read()
