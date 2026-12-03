"""El conjunto propio (Bloque 2) cumple el formato y los mínimos del enunciado, y coincide con el recálculo SQL.

Si este test falla porque alguien editó una pregunta, la edición tiene que ir al decision_log.md:
el conjunto está congelado.
"""
import json
import sqlite3
from collections import Counter

import pytest

from tareas import verificadores_propias as v
from tests.test_tareas import CAMPOS, DIFICULTADES, TIPOS


@pytest.fixture(scope="module")
def tareas():
    return json.loads(v.TAREAS_JSON.read_text(encoding="utf-8"))


def test_formato(tareas):
    for t in tareas:
        assert set(t) == CAMPOS and t["tipo"] in TIPOS and t["dificultad"] in DIFICULTADES, t["id"]
        assert (t["respuesta"] is None) == (not t["respondible"]), t["id"]


def test_minimos_del_enunciado(tareas):
    assert len(tareas) >= 15
    assert Counter(t["dificultad"] for t in tareas)["dificil"] >= 3
    assert sum(not t["respondible"] for t in tareas) >= 3


def test_coincide_con_el_recalculo(db):
    assert v.comparar(sqlite3.connect(db)) == []


def test_conjunto_ciego_coincide_con_el_recalculo(db):
    from tareas import verificadores_ciegas as ciegas
    tareas_ciegas = json.loads(ciegas.TAREAS_JSON.read_text(encoding="utf-8"))
    assert len(tareas_ciegas) == 5 and all(set(t) == CAMPOS for t in tareas_ciegas)
    assert ciegas.comparar(sqlite3.connect(db)) == []
