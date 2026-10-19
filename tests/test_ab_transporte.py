"""Ownership checks for the artificial transport experiment, without Docker."""

import json

import pytest
from scripts.experimento_ab_transporte import LABEL, Experiment


def fixture_runner() -> Experiment:
    """Create an in-memory controller without Docker access or private config."""
    runner = Experiment.__new__(Experiment)
    runner.owner = "artificial-owner"
    runner.prefix = "mapscout-ab-artificial"
    runner.containers = []
    runner.networks = []
    runner.report = {"cleanup": []}
    return runner


def test_wrong_owner_never_stops_or_removes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runner = fixture_runner()
    name = runner.prefix + "-a-service"
    runner.containers = [name]
    calls: list[tuple[str, ...]] = []

    def fake_docker(*args: str) -> str:
        calls.append(args)
        assert args == ("container", "inspect", name)
        return json.dumps(
            [{"Name": name, "Config": {"Labels": {LABEL: "other-owner"}}}]
        )

    monkeypatch.setattr(runner, "docker", fake_docker)
    with pytest.raises(RuntimeError, match="Ownership mismatch"):
        runner.clean()
    assert calls == [("container", "inspect", name)]


def test_unexpected_members_never_remove_network(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runner = fixture_runner()
    name = runner.prefix + "-a-network"
    runner.networks = [name]
    calls: list[tuple[str, ...]] = []

    def fake_docker(*args: str) -> str:
        calls.append(args)
        assert args == ("network", "inspect", name)
        return json.dumps(
            [{"Name": name, "Labels": {LABEL: runner.owner}, "Containers": {"x": {}}}]
        )

    monkeypatch.setattr(runner, "docker", fake_docker)
    with pytest.raises(RuntimeError, match="Unexpected network members"):
        runner.clean()
    assert calls == [("network", "inspect", name)]


def test_network_removal_is_preceded_by_exact_ownership_check(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runner = fixture_runner()
    name = runner.prefix + "-b-network"
    runner.networks = [name]
    calls: list[tuple[str, ...]] = []

    def fake_docker(*args: str) -> str:
        calls.append(args)
        if args == ("network", "inspect", name):
            return json.dumps(
                [{"Name": name, "Labels": {LABEL: runner.owner}, "Containers": {}}]
            )
        assert args == ("network", "rm", name)
        return name

    monkeypatch.setattr(runner, "docker", fake_docker)
    runner.clean()
    assert calls == [("network", "inspect", name), ("network", "rm", name)]
    assert runner.networks == []
