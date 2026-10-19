"""Incomplete capacity diagnostic, not an enforcement controller or launcher."""

import argparse
import datetime
import json
import re
import subprocess
from pathlib import Path
from typing import Any

from scripts.experimento_ab_transporte import IMAGE, LABEL, Experiment


class NamespaceProbe:
    """Bind administrative reads to an owned Docker sandbox, not a guessed PID."""

    def __init__(self, fixture: Experiment) -> None:
        """Discover and pin the previously investigated local toolchain."""
        self.fixture = fixture
        version = fixture.docker("version", "--format", "{{.Server.Version}}")
        if version != "29.1.3":
            raise RuntimeError("Unexpected Engine version; stop for revalidation")
        self.daemon = self.wsl("pidof", "dockerd").strip()
        if not re.fullmatch(r"[1-9][0-9]*", self.daemon):
            raise RuntimeError("Ambiguous daemon identity")
        self.context = [
            "nsenter",
            "--mount=/proc/" + self.daemon + "/ns/mnt",
            "--pid=/proc/" + self.daemon + "/ns/pid",
            "--root=/proc/" + self.daemon + "/root",
            "--wdns=/",
        ]
        nft = self.root("/usr/sbin/nft", "--version")
        iptables = self.root("/usr/sbin/iptables", "--version")
        if nft != "nftables v1.0.6 (Lester Gooch #5)" or iptables != (
            "iptables v1.8.9 (nf_tables)"
        ):
            raise RuntimeError("Unexpected filtering toolchain")
        fixture.report["toolchain"] = {
            "engine": version,
            "nft": nft,
            "iptables": iptables,
            "kernel": self.root("uname", "-r"),
        }

    def wsl(self, *args: str, input_text: str | None = None) -> str:
        """Run argument vectors without login shells, secrets or metadata eval."""
        result = subprocess.run(
            [
                "wsl.exe",
                "--distribution",
                "docker-desktop",
                "--user",
                "root",
                "--exec",
                *args,
            ],
            env=self.fixture.env,
            input=input_text.encode("utf-8") if input_text is not None else None,
            capture_output=True,
            timeout=30,
            check=False,
        )
        if result.returncode:
            raise RuntimeError(
                (result.stderr or result.stdout)
                .decode("utf-8", errors="replace")
                .strip()
            )
        return result.stdout.decode("utf-8", errors="strict").strip()

    def root(self, *args: str, input_text: str | None = None) -> str:
        """Use the daemon's PID/mount/root view, without entering its network."""
        return self.wsl(*self.context, *args, input_text=input_text)

    def identity(self, name: str) -> dict[str, Any]:
        """Validate owner, image, UID and network inode before namespace access."""
        data = self.fixture.owned("container", name)
        if (
            data["Image"] != self.fixture.report["image_id"]
            or data["Config"]["User"] != "10001:10001"
            or data["HostConfig"]["CapDrop"] != ["ALL"]
            or data["HostConfig"]["CapAdd"]
        ):
            raise RuntimeError("Unexpected workload identity or capabilities")
        sandbox = data["NetworkSettings"]["SandboxKey"]
        pid = str(data["State"]["Pid"])
        if not re.fullmatch(r"/var/run/docker/netns/[a-f0-9]{12,64}", sandbox):
            raise RuntimeError("Invalid sandbox path")
        if not re.fullmatch(r"[1-9][0-9]*", pid) or not data["State"]["Running"]:
            raise RuntimeError("Workload not running")
        inode = self.root("stat", "-Lc", "%i", sandbox)
        if inode != self.root("stat", "-Lc", "%i", "/proc/" + pid + "/ns/net"):
            raise RuntimeError("PID/sandbox mismatch")
        hostname = self.root("cat", "/proc/" + pid + "/root/etc/hostname")
        if hostname != data["Config"]["Hostname"]:
            raise RuntimeError("PID/root hostname mismatch")
        current = self.fixture.owned("container", name)
        if (
            current["State"] != data["State"]
            or current["NetworkSettings"] != data["NetworkSettings"]
        ):
            raise RuntimeError("Identity changed during inspection")
        return {
            "id": data["Id"],
            "name": name,
            "pid": pid,
            "sandbox": sandbox,
            "inode": inode,
            "started_at": data["State"]["StartedAt"],
            "hostname": hostname,
            "networks": data["NetworkSettings"]["Networks"],
        }

    def read(self, name: str, *args: str) -> str:
        """Read only a validated owned namespace and reject concurrent changes."""
        before = self.identity(name)
        output = self.root("/usr/bin/nsenter", "--net=" + before["sandbox"], *args)
        if self.identity(name) != before:
            raise RuntimeError("Namespace changed during read")
        return output

    def table_name(self) -> str:
        """Use only an exclusive alphanumeric table tied to the fixture UUID."""
        return "msprobe_" + self.fixture.owner.replace("-", "")

    def mutate(self, name: str, rules: str, before: dict[str, Any]) -> None:
        """Send a fixture-generated batch only to the same verified namespace."""
        if self.identity(name) != before:
            raise RuntimeError("Identity mismatch before mutation")
        self.root(
            "/usr/bin/nsenter",
            "--net=" + before["sandbox"],
            "/usr/sbin/nft",
            "-f",
            "-",
            input_text=rules,
        )
        if self.identity(name) != before:
            raise RuntimeError("Identity changed during mutation")

    def install_probe(self, name: str) -> None:
        """Install an owned default-drop inet table without changing Docker NAT."""
        identity = self.identity(name)
        table = self.table_name()
        rules = f"""table inet {table} {{
comment "owner={self.fixture.owner}"
counter seen_input {{}}
counter seen_output {{}}
counter seen_forward {{}}
chain input {{
type filter hook input priority 0; policy drop;
counter name seen_input
ct state invalid counter drop
}}
chain output {{
type filter hook output priority -150; policy drop;
counter name seen_output
ct state invalid counter drop
}}
chain forward {{
type filter hook forward priority 0; policy drop;
counter name seen_forward
ct state invalid counter drop
}}
}}
"""
        self.fixture.report["installed_rules"] = rules
        self.mutate(name, rules, identity)
        verified = json.loads(
            self.read(name, "/usr/sbin/nft", "-j", "list", "table", "inet", table)
        )
        self.fixture.report.update(rules_installed=True, table_readback=verified)
        # An invalid second operation must roll back the first in the same batch.
        bad_table = table + "_atomic"
        rejected = False
        try:
            self.mutate(
                name,
                f"add table inet {bad_table}\n"
                f"add rule inet {bad_table} nonexistent counter\n",
                identity,
            )
        except RuntimeError as error:
            self.fixture.report["atomic_error"] = str(error)
            rejected = True
        tables = json.loads(self.read(name, "/usr/sbin/nft", "-j", "list", "tables"))
        self.fixture.report["tables_after_invalid_batch"] = tables
        if not rejected or any(
            item.get("table", {}).get("name") == bad_table
            for item in tables["nftables"]
        ):
            raise RuntimeError("Batch was not rejected atomically")
        self.fixture.report["transaction_atomic"] = True

    def remove_probe(self, name: str) -> None:
        """Delete only the table with the current UUID and matching ownership."""
        identity = self.identity(name)
        table = self.table_name()
        info = json.loads(
            self.read(name, "/usr/sbin/nft", "-j", "list", "table", "inet", table)
        )
        headers = [item["table"] for item in info["nftables"] if "table" in item]
        if (
            len(headers) != 1
            or headers[0].get("comment") != "owner=" + self.fixture.owner
        ):
            raise RuntimeError("Table ownership mismatch")
        self.mutate(name, f"delete table inet {table}\n", identity)
        self.fixture.report["table_removed_by_owner"] = True


def run(config: Path, output: Path) -> Path:
    """Probe an owned sleep-only fixture; never release an application listener."""
    fixture = Experiment(config, output)
    fixture.prefix = "mapscout-ns-" + fixture.owner.replace("-", "")[:12]
    fixture.output = output.resolve() / (fixture.prefix + ".json")
    fixture.report.update(
        prefix=fixture.prefix, scope="synthetic-enforcement-preflight"
    )
    try:
        fixture.report["image_id"] = fixture.docker(
            "image", "inspect", IMAGE, "--format", "{{.Id}}"
        )
        probe = NamespaceProbe(fixture)
        network = fixture.prefix + "-private"
        name = fixture.prefix + "-workload"
        fixture.docker(
            "network",
            "create",
            "--internal",
            "--label",
            LABEL + "=" + fixture.owner,
            network,
        )
        fixture.networks.append(network)
        fixture.docker(
            "container",
            "create",
            "--pull",
            "never",
            "--name",
            name,
            "--label",
            LABEL + "=" + fixture.owner,
            "--network",
            network,
            "--user",
            "10001:10001",
            "--read-only",
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges:true",
            "--dns",
            "127.0.0.1",
            "--entrypoint",
            "/bin/sleep",
            IMAGE,
            "3600",
        )
        fixture.containers.append(name)
        fixture.owned("container", name)
        fixture.docker("container", "start", name)
        fixture.report["identity"] = probe.identity(name)
        fixture.report["ip_forward"] = probe.read(
            name, "cat", "/proc/sys/net/ipv4/ip_forward"
        )
        fixture.report["interfaces"] = json.loads(
            probe.read(name, "/usr/sbin/ip", "-j", "address", "show")
        )
        fixture.report["routes"] = json.loads(
            probe.read(name, "/usr/sbin/ip", "-j", "route", "show")
        )
        fixture.report["ruleset_readonly"] = json.loads(
            probe.read(name, "/usr/sbin/nft", "-j", "list", "ruleset")
        )
        fixture.report["listeners"] = probe.read(name, "cat", "/proc/net/tcp")
        if fixture.report["ip_forward"] == "0":
            fixture.report.update(
                status="NO_GO",
                blocker=(
                    "IPv4 forwarding is disabled; no sysctl change authorized. "
                    "Live FORWARD hook traversal cannot be proved with this fixture."
                ),
                rules_installed=False,
                stopped_at_gate="1-forward-capability",
            )
        else:
            probe.install_probe(name)
            probe.remove_probe(name)
            fixture.report.update(status="CAPACITY_ONLY")
    except Exception as error:
        fixture.report.update(status="ERROR", error=str(error))
        raise
    finally:
        try:
            fixture.clean()
        finally:
            fixture.report["finished_at"] = datetime.datetime.now(
                datetime.UTC
            ).isoformat()
            with fixture.output.open("x", encoding="utf-8") as file:
                json.dump(fixture.report, file, indent=2)
            print(f"Evidence: {fixture.output}")
    return fixture.output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--docker-config", type=Path, required=True)
    parser.add_argument("--output-directory", type=Path, required=True)
    options = parser.parse_args()
    run(options.docker_config, options.output_directory)
