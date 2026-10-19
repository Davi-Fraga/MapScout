"""Compare synthetic Docker publication without running MapScout or using secrets."""

import argparse
import datetime
import http.client
import json
import os
import shutil
import socket
import subprocess
import time
import uuid
from pathlib import Path
from typing import Any

IMAGE = (
    "nginx:1.28.0-alpine3.21@sha256:"
    "30f1c0d78e0ad60901648be663a710bdadf19e4c10ac6782c235200619158284"
)
HOST = "127.0.0.2"
PORT = 9443
TARGET = 18080
SUBNET = "172.29.235.0/24"
GATEWAY = "172.29.235.1"
ADDRESS = "172.29.235.2"
LABEL = "mapscout.ab.owner"
MARKER = "MAPSCOUT_AB_TRANSPORT_ONLY"
NGINX = (
    "pid /tmp/nginx.pid; error_log /dev/stderr warn; "
    "events { worker_connections 32; } http { access_log /dev/stdout; "
    "client_body_temp_path /tmp/client; proxy_temp_path /tmp/proxy; "
    "fastcgi_temp_path /tmp/fastcgi; uwsgi_temp_path /tmp/uwsgi; "
    f"scgi_temp_path /tmp/scgi; server {{ listen {ADDRESS}:{TARGET}; "
    f"listen 127.0.0.1:{TARGET}; "
    "location = /artificial { default_type text/plain; "
    f"return 200 '{MARKER}'; "
    "} location / { return 404; } } }"
)


def tcp_host() -> dict[str, Any]:
    """Connect only to the explicitly approved host loopback endpoint."""
    try:
        with socket.create_connection((HOST, PORT), timeout=3):
            return {"connected": True}
    except OSError as error:
        return {
            "connected": False,
            "error_type": type(error).__name__,
            "winerror": getattr(error, "winerror", None),
            "error": str(error),
        }


def http_host(path: str = "/artificial") -> dict[str, Any]:
    """Request the artificial marker without HTTPS, authentication or proxies."""
    conn = http.client.HTTPConnection(HOST, PORT, timeout=3)
    try:
        conn.request("GET", path)
        response = conn.getresponse()
        body = response.read().decode()
        return {
            "status": response.status,
            "body": body,
            "marker_verified": response.status == 200 and body == MARKER,
        }
    except OSError as error:
        return {"marker_verified": False, "error": str(error)}
    finally:
        conn.close()


class Experiment:
    """Own and remove only resources labelled with this unique experiment UUID."""

    def __init__(self, config: Path, output: Path) -> None:
        """Use existing private Docker configuration and new evidence paths."""
        config = config.resolve(strict=True)
        if config.name != "docker-config" or not config.parent.name.startswith(
            "piloto-artificial-"
        ):
            raise ValueError("Only the existing private artificial Docker config")
        root = Path(__file__).resolve().parents[1] / "docs/evidencias"
        output = output.resolve()
        if not output.is_relative_to(root.resolve()):
            raise ValueError("Evidence must stay within the project's docs/evidencias")
        output.mkdir(parents=True, exist_ok=True)
        executable = shutil.which("docker")
        if not executable:
            raise RuntimeError("Docker CLI unavailable")
        self.command = [
            executable,
            "--config",
            str(config),
            "--host",
            "npipe:////./pipe/dockerDesktopLinuxEngine",
        ]
        self.env = {
            key: os.environ[key]
            for key in (
                "PATH",
                "PATHEXT",
                "SYSTEMROOT",
                "WINDIR",
                "COMSPEC",
                "TEMP",
                "TMP",
            )
            if key in os.environ
        }
        self.owner = str(uuid.uuid4())
        self.prefix = "mapscout-ab-" + self.owner.replace("-", "")[:12]
        self.output = output / (self.prefix + ".json")
        self.networks: list[str] = []
        self.containers: list[str] = []
        self.report: dict[str, Any] = {
            "artificial": True,
            "owner": self.owner,
            "prefix": self.prefix,
            "started_at": datetime.datetime.now(datetime.UTC).isoformat(),
            "scenarios": [],
            "cleanup": [],
        }

    def docker(self, *args: str) -> str:
        """Run local Docker commands without inherited credentials or proxies."""
        result = subprocess.run(
            self.command + list(args),
            env=self.env,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        if result.returncode:
            raise RuntimeError(result.stderr.strip())
        if args[:2] == ("container", "logs"):
            return (result.stdout + result.stderr).strip()
        return result.stdout.strip()

    def owned(self, kind: str, identifier: str) -> dict[str, Any]:
        """Validate exact labels and prefix before inspecting destructive targets."""
        data: dict[str, Any] = json.loads(self.docker(kind, "inspect", identifier))[0]
        labels = data["Labels"] if kind == "network" else data["Config"]["Labels"]
        name = data["Name"].lstrip("/")
        if labels.get(LABEL) != self.owner or not name.startswith(self.prefix + "-"):
            raise RuntimeError("Ownership mismatch; refusing to mutate resource")
        return data

    def clean(self) -> None:
        """Remove only this experiment's labelled containers then unused networks."""
        for name in self.containers.copy():
            data = self.owned("container", name)
            if data["State"]["Running"]:
                self.docker("container", "stop", name)
            self.docker("container", "rm", name)
            self.containers.remove(name)
            self.report["cleanup"].append({"container": name, "removed": True})
        for name in self.networks.copy():
            data = self.owned("network", name)
            if data["Containers"]:
                raise RuntimeError("Unexpected network members; refusing removal")
            self.docker("network", "rm", name)
            self.networks.remove(name)
            self.report["cleanup"].append({"network": name, "removed": True})

    def scenario(self, key: str, internal: bool) -> None:
        """Keep image, IPAM, listener and publication constant across network cases."""
        before = tcp_host()
        if before["connected"]:
            raise RuntimeError("Approved port already occupied; refusing interference")
        network = self.prefix + "-" + key + "-network"
        container = self.prefix + "-" + key + "-service"
        create_net = [
            "network",
            "create",
            "--driver",
            "bridge",
            "--subnet",
            SUBNET,
            "--gateway",
            GATEWAY,
            "--label",
            LABEL + "=" + self.owner,
        ]
        if internal:
            create_net.append("--internal")
        create_net.append(network)
        self.docker(*create_net)
        self.networks.append(network)
        create = [
            "container",
            "create",
            "--pull",
            "never",
            "--name",
            container,
            "--label",
            LABEL + "=" + self.owner,
            "--network",
            network,
            "--ip",
            ADDRESS,
            "--publish",
            f"{HOST}:{PORT}:{TARGET}/tcp",
            "--user",
            "10001:10001",
            "--read-only",
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges:true",
            "--dns",
            "127.0.0.1",
            "--tmpfs",
            "/tmp:rw,noexec,nosuid,size=16m,mode=1777",
            "--env",
            "AB_NGINX_CONFIG=" + NGINX,
            "--entrypoint",
            "sh",
            IMAGE,
            "-ec",
            'printf "%s" "$AB_NGINX_CONFIG" > /tmp/nginx.conf; '
            "exec nginx -c /tmp/nginx.conf -g 'daemon off;'",
        ]
        self.docker(*create)
        self.containers.append(container)
        self.owned("container", container)
        self.docker("container", "start", container)
        time.sleep(1)
        internal_body = self.docker(
            "container",
            "exec",
            container,
            "wget",
            "-q",
            "-O",
            "-",
            f"http://127.0.0.1:{TARGET}/artificial",
        )
        if internal_body != MARKER:
            raise RuntimeError("Internal positive control failed")
        data = self.owned("container", container)
        result = {
            "scenario": key,
            "internal_requested": internal,
            "declared_network_command": create_net,
            "declared_container_command": create,
            "image_id": data["Image"],
            "container_id": data["Id"],
            "state": data["State"],
            "port_bindings": data["HostConfig"]["PortBindings"],
            "effective_ports": data["NetworkSettings"]["Ports"],
            "endpoints": data["NetworkSettings"]["Networks"],
            "mounts": data["Mounts"],
            "network": self.owned("network", network),
            "docker_port": self.docker("container", "port", container),
            "listener": self.docker(
                "container", "exec", container, "cat", "/proc/net/tcp"
            ),
            "routes": self.docker(
                "container", "exec", container, "cat", "/proc/net/route"
            ),
            "internal_http": {"marker_verified": True, "body": internal_body},
            "host_before_negative": before,
            "host_tcp": tcp_host(),
            "host_http": http_host(),
            "host_http_unknown_path": http_host("/not-a-marker"),
            "logs": self.docker("container", "logs", container),
        }
        self.report["scenarios"].append(result)
        self.clean()
        after = tcp_host()
        result["host_after_negative"] = after
        if after["connected"]:
            raise RuntimeError("Port remains reachable after own service removal")

    def run(self) -> None:
        """Execute AB then BA to reduce order bias and always preserve evidence."""
        try:
            self.report["engine"] = self.docker(
                "version", "--format", "{{json .Server}}"
            )
            self.report["image_id"] = self.docker(
                "image", "inspect", IMAGE, "--format", "{{.Id}}"
            )
            for key, internal in (
                ("a1", True),
                ("b1", False),
                ("b2", False),
                ("a2", True),
            ):
                self.scenario(key, internal)
            self.report["status"] = "COMPLETED"
        except Exception as error:
            self.report.update(status="FAILED", error=str(error))
            self.report["failed_resources"] = [
                {
                    "name": name,
                    "state": self.owned("container", name)["State"],
                    "logs": self.docker("container", "logs", name),
                }
                for name in self.containers
            ]
            raise
        finally:
            try:
                self.clean()
            except Exception as error:
                self.report["cleanup_error"] = str(error)
                raise
            finally:
                self.report["finished_at"] = datetime.datetime.now(
                    datetime.UTC
                ).isoformat()
                with self.output.open("x", encoding="utf-8") as file:
                    json.dump(self.report, file, indent=2)
                print(f"Evidence: {self.output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--docker-config", type=Path, required=True)
    parser.add_argument("--output-directory", type=Path, required=True)
    parsed = parser.parse_args()
    Experiment(parsed.docker_config, parsed.output_directory).run()
