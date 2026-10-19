"""Funcoes SQLite puras: somente hashes, nunca detectores ou escrita."""

import json
import sqlite3
from datetime import datetime

from pydantic import TypeAdapter
from sqlalchemy import event
from sqlalchemy.engine import Engine

from mapscout.db.models import Place
from mapscout.dominios import e_compartilhado
from mapscout.normalize.domain import dominio_registravel
from mapscout.normalize.phone import normalizar_telefone
from mapscout.opportunities.destinations import descrever_oportunidade
from mapscout.opportunities.process_evidence import (
    HUMAN_RULES_VERSION,
    HumanProcessSnapshot,
    canonical_hash,
)
from mapscout.opportunities.rules import (
    contexto_hash,
    fingerprint_dos_campos,
    fingerprint_v2,
)
from mapscout.opportunities.schemas import RULES_VERSION, ler_snapshot

_DATETIME = TypeAdapter(datetime)


def snapshot_quality_sql(versao: str, snapshot: str, tipo: str) -> str:
    """Le snapshot e vinculo do tipo sem detector ou interpretar texto."""
    try:
        parsed = ler_snapshot(versao, snapshot)
        descrever_oportunidade(0, tipo)
        if tipo not in parsed.tipos:
            raise ValueError("Tipo fora do snapshot")
        data: dict[str, object] = {
            "valido": 1,
            "resultado": parsed.resultado,
            "contradicao": 0,
        }
        if isinstance(parsed, HumanProcessSnapshot):
            data.update(
                raiz=parsed.raiz_id,
                revisao=parsed.revisao_id,
                input=canonical_hash(
                    [
                        HUMAN_RULES_VERSION,
                        parsed.raiz_id,
                        parsed.revisao_id,
                        parsed.conteudo.model_dump(mode="json"),
                    ]
                ),
                contradicao=int(bool(parsed.conteudo.contradicao_identificada)),
            )
        return json.dumps(data)
    except (ValueError, TypeError, AttributeError):
        return '{"valido":0,"resultado":"desconhecido","contradicao":0}'


def block_domain_sql(url: str | None) -> str | None:
    """Normaliza apenas dominio proprio pela politica existente, sem rede."""
    dominio = dominio_registravel(url)
    return dominio if dominio and not e_compartilhado(dominio) else None


def block_phone_sql(telefone: str | None) -> str | None:
    """Compartilha normalizacao autoritativa de telefone com a blocklist."""
    return normalizar_telefone(telefone)[0]


def process_input_sql(
    raiz: int, revisao: int, conteudo: str | None, operacao: str
) -> str:
    """Compara entradas humanas sem validacao temporal ou detector."""
    try:
        return (
            canonical_hash([HUMAN_RULES_VERSION, raiz, revisao, json.loads(conteudo)])
            if conteudo
            else canonical_hash([raiz, revisao, operacao])
        )
    except (ValueError, TypeError):
        return ""


def human_snapshot_sql(
    snapshot: str, conteudo: str | None, raiz: int, revisao: int
) -> int:
    """Confere vinculo/schema/conteudo por JSON puro, sem classificar."""
    try:
        parsed = HumanProcessSnapshot.model_validate_json(snapshot)
        data = parsed.model_dump(mode="json")
        return int(
            data.get("schema_version") == 1
            and data.get("origem") == "relato_empresa"
            and data.get("raiz_id") == raiz
            and data.get("revisao_id") == revisao
            and conteudo is not None
            and data.get("conteudo") == json.loads(conteudo)
        )
    except (ValueError, TypeError, AttributeError):
        return 0


def fingerprint_sql(
    url: str | None,
    http: int | None,
    nivel: int | None,
    data: str | None,
    snapshot: str | None = None,
) -> str:
    """Usa a mesma serializacao Pydantic/Python, inclusive datas e NULL."""
    try:
        if snapshot is not None:
            ler_snapshot("opportunities-v2", snapshot)
        place = Place(
            place_id="",
            display_name="",
            website_uri=url,
            website_status_code=http,
            presence_level=nivel,
            enriquecido_em=datetime.fromisoformat(data) if data else None,
            coletado_em=datetime.min,
            checado_em=datetime.min,
        )
        return fingerprint_v2(place)
    except (ValueError, TypeError):
        return ""


def fingerprint_sql_v3(
    url: str | None,
    http: int | None,
    nivel: int | None,
    data: str | None,
    viewport: int | None,
    snapshot: str | None = None,
) -> str:
    """Traduz booleano SQLite 0/1/NULL sem confundir false com ausencia."""
    try:
        if viewport is not None and (
            type(viewport) is not int or viewport not in {0, 1}
        ):
            return ""
        if snapshot is not None:
            ler_snapshot(RULES_VERSION, snapshot)
        # Serialize only fingerprint fields, using the same Pydantic date encoding.
        entrada: dict[str, object] = {
            "website_uri": url,
            "website_status_code": http,
            "presence_level": nivel,
            "enriquecido_em": _DATETIME.dump_python(
                datetime.fromisoformat(data), mode="json"
            )
            if data
            else None,
            "has_mobile_viewport": None if viewport is None else bool(viewport),
        }
        return fingerprint_dos_campos(entrada)
    except (ValueError, TypeError):
        return ""


@event.listens_for(Engine, "connect")
def registrar_hashes(conexao: object, _registro: object) -> None:
    """Instala hashes puros na abertura de conexao, sem alterar o banco."""
    if isinstance(conexao, sqlite3.Connection):
        conexao.execute("PRAGMA foreign_keys=ON")
        conexao.create_function(
            "op_snapshot_quality", 3, snapshot_quality_sql, deterministic=True
        )
        conexao.create_function(
            "op_block_domain", 1, block_domain_sql, deterministic=True
        )
        conexao.create_function(
            "op_block_phone", 1, block_phone_sql, deterministic=True
        )
        conexao.create_function(
            "op_process_input", 4, process_input_sql, deterministic=True
        )
        conexao.create_function(
            "op_human_snapshot", 4, human_snapshot_sql, deterministic=True
        )
        conexao.create_function(
            "op_fingerprint", 4, fingerprint_sql, deterministic=True
        )
        conexao.create_function(
            "op_fingerprint", 5, fingerprint_sql, deterministic=True
        )
        conexao.create_function("op_context", 4, contexto_hash, deterministic=True)
        conexao.create_function(
            "op_fingerprint_v3", 5, fingerprint_sql_v3, deterministic=True
        )
        conexao.create_function(
            "op_fingerprint_v3", 6, fingerprint_sql_v3, deterministic=True
        )
