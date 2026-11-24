"""Las herramientas del Bloque 2 (herramientas/propias.py) devuelven lo que dice la base.

Cada test usa una pregunta propia (tareas/propias_borrador.md) y comprueba que una sola llamada a la
herramienta trae el dato que hace falta, ya contado u ordenado.
"""
import json

import pytest

from herramientas import propias
from herramientas.propias import FICHAS


@pytest.fixture
def h(herramientas_con_db):
    return propias


def test_buscar_torneos_siempre_dice_la_cobertura(h):
    assert "1991–2019" in h.buscar_torneos(anio=2023, femenino=True)["cobertura"]
    assert h.buscar_torneos(anio=2018)["torneos"][0]["campeon"] == "France"


def test_partidos_cuenta_en_vez_de_volcar_la_lista(h):
    r = h.partidos(1986)
    assert r["total"] == 52
    assert all(isinstance(p, str) for p in r["partidos"]), "con muchos partidos, una línea por partido"
    assert len(json.dumps(r, ensure_ascii=False)) < 4000, "entra entero, sin recorte"


def test_partidos_final_con_goles_y_minutos(h):
    [final] = h.partidos(2010, etapa="final")["partidos"]
    assert final["ganador"] == "Spain" and final["alargue"] is True
    assert [g["minuto"] for g in final["goles"]] == ["116'"]


def test_partidos_filtros_y_conteos(h):
    assert h.partidos(2022, penales=True)["total"] == 5
    assert h.partidos(2010, alargue=True)["total"] == 4
    assert h.partidos(1982, contar_por="estadio")["conteo"][0] == {"estadio": "Camp Nou", "partidos": 5}
    assert h.partidos(penales=True, contar_por="torneo")["conteo"][0] == {"torneo": 2022, "partidos": 5}
    [p] = h.partidos(etapa="tercer puesto", ordenar_por="goles", n=1)["partidos"]
    assert p["torneo"] == 1958


def test_partidos_balance_de_un_equipo(h):
    italia = h.partidos(1978, equipo="Italy")["balance"]
    assert (italia["goles_a_favor"], italia["goles_en_contra"], italia["ultima_etapa"]) == (9, 6, "third-place match")
    assert h.partidos(1998, equipo="France")["balance"]["goles_a_favor"] == 15
    assert h.partidos(1994, equipo="Belgium")["balance"]["ultima_etapa"] == "round of 16"


def test_partidos_ganador_cuenta_los_penales(h):
    ganadores = {p["local"]: p["ganador"] for p in h.partidos(1994, alargue=True)["partidos"]}
    assert ganadores["Brazil"] == "Brazil"   # Brazil vs Italy, ganado por penales


def test_buscar_goles_minutos_y_fechas(h):
    [primero] = h.buscar_goles(torneo=1986, etapa="final", ordenar_por="minuto", n=1)["goles"]
    assert primero["autor"] == "José Luis Brown" and primero["minuto"] == "23'"
    suker = h.buscar_goles("Davor Šuker", 1998)
    assert suker["total"] == 6 and suker["goles"][-1]["fecha"] == "1998-07-11"


def test_buscar_goles_desambigua_con_el_torneo(h):
    r = h.buscar_goles("Stábile", 1930, ordenar_por="minuto", n=1)
    assert r["jugador"] == "Guillermo Stábile" and r["goles"][0]["minuto"] == "8'"
    assert "Ambiguo" in h.buscar_goles("Stábile")["error"]


def test_buscar_goles_arqueros(h):
    assert h.buscar_goles(posicion="arquero", periodo="primer_tiempo")["total"] == 0
    assert h.buscar_goles(posicion="arquero", tipo="en_contra")["total"] == 5


def test_buscar_goles_por_jugador_como_el_kit(h):
    messi = h.buscar_goles("Lionel Messi")
    assert sum(messi["por_torneo"].values()) == 13


def test_plantel_por_edad_y_por_dorsal(h):
    assert h.plantel(1966, n=1)["jugadores"][0]["seleccion"] == "Brazil"
    assert h.plantel(2022, "Argentina", n=1)["jugadores"][0]["nacimiento"] == "2001-04-26"
    assert h.plantel(1995, orden="dorsal_mas_alto", n=1)["jugadores"][0]["dorsal"] == 20


@pytest.mark.parametrize("orden, campo, sql", [
    ("mas_joven", "el_mas_joven", "SELECT MAX(p.birth_date) FROM squads s JOIN players p USING (player_id) "
                                  "JOIN tournaments t USING (tournament_id) WHERE t.year = 1990 AND p.birth_date GLOB '[0-9]*'"),
    ("mas_viejo", "el_mas_viejo", "SELECT MIN(p.birth_date) FROM squads s JOIN players p USING (player_id) "
                                  "JOIN tournaments t USING (tournament_id) WHERE t.year = 1990 AND p.birth_date GLOB '[0-9]*'"),
])
def test_plantel_extremos_de_edad_contra_sql(h, orden, campo, sql):
    from herramientas.mundial import _sql
    r = h.plantel(1990, orden=orden)
    assert r[campo]["nacimiento"] == _sql(sql)[0][0]
    assert r[campo] == r["jugadores"][0] and isinstance(r[campo]["edad_al_empezar_el_mundial"], int)


def test_plantel_extremos_de_dorsal(h):
    alto = h.plantel(2022, "Argentina", orden="dorsal_mas_alto")["el_de_dorsal_mas_alto"]["dorsal"]
    bajo = h.plantel(2022, "Argentina", orden="dorsal_mas_bajo")["el_de_dorsal_mas_bajo"]["dorsal"]
    assert (alto, bajo) == (26, 1)
    assert "error" in h.plantel(2022, orden="edad")   # el valor viejo ya no vale: error que enseña


def test_premios(h):
    [kahn] = h.premios(2002, "mejor_jugador")["premios"]
    assert kahn["jugador"] == "Oliver Kahn"
    [prinz] = h.premios(2003, "mejor_jugador")["premios"]
    assert prinz["jugador"] == "Birgit Prinz"
    [arquero] = h.premios(1994, "mejor_arquero")["premios"]
    assert arquero["seleccion"] == "Belgium"


def test_estadios(h):
    assert h.estadios(n=1)["estadios"][0]["estadio"] == "Estádio do Maracanã"


@pytest.mark.parametrize("llamada", [lambda h: h.partidos(), lambda h: h.buscar_goles(),
                                     lambda h: h.partidos(1990, etapa="semis raras"),
                                     lambda h: h.plantel(2026), lambda h: h.premios(1990, "mejor_tecnico")])
def test_errores_que_ensenan(h, llamada):
    assert "error" in llamada(h)


def test_fichas_sin_ids_reales_de_ejemplo():
    assert "P-14758" not in json.dumps(FICHAS)
    assert [f["function"]["name"] for f in FICHAS][-1] == "terminar"


def test_premios_y_plantel_aclaran_mejor_joven_vs_mas_joven():
    # En b2_base_propias (dom-010, dom-024) el modelo pidió premios(mejor_joven) para "el más joven".
    descripciones = {f["function"]["name"]: f["function"]["description"] for f in FICHAS}
    assert "NO el jugador de menor edad" in descripciones["premios"] and "plantel" in descripciones["premios"]
    assert "más joven" in descripciones["plantel"]
