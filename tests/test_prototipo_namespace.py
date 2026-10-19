"""Fail-closed controller checks, simulated without Docker, WSL or application."""

import json
import subprocess
from typing import Any
from unittest.mock import Mock

import pytest
from scripts.experimento_ab_transporte import Experiment
from scripts.prototipo_namespace import NamespaceProbe


def probe_fixture() -> NamespaceProbe:
    """Build only in-memory state, bypassing all external tool discovery."""
    fixture = Experiment.__new__(Experiment)
    fixture.owner = "00000000-0000-4000-8000-000000000001"
    fixture.env = {}
    fixture.report = {}
    probe = NamespaceProbe.__new__(NamespaceProbe)
    probe.fixture = fixture
    return probe


@pytest.mark.parametrize("comment", [None, "owner=someone-else"])
def test_unverifiable_owner_never_deletes_table(comment: str | None) -> None:
    probe = probe_fixture()
    header: dict[str, Any] = {"family": "inet", "name": probe.table_name()}
    if comment is not None:
        header["comment"] = comment
    probe.identity = Mock(return_value={"sandbox": "artificial"})  # type: ignore[method-assign]
    probe.read = Mock(return_value=json.dumps({"nftables": [{"table": header}]}))  # type: ignore[method-assign]
    mutate = Mock()
    probe.mutate = mutate  # type: ignore[method-assign]

    with pytest.raises(RuntimeError, match="Table ownership mismatch"):
        probe.remove_probe("synthetic-only")

    mutate.assert_not_called()
    assert "table_removed_by_owner" not in probe.fixture.report


@pytest.mark.parametrize("headers", [[], [{"table": {}}, {"table": {}}]])
def test_ambiguous_readback_never_deletes_table(headers: list[Any]) -> None:
    probe = probe_fixture()
    probe.identity = Mock(return_value={})  # type: ignore[method-assign]
    probe.read = Mock(return_value=json.dumps({"nftables": headers}))  # type: ignore[method-assign]
    mutate = Mock()
    probe.mutate = mutate  # type: ignore[method-assign]
    with pytest.raises(RuntimeError, match="Table ownership mismatch"):
        probe.remove_probe("synthetic-only")
    mutate.assert_not_called()


def test_identity_changed_before_mutation_never_invokes_nft() -> None:
    probe = probe_fixture()
    probe.identity = Mock(return_value={"inode": "new"})  # type: ignore[method-assign]
    root = Mock()
    probe.root = root  # type: ignore[method-assign]
    with pytest.raises(RuntimeError, match="Identity mismatch before mutation"):
        probe.mutate("synthetic-only", "fixture batch", {"inode": "old"})
    root.assert_not_called()


def test_identity_changed_after_read_rejects_result() -> None:
    probe = probe_fixture()
    probe.identity = Mock(  # type: ignore[method-assign]
        side_effect=[{"sandbox": "fixture", "inode": "old"}, {"inode": "new"}]
    )
    probe.root = Mock(return_value="untrusted readback")  # type: ignore[method-assign]
    with pytest.raises(RuntimeError, match="Namespace changed during read"):
        probe.read("synthetic-only", "read-command")


def test_failed_batch_does_not_record_verified_installation() -> None:
    probe = probe_fixture()
    probe.identity = Mock(return_value={})  # type: ignore[method-assign]
    probe.mutate = Mock(side_effect=RuntimeError("partial install rejected"))  # type: ignore[method-assign]
    read = Mock()
    probe.read = read  # type: ignore[method-assign]
    with pytest.raises(RuntimeError, match="partial install rejected"):
        probe.install_probe("synthetic-only")
    read.assert_not_called()
    assert "rules_installed" not in probe.fixture.report
    assert "transaction_atomic" not in probe.fixture.report


def test_wsl_sends_exact_utf8_lf_without_shell_or_inherited_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    probe = probe_fixture()
    run = Mock(return_value=subprocess.CompletedProcess([], 0, b"verified\n", b""))
    monkeypatch.setattr(subprocess, "run", run)
    assert probe.wsl("fixture-command", input_text="line1\nline2\n") == "verified"
    args, kwargs = run.call_args
    assert args[0][-1] == "fixture-command"
    assert kwargs["input"] == b"line1\nline2\n"
    assert kwargs["env"] == {}
    assert "shell" not in kwargs
    assert "text" not in kwargs


def test_toolchain_drift_stops_before_namespace_mutation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    probe = probe_fixture()
    docker = Mock(return_value="different-engine")
    probe.fixture.docker = docker  # type: ignore[method-assign]
    wsl = Mock()
    monkeypatch.setattr(NamespaceProbe, "wsl", wsl)
    with pytest.raises(RuntimeError, match="Unexpected Engine version"):
        NamespaceProbe(probe.fixture)
    wsl.assert_not_called()
    docker.assert_called_once_with("version", "--format", "{{.Server.Version}}")
