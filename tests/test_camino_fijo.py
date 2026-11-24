"""La línea de base "camino fijo": una sola herramienta y una respuesta, sin loop."""
import json

import pytest

import camino_fijo
import config as configuracion
import llm
from tests.ayudas import leer
from tests.test_bucle import Guion, _pedido, _respuesta
from trazas import esquema
from trazas.registro import Registro


def _final(respuesta):
    return llm.Respuesta({"role": "assistant", "content": json.dumps({"respuesta": respuesta, "motivo": "x"})},
                         100, 10, 5, "stop")


@pytest.fixture
def correr(tmp_path, monkeypatch, herramientas_con_db):
    def _correr(*pasos):
        config = configuracion.cargar()
        config["herramientas"] = {**config["herramientas"], "conjunto": "propias"}
        guion = Guion(*pasos)
        monkeypatch.setattr(llm, "chat", guion)
        registro = Registro(tmp_path, "t")
        registro.evento("corrida_inicio", modelo="qwen3:8b", config=config)
        estado, respuesta, n = camino_fijo.bucle_fijo("¿pregunta?", config, registro)
        registro.evento("corrida_fin", estado=estado, respuesta=respuesta, pasos=n)
        assert esquema.validar_archivo(registro.ruta) == []
        return estado, respuesta, leer(registro.ruta), guion
    return _correr


def test_una_herramienta_y_responde(correr):
    estado, respuesta, eventos, guion = correr(_respuesta(_pedido("buscar_torneos", {"anio": 2018})), _final("France"))
    assert (estado, respuesta) == ("respondida", "France")
    assert [e["nombre"] for e in eventos if e["evento"] == "llamada_herramienta"] == ["buscar_torneos"]


def test_si_pide_dos_herramientas_ejecuta_solo_la_primera(correr):
    estado, _, eventos, _ = correr(
        _respuesta(_pedido("buscar_torneos", {"anio": 1978}), _pedido("partidos", {"torneo": 1978})), _final("6"))
    assert [e["nombre"] for e in eventos if e["evento"] == "llamada_herramienta"] == ["buscar_torneos"]
    assert any(e["evento"] == "pedidos_ignorados" for e in eventos)


def test_sin_herramienta_igual_responde_y_puede_negarse(correr):
    estado, respuesta, _, _ = correr(_respuesta(texto="no sé"), _final(None))
    assert (estado, respuesta) == ("negada", None)


def test_son_siempre_dos_llamadas_al_modelo(correr):
    _, _, eventos, _ = correr(_respuesta(_pedido("buscar_torneos", {"anio": 2018})), _final("France"))
    assert [e["paso"] for e in eventos if e["evento"] == "llamada_modelo"] == [1, 2]
