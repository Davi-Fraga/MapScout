"""Operate ONLY a prepared unique artificial Docker project; preserve evidence."""

import argparse
import datetime
import http.client
import json
import os
import re
import shutil
import ssl
import subprocess
from pathlib import Path
from typing import Any, cast

ROOT = Path(__file__).resolve().parents[1]


class Pilot:
    """Keep every Docker operation scoped to one artificial project."""

    def __init__(self, directory: Path, mode: str | None = None) -> None:
        """Load private run state without reading an operational env file."""
        self.directory = directory.resolve(strict=True)
        self.state = json.loads((self.directory / "state.json").read_text())
        state = self.state
        if state.get("artificial") is not True or not re.fullmatch(
            r"mapscout-piloto-[a-f0-9]{12}", state["project"]
        ):
            raise ValueError("Only a prepared, exclusive artificial project")
        if self.directory.name.startswith("piloto-artificial-") is False:
            raise ValueError("Invalid artificial directory")
        self.mode = mode or state["mode"]
        if self.mode not in {"consulta", "qualificacao"}:
            raise ValueError("Restricted modes only")
        if not re.fullmatch(r"172\.29\.\d{1,3}", state["prefix"]):
            raise ValueError("Invalid private prefix")
        if (
            state["image"] != state["project"] + ":artificial"
            or state["base_image"] != state["project"] + ":base"
        ):
            raise ValueError("Images must belong to this project")
        if Path(state["tls"]).resolve() != self.directory / "tls":
            raise ValueError("TLS must belong to this project")
        docker_config = self.directory / "docker-config"
        if docker_config.is_symlink():
            raise ValueError("Docker config must belong to this artificial project")
        docker_config.mkdir(exist_ok=True)
        config_file = docker_config / "config.json"
        if not config_file.exists():
            # Docker Desktop discovers Compose through a plugin path, not auth data.
            docker_binary = shutil.which("docker")
            config: dict[str, object] = {}
            if os.name == "nt" and docker_binary:
                plugin_dir = Path(docker_binary).parent.parent / "cli-plugins"
                if (plugin_dir / "docker-compose.exe").is_file():
                    config["cliPluginsExtraDirs"] = [str(plugin_dir)]
            with config_file.open("x") as file:
                json.dump(config, file)
        runtime_keys = (
            "PATH",
            "PATHEXT",
            "SYSTEMROOT",
            "WINDIR",
            "COMSPEC",
            "TEMP",
            "TMP",
            "USERPROFILE",
            "LOCALAPPDATA",
            "PROGRAMFILES",
            "PROGRAMFILES(X86)",
            "PROGRAMW6432",
            "APPDATA",
            "HOME",
            "MAPSCOUT_BROWSER_CHANNEL",
        )
        self.env = {
            **{key: os.environ[key] for key in runtime_keys if key in os.environ},
            "DOCKER_CONFIG": str(docker_config),
            "DOCKER_HOST": (
                "npipe:////./pipe/dockerDesktopLinuxEngine"
                if os.name == "nt"
                else "unix:///var/run/docker.sock"
            ),
            "PILOTO_IMAGE": state["image"],
            "PILOTO_MODE": self.mode,
            "PILOTO_SECRET": state["secret"],
            "PILOTO_USERS": state["user"] + ":" + state["password"],
            "PILOTO_PORT": str(state["port"]),
            "PILOTO_PREFIX": state["prefix"],
            "PILOTO_TLS_DIR": state["tls"],
        }
        self.compose = [
            "docker",
            "compose",
            "--env-file",
            str(self.directory / "empty.env"),
            "--project-name",
            state["project"],
            "--file",
            str(ROOT / "deploy/compose.piloto.yaml"),
        ]
        self.evidence: dict[str, Any] = {
            "project": state["project"],
            "mode": self.mode,
            "artificial": True,
        }
        self.ssl = ssl.create_default_context(cafile=str(self.directory / "tls/ca.pem"))

    def command(self, args: list[str]) -> str:
        """Run a project command and retain failures without credentials."""
        result = subprocess.run(
            args,
            cwd=ROOT,
            env=self.env,
            text=True,
            capture_output=True,
            timeout=600,
            check=False,
        )
        if result.returncode:
            error = result.stderr[-2000:]
            for value in (self.state["secret"], self.state["password"]):
                error = error.replace(value, "[REDACTED]")
            raise RuntimeError(f"Command failed ({result.returncode}): {error}")
        return result.stdout.strip()

    def dc(self, *args: str) -> str:
        """Invoke only the independent compose and unique project."""
        return self.command(self.compose + list(args))

    def offline(self, *args: str) -> str:
        """Run an explicit tool with no network or application startup."""
        return self.dc(
            "--profile", "offline", "run", "--rm", "--no-deps", "seed", *args
        )

    def snapshot(self, path: str = "/data/piloto-artificial.sqlite") -> dict[str, Any]:
        """Hash all rows and preserve schema for exact persistence comparisons."""
        return cast(
            dict[str, Any],
            json.loads(self.offline("python", "/app/scripts/piloto_snapshot.py", path)),
        )

    def request(
        self,
        method: str,
        path: str,
        *,
        cookie: str = "",
        headers: dict[str, str] | None = None,
        data: dict[str, Any] | None = None,
    ) -> tuple[int, dict[str, str], str]:
        """Use run-specific CA validation, raw paths and no redirect following."""
        conn = http.client.HTTPSConnection(
            "127.0.0.2", self.state["port"], context=self.ssl, timeout=10
        )
        values = {"Origin": f"https://127.0.0.2:{self.state['port']}"}
        if cookie:
            values["Cookie"] = cookie
        values.update(headers or {})
        body = json.dumps(data) if data is not None else None
        if body:
            values["Content-Type"] = "application/json"
        try:
            conn.request(method, path, body, values)
            response = conn.getresponse()
            return (
                response.status,
                dict(response.getheaders()),
                response.read().decode(),
            )
        finally:
            conn.close()

    def inspect(self) -> None:
        """Check only project container, volume, binding and network identities."""
        ids = self.dc("ps", "--quiet", "backend", "proxy").splitlines()
        if len(ids) != 2:
            raise ValueError("Expected exactly backend and proxy")
        records = []
        for container_id in ids:
            item = json.loads(self.command(["docker", "inspect", container_id]))[0]
            labels = item["Config"]["Labels"]
            if labels.get("com.docker.compose.project") != self.state["project"]:
                raise ValueError("Container ownership mismatch")
            service = labels["com.docker.compose.service"]
            if service == "backend" and (
                "MAPSCOUT_MODO_REVISAO=" + self.mode not in item["Config"]["Env"]
            ):
                raise ValueError("Running backend mode differs; run up with this mode")
            host = item["HostConfig"]
            networks = item["NetworkSettings"]["Networks"]
            if (
                item["Config"]["User"] != "10001:10001"
                or not host["ReadonlyRootfs"]
                or len(networks) != 1
            ):
                raise ValueError("UID/root/network isolation failed")
            if host.get("Dns") != ["127.0.0.1"]:
                raise ValueError("External DNS forwarding must be disabled")
            if (
                host.get("Privileged")
                or host["NetworkMode"] == "host"
                or any(
                    "docker.sock" in mount["Destination"] for mount in item["Mounts"]
                )
            ):
                raise ValueError("Forbidden host access")
            network = next(iter(networks))
            net = json.loads(self.command(["docker", "network", "inspect", network]))[0]
            if not net["Internal"] or not network.startswith(
                self.state["project"] + "_"
            ):
                raise ValueError("Network must be internal and project-owned")
            bindings = host.get("PortBindings") or {}
            if service == "backend" and bindings:
                raise ValueError("Backend must not publish ports")
            if service == "proxy" and bindings != {
                "8443/tcp": [
                    {"HostIp": "127.0.0.2", "HostPort": str(self.state["port"])}
                ]
            }:
                raise ValueError("Unexpected proxy binding")
            mounts = []
            for mount in item["Mounts"]:
                if mount["Type"] == "volume" and not mount["Name"].startswith(
                    self.state["project"] + "_"
                ):
                    raise ValueError("Foreign volume")
                mounts.append(
                    {
                        key: mount.get(key)
                        for key in ("Type", "Name", "Destination", "RW")
                    }
                )
            records.append(
                {
                    "id": container_id,
                    "service": service,
                    "user": item["Config"]["User"],
                    "command": item["Config"]["Cmd"],
                    "networks": list(networks),
                    "ports": bindings,
                    "mounts": mounts,
                }
            )
        self.evidence["containers"] = records
        self.evidence["backend_network_files"] = json.loads(
            self.dc(
                "exec",
                "-T",
                "backend",
                "python",
                "-c",
                "import json,pathlib; print(json.dumps({p:pathlib.Path(p).read_text() "
                "for p in ['/proc/net/route','/proc/net/ipv6_route',"
                "'/etc/resolv.conf']}))",
            )
        )
        self.evidence["permissions"] = self.dc(
            "exec",
            "-T",
            "backend",
            "python",
            "-c",
            "import os,json; print(json.dumps({p:[oct(os.stat(p).st_mode & 0o777),"
            "os.stat(p).st_uid] for p in "
            "['/data','/data/piloto-artificial.sqlite','/backups']}))",
        )
        permissions = json.loads(self.evidence["permissions"])
        if permissions != {
            "/data": ["0o700", 10001],
            "/data/piloto-artificial.sqlite": ["0o600", 10001],
            "/backups": ["0o700", 10001],
        }:
            raise ValueError("Exclusive directory/file permissions failed")

    def check(self) -> None:
        """Exercise allowed reads, denied paths and auth with full DB comparison."""
        self.inspect()
        self.evidence["runtime_inventory"] = json.loads(
            self.dc(
                "exec", "-T", "backend", "python", "/app/scripts/piloto_inventory.py"
            )
        )
        internal = json.loads(
            self.dc(
                "exec",
                "-T",
                "backend",
                "python",
                "-c",
                "import http.client,json; results=[]; "
                "paths=['/api/v1/operacoes','/docs','/api/jobs/varrer']; "
                'exec("for p in paths:\\n '
                "c=http.client.HTTPConnection('127.0.0.1',8000); "
                "c.request('GET',p); r=c.getresponse(); results.append([p,r.status]); "
                'r.read(); c.close()"); print(json.dumps(results))',
            )
        )
        self.evidence["direct_internal_backend"] = internal
        if any(row[1] != 403 for row in internal):
            raise ValueError("Internal backend bypass")
        before = self.snapshot()
        status, _, _ = self.request("GET", "/api/v1/sessao")
        if status != 401:
            raise ValueError("Unauthenticated session must be 401")
        status, headers, _ = self.request(
            "POST",
            "/api/v1/login",
            data={"usuario": self.state["user"], "senha": self.state["password"]},
        )
        if status != 200:
            raise ValueError(f"Artificial login failed: {status}")
        cookie_header = next(
            value for key, value in headers.items() if key.lower() == "set-cookie"
        )
        if (
            not all(
                value in cookie_header.lower()
                for value in ("secure", "httponly", "samesite=")
            )
            or "domain=" in cookie_header.lower()
        ):
            raise ValueError("Expected host-only Secure HttpOnly SameSite cookie")
        cookie = cookie_header.split(";", 1)[0]
        probes = []
        for path in (
            "/api/v1/sessao",
            "/api/v1/oportunidades?cidade=PilotoArtificial",
            "/api/v1/leads/piloto-tech-00",
            "/api/v1/leads/piloto-human-00/relatos",
            "/api/v1/leads/piloto-tech-00/oportunidades/historico",
        ):
            status, _, body = self.request("GET", path, cookie=cookie)
            if status != 200 or "PILOTO_CACHE_NAO_EXPOR" in body:
                raise ValueError(f"Allowed read failed: {path}: {status}")
            probes.append(["GET", path, status])
        denied = [
            ("GET", path)
            for path in (
                "/api/v1/dashboard",
                "/api/v1/operacoes",
                "/api/v1/configuracoes",
                "/api/v1/leads/piloto-tech-00/abordagem",
                "/exportar",
                "/legado",
                "/docs",
                "/openapi.json",
                "/__preview__/catalogo/iniciar",
                "/api/v1//sessao",
                "/api/v1/%73essao",
                "/api/v1/leads/piloto-tech-00%2fnotas",
                "/api/v1/leads/piloto-tech-00%252fnotas",
                "/api/v1/../api/v1/dashboard",
            )
        ]
        denied += [
            (method, "/api/v1/sessao")
            for method in ("HEAD", "OPTIONS", "PUT", "PATCH", "DELETE", "TRACE")
        ]
        denied += [
            ("POST", path)
            for path in (
                "/api/v1/varreduras",
                "/api/v1/leads/piloto-tech-00/oportunidades/avaliar",
                "/api/v1/oportunidades/1/eventos",
                "/api/v1/leads/piloto-tech-00/notas",
                "/api/jobs/varrer",
            )
        ]
        if self.mode == "consulta":
            denied.append(("POST", "/api/v1/oportunidades/1/revisoes"))
        for method, path in denied:
            status, _, _ = self.request(
                method, path, cookie=cookie, data={} if method == "POST" else None
            )
            if status != 403:
                raise ValueError(
                    f"Bypass probe expected 403: {method} {path}: {status}"
                )
            probes.append([method, path, status])
        for name in ("X-Original-URL", "X-Rewrite-URL", "X-HTTP-Method-Override"):
            status, _, _ = self.request(
                "GET",
                "/api/v1/sessao",
                cookie=cookie,
                headers={name: "/api/v1/dashboard"},
            )
            if status != 403:
                raise ValueError(f"Override header accepted: {name}")
        status, _, _ = self.request(
            "POST",
            "/api/v1/logout",
            cookie=cookie,
            headers={"Origin": "https://foreign.invalid"},
            data={},
        )
        if status != 403:
            raise ValueError("Foreign Origin accepted")
        status, _, _ = self.request("POST", "/api/v1/logout", cookie=cookie, data={})
        if status not in (200, 204):
            raise ValueError("Logout failed")
        after = self.snapshot()
        if before != after:
            raise ValueError("Read/denied probe changed full database contents")
        self.evidence.update(probes=probes, snapshot=after, zero_database_change=True)

    def egress(self) -> None:
        """Compare real sentinel reachability with an exclusive positive control."""
        self.inspect()
        self.dc("--profile", "egress", "up", "-d", "--wait", "sentinel")
        container_id = self.dc("ps", "--quiet", "sentinel")
        item = json.loads(self.command(["docker", "inspect", container_id]))[0]
        network = self.state["project"] + "_sentinel_only"
        address = item["NetworkSettings"]["Networks"][network]["IPAddress"]
        control = json.loads(
            self.dc(
                "--profile", "egress", "run", "--rm", "--no-deps", "control", address
            )
        )
        blocked = json.loads(
            self.dc(
                "exec",
                "-T",
                "backend",
                "python",
                "/app/scripts/piloto_probe.py",
                "blocked",
                address,
            )
        )
        self.evidence.update(
            sentinel_address=address,
            positive_control=control,
            backend=blocked,
            ipv6="NOT VALIDATED: IPv4-only sentinel network",
            dns_scope="direct UDP DNS to artificial sentinel; not all resolver paths",
            sentinel_logs=self.dc("logs", "--no-color", "sentinel"),
        )

    def run(self, action: str) -> None:
        """Execute the chosen explicit step without implicit seeding or startup."""
        if action == "config":
            config = json.loads(self.dc("config", "--format", "json"))
            self.evidence["services"] = sorted(config["services"])
            self.evidence["networks"] = config["networks"]
        elif action == "build":
            self.command(
                [
                    "docker",
                    "build",
                    "-t",
                    self.state["image"],
                    "-f",
                    str(ROOT / "deploy/Dockerfile.piloto"),
                    str(ROOT),
                ]
            )
        elif action == "seed":
            if self.dc("ps", "--quiet", "--status", "running", "backend"):
                raise ValueError("Stop this project's backend before OFFLINE seed")
            self.evidence["fixtures"] = json.loads(self.offline())
            self.evidence["snapshot"] = self.snapshot()
        elif action == "up":
            self.dc("up", "-d", "--wait", "backend", "proxy")
            self.inspect()
        elif action == "check":
            self.check()
        elif action == "egress":
            self.egress()
        elif action == "lifespan-refusal":
            before = self.snapshot()
            self.dc("stop", "backend", "proxy")
            result = subprocess.run(
                [
                    *self.compose,
                    "run",
                    "--rm",
                    "--no-deps",
                    "backend",
                    "python",
                    "-m",
                    "uvicorn",
                    "mapscout.web.app:app",
                    "--host",
                    "0.0.0.0",
                    "--port",
                    "8000",
                    "--workers",
                    "1",
                    "--lifespan",
                    "on",
                ],
                cwd=ROOT,
                env=self.env,
                text=True,
                capture_output=True,
                timeout=30,
                check=False,
            )
            output = result.stdout + result.stderr
            self.evidence.update(exit_code=result.returncode, logs=output)
            self.dc("up", "-d", "--wait", "backend", "proxy")
            if (
                result.returncode == 0
                or "Modo de revisao exige lifespan=off." not in output
            ):
                raise ValueError(
                    "Operational lifespan did not fail with expected guard"
                )
            if before != self.snapshot():
                raise ValueError("Lifespan refusal changed database")
            self.evidence.update(
                lifespan_refused=True, exit_code=result.returncode, logs=output
            )
        elif action == "restart":
            before = self.snapshot()
            self.dc("up", "-d", "--force-recreate", "--wait", "backend", "proxy")
            after = self.snapshot()
            if before != after:
                raise ValueError("Database changed across recreation")
            self.inspect()
            self.evidence.update(persisted=True, snapshot=after)
        elif action == "backup-restore":
            self.dc("stop", "backend", "proxy")
            before = self.snapshot()
            suffix = datetime.datetime.now(datetime.UTC).strftime("%Y%m%d%H%M%S%f")
            backup = f"/backups/piloto-backup-{suffix}.sqlite"
            restore = f"/backups/piloto-restored-{suffix}.sqlite"
            self.offline(
                "python",
                "/app/scripts/sqlite_backup.py",
                "backup",
                "--source",
                "/data/piloto-artificial.sqlite",
                "--destination",
                backup,
            )
            self.offline(
                "python",
                "/app/scripts/sqlite_backup.py",
                "restore",
                "--source",
                backup,
                "--destination",
                restore,
                "--application-stopped",
                "--confirm-restore",
                restore,
            )
            if before != self.snapshot(backup) or before != self.snapshot(restore):
                raise ValueError("Full table/schema backup/restore differs")
            self.evidence.update(
                backup=backup,
                restored_new_destination=restore,
                full_schema_and_rows_equal=True,
            )
        elif action == "e2e":
            artifact_stamp = datetime.datetime.now(datetime.UTC).strftime(
                "%Y%m%dT%H%M%S%fZ"
            )
            env = {
                **self.env,
                "MAPSCOUT_PILOTO_URL": f"https://127.0.0.2:{self.state['port']}",
                "MAPSCOUT_PILOTO_MODE": self.mode,
                "MAPSCOUT_PILOTO_USER": self.state["user"],
                "MAPSCOUT_PILOTO_PASSWORD": self.state["password"],
                "MAPSCOUT_PILOTO_SPKI": self.state["spki"],
                "NODE_EXTRA_CA_CERTS": str(self.directory / "tls/ca.pem"),
                "MAPSCOUT_PILOTO_RESULTS_DIR": str(
                    self.directory / f"playwright-{artifact_stamp}-{self.mode}"
                ),
            }
            executable = (
                str(ROOT / "frontend/node_modules/.bin/playwright.cmd")
                if os.name == "nt"
                else str(ROOT / "frontend/node_modules/.bin/playwright")
            )
            result = subprocess.run(
                [executable, "test", "--config", "playwright.piloto.config.ts"],
                cwd=ROOT / "frontend",
                env=env,
                text=True,
                capture_output=True,
                timeout=600,
                check=False,
            )
            self.evidence.update(
                stdout=result.stdout, stderr=result.stderr, returncode=result.returncode
            )
            if result.returncode:
                raise ValueError("Restricted real-stack Playwright failed")
        elif action == "stop":
            self.dc("--profile", "egress", "stop", "backend", "proxy", "sentinel")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action",
        choices=(
            "config",
            "build",
            "seed",
            "up",
            "check",
            "egress",
            "lifespan-refusal",
            "restart",
            "backup-restore",
            "e2e",
            "stop",
        ),
    )
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--mode", choices=("consulta", "qualificacao"))
    args = parser.parse_args()
    pilot = Pilot(args.directory, args.mode)
    try:
        pilot.run(args.action)
        pilot.evidence["result"] = "PASS"
    except Exception as error:
        pilot.evidence.update(result="FAIL", error=str(error))
        raise
    finally:
        stamp = datetime.datetime.now(datetime.UTC).strftime("%Y%m%dT%H%M%S%fZ")
        target = pilot.directory / f"evidence-{stamp}-{args.action}-{pilot.mode}.json"
        target.write_text(json.dumps(pilot.evidence, indent=2, sort_keys=True))
        print(f"Evidence preserved: {target}")
