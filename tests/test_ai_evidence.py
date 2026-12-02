"""Regressoes da abordagem geral observadas no ensaio artificial do navegador."""

import hashlib
import json

import pytest
from sqlmodel import Session, select

from mapscout.ai.cache import consultar_abordagem_cache
from mapscout.ai.client import gerar_rascunho_abordagem
from mapscout.ai.schemas import validar_ancoragem
from mapscout.db.models import AiCache, Place


@pytest.mark.parametrize("nivel", [None, 0, 2, 3, 5, 8, 9])
def test_textos_gerais_nao_inventam_observacoes(nivel: int | None) -> None:
    place = Place(
        place_id="artificial",
        display_name="Empresa artificial",
        presence_level=nivel,
        emails="fixture@example.invalid",
        presence_evidence="Site nao responsivo; perdeu clientes (fixture artificial)",
    )
    texto = gerar_rascunho_abordagem(place).model_dump_json().lower()
    for afirmacao in (
        "ótimas referências",
        "ótimas recomendações",
        "ainda não têm um site",
        "fora do ar neste momento",
        "visitei",
        "acompanhei o trabalho",
        "perdem posições",
        "garante",
        "alta conversão",
        "não responsivo",
        "perdeu clientes",
    ):
        assert afirmacao not in texto
    assert "não comprova ausência de site próprio" in texto
    assert "necessidade" in texto and "desconhecidos" in texto


@pytest.mark.parametrize(
    "campo",
    ["gancho_comercial", "justificativa", "mensagem_whatsapp", "mensagem_email"],
)
def test_ancoragem_valida_todos_os_textos(campo: str) -> None:
    place = Place(
        place_id="artificial",
        display_name="Empresa artificial",
        emails="fixture@example.invalid",
    )
    abordagem = gerar_rascunho_abordagem(place)
    alterada = abordagem.model_copy(
        update={campo: "Vocês têm ótimas referências e precisam de um site novo."}
    )
    assert not validar_ancoragem(alterada, place)


@pytest.mark.parametrize("nivel", [0, 2, 3, 5, 8, 9])
def test_url_registrada_nao_confirma_diagnostico_ou_origem(nivel: int) -> None:
    place = Place(
        place_id="artificial",
        display_name="Empresa artificial",
        website_uri="https://example.invalid",
        presence_level=nivel,
        presence_evidence="Site fora do ar, sem responsividade (fixture antiga)",
    )
    abordagem = gerar_rascunho_abordagem(place)
    texto = abordagem.model_dump_json().lower()
    assert "https://example.invalid" in abordagem.justificativa
    assert "funcionamento atual não foram verificados" in texto
    assert "não comprova ausência de site próprio" in texto
    assert "fora do ar" not in texto and "responsividade" not in texto
    assert "google" not in texto and "visitei" not in texto


def test_cache_v2_nao_e_reutilizado_nem_alterado_em_consulta(sessao: Session) -> None:
    place = Place(
        place_id="artificial", display_name="Empresa artificial", presence_level=0
    )
    campos = (
        "place_id",
        "display_name",
        "website_uri",
        "presence_level",
        "presence_evidence",
        "rating",
        "user_rating_count",
        "cidade",
        "emails",
        "instagram_url",
        "facebook_url",
    )
    entrada = {
        "versao": 2,
        "entrada": {campo: getattr(place, campo) for campo in campos},
    }
    antigo = hashlib.sha256(
        json.dumps(entrada, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()
    sessao.add(
        AiCache(
            place_id=place.place_id,
            hash_entrada=antigo,
            resposta_json=gerar_rascunho_abordagem(place).model_dump_json(),
        )
    )
    sessao.commit()
    assert consultar_abordagem_cache(sessao, place).estado == "cache_invalido"
    assert len(sessao.exec(select(AiCache)).all()) == 1


@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(1)",
        "https://user:password@example.invalid",
        "https://example.invalid/\n",
    ],
)
def test_url_insegura_nao_e_copiada_para_mensagem(url: str) -> None:
    place = Place(
        place_id="artificial", display_name="Empresa artificial", website_uri=url
    )
    texto = gerar_rascunho_abordagem(place).model_dump_json()
    assert url not in texto
    assert "endereço seguro" in texto
