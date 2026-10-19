"""Inventory effective runtime routes in a prepared artificial restricted backend."""

import json
import os
from pathlib import Path

from starlette.routing import Mount


def inventory() -> dict[str, object]:
    """Expand locked FastAPI lazy routers and compare both restricted modes."""
    if os.environ.get("MAPSCOUT_MODO_REVISAO") not in {"consulta", "qualificacao"}:
        raise ValueError("Use only the prepared artificial restricted backend")
    from mapscout.web.app import app
    from mapscout.web.pilot_policy import ReviewPolicyMiddleware, rotas_efetivas

    policies = {
        mode: ReviewPolicyMiddleware(
            app,
            modo=mode,
            routes=app.routes,
            frontend=Path("/app/frontend/dist"),
        )
        for mode in ("consulta", "qualificacao")
    }
    records = []
    mounts = []
    for route in rotas_efetivas(app.routes):
        path = getattr(route, "path", "")
        if isinstance(route, Mount):
            mounts.append(
                {
                    "path": path,
                    "type": type(route.app).__name__,
                    "implicit_methods": ["GET", "HEAD"],
                    "restricted": "denied",
                }
            )
        for method in sorted(getattr(route, "methods", None) or []):
            sample = (
                path.replace("{place_id}", "piloto-tech-00")
                .replace("{id}", "1")
                .replace("{job_id}", "piloto-job")
                .replace("{execucao_id}", "piloto-job")
                .replace("{request_id}", "00000000-0000-4000-8000-000000000001")
                .replace("{caminho:path}", "oportunidades")
            )
            scope = {
                "type": "http",
                "method": method,
                "path": sample,
                "raw_path": sample.encode(),
                "root_path": "",
                "headers": [],
                "query_string": b"",
            }
            redirect = (
                ("/app/login" if sample == "/login" else "/app/oportunidades")
                if method == "GET" and sample in {"/", "/app", "/login"}
                else None
            )
            records.append(
                {
                    "method": method,
                    "template": path,
                    "sample": sample,
                    "redirect_only": redirect is not None,
                    "redirect_destination": redirect,
                    "allowed": {
                        mode: redirect is not None or policy.permitido(scope)
                        for mode, policy in policies.items()
                    },
                }
            )
    return {
        "method_path_count": len(records),
        "routes": records,
        "mounts": mounts,
        "health": "GET /health allowed internally; private Nginx denies it with 403",
        "notes": (
            "SPA/asset templates remain conditional: concrete canonical path and "
            "existing asset file; allowed samples do not authorize the full wildcard."
        ),
    }


if __name__ == "__main__":
    print(json.dumps(inventory(), sort_keys=True))
