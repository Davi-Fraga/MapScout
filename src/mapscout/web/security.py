"""Politicas compartilhadas de origem, formularios, links e abuso de login."""

import math
import re
import time
from collections import deque
from threading import Lock
from urllib.parse import parse_qs, urlsplit

from fastapi import HTTPException, Request
from pydantic import BaseModel, ValidationError


def origem_valida(request: Request) -> bool:
    """Exige a origem exata observada pelo servidor, sem confiar em headers crus."""
    try:
        if len(request.headers.getlist("origin")) != 1:
            return False
        valor = request.headers.get("origin", "")
        fixa = request.scope.get("mapscout.public_origin")
        if fixa is not None and valor != fixa:
            return False
        if any(ord(c) <= 32 or ord(c) == 127 for c in valor):
            return False
        origem = urlsplit(valor)
        esperado = urlsplit(fixa or str(request.base_url))
        return (
            origem.scheme in {"http", "https"}
            and origem.scheme == esperado.scheme
            and origem.netloc == esperado.netloc
            and origem.username is None
            and origem.password is None
            and origem.path in {"", "/"}
            and not origem.query
            and not origem.fragment
        )
    except ValueError:
        return False


def url_externa_segura(valor: str | None) -> str | None:
    """Permite somente URLs HTTP(S) absolutas sem credenciais ou controles."""
    if not valor or any(ord(c) <= 32 or ord(c) == 127 for c in valor) or "\\" in valor:
        return None
    try:
        url = urlsplit(valor)
        if (
            url.scheme.lower() not in {"http", "https"}
            or not url.hostname
            or url.username is not None
            or url.password is not None
        ):
            return None
        _ = url.port
        return valor
    except ValueError:
        return None


def parametros_legados_validos(request: Request) -> bool:
    """Rejeita query extras ou ambiguas nas rotas HTML, preservando filtros HTMX."""
    path = request.url.path
    permitidos: set[str] | None = {
        "/partials/leads": {
            "busca",
            "cidade",
            "nivel",
            "status_lead",
            "min_score",
            "pagina",
            "limite",
        },
        "/partials/kanban": {
            "busca",
            "cidade",
            "nivel",
            "status_lead",
            "min_score",
            "limite_por_coluna",
        },
        "/api/jobs/enriquecer": {"limite", "concorrencia"},
        "/api/jobs/varrer": set(),
        "/api/jobs/cancelar": set(),
        "/login": set(),
        "/logout": set(),
        "/exportar": set(),
        "/api/cidades/busca": {"q"},
        "/api/geo/deslocamento": {"lat", "lng", "direcao", "distancia_km"},
    }.get(path)
    if path.startswith(("/api/lead/", "/api/leads/")):
        permitidos = {"status"} if path.endswith("/status") else set()
    if path.startswith("/api/automacoes/"):
        permitidos = set()
    if permitidos is None:
        return True
    return not (set(request.query_params) - permitidos) and all(
        len(request.query_params.getlist(chave)) == 1 for chave in request.query_params
    )


async def ler_formulario(request: Request, permitidos: set[str]) -> dict[str, str]:
    """Le formulario limitado, rejeitando campos extras, duplicados e UTF-8 invalido."""
    limite = 65536
    corpo = bytearray()
    async for parte in request.stream():
        if len(corpo) + len(parte) > limite:
            raise HTTPException(413, "Formulario muito grande.")
        corpo.extend(parte)
    if corpo and request.headers.get("content-type", "").split(";")[0].strip() != (
        "application/x-www-form-urlencoded"
    ):
        raise HTTPException(415, "Tipo de formulario nao suportado.")
    try:
        if re.search(rb"%(?![0-9a-fA-F]{2})", corpo):
            raise ValueError("Escape invalido")
        dados = parse_qs(
            corpo.decode("utf-8"),
            keep_blank_values=True,
            errors="strict",
            max_num_fields=30,
        )
    except (ValueError, UnicodeError):
        raise HTTPException(422, "Formulario invalido.") from None
    if set(dados) - permitidos or any(len(valores) != 1 for valores in dados.values()):
        raise HTTPException(422, "Campos extras ou duplicados no formulario.")
    return {nome: valores[0] for nome, valores in dados.items()}


def validar_formulario[Model: BaseModel](
    modelo: type[Model], dados: dict[str, object]
) -> Model:
    """Aplica os schemas REST sem devolver conteudo sensivel nos erros."""
    try:
        return modelo.model_validate(dados)
    except ValidationError:
        raise HTTPException(422, "Parametros invalidos.") from None


class LoginLimiter:
    """Janela por IP limitada em memoria, sem bloqueios duraveis ou por conta."""

    def __init__(self, capacidade: int = 4096) -> None:
        """Define teto de IPs ativos; cada IP guarda no maximo dez timestamps."""
        if capacidade < 1:
            raise ValueError("Capacidade deve ser positiva.")
        self.capacidade = capacidade
        self._tentativas: dict[str, deque[float]] = {}
        self._lock = Lock()

    def tentar(self, ip: str, agora: float | None = None) -> int:
        """Consome tentativa ou retorna segundos ate liberar; nao expulsa IPs ativos."""
        atual = time.monotonic() if agora is None else agora
        if len(ip) > 128:
            ip = "desconhecido"
        with self._lock:
            for chave in list(self._tentativas):
                fila = self._tentativas[chave]
                while fila and fila[0] <= atual - 60:
                    fila.popleft()
                if not fila:
                    del self._tentativas[chave]
            if ip not in self._tentativas and len(self._tentativas) >= self.capacidade:
                return 60
            fila = self._tentativas.setdefault(ip, deque())
            if len(fila) >= 10:
                return max(1, math.ceil(60 - (atual - fila[0])))
            fila.append(atual)
            return 0


login_limiter = LoginLimiter()
