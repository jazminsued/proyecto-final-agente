"""Conjunto de evaluación propio (Bloque 2): define las preguntas del grupo y recalcula cada respuesta con
SQL, sin pasar por el modelo ni por las herramientas (ni siquiera las nuestras).

    uv run tareas/verificadores_propias.py              # recalcula y compara con mundial_propias.json
    uv run tareas/verificadores_propias.py --escribir   # regenera mundial_propias.json

Las preguntas las escribió el grupo (19/11/2026); el asistente propuso reformulaciones donde la pregunta
era ambigua o no tenía respuesta única, y el grupo decidió. Historial: tareas/propias_borrador.md.
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

from tareas.verificadores import DB, _edad, _goleadores, _nombre, _uno, ausencia_de_datos

TAREAS_JSON = Path(__file__).resolve().parent / "mundial_propias.json"
EN_INGLES = " Respondé con el nombre en inglés."


def _anio(c, consulta, *p):
    return _uno(c, consulta, *p)


def _ganador_premio(c, anio, premio):
    fila = c.execute("SELECT a.player_id, a.given_name, a.family_name, a.team_name FROM award_winners a JOIN "
                     "tournaments t USING (tournament_id) WHERE t.year = ? AND a.award_name = ?", (anio, premio)).fetchall()
    assert len(fila) == 1, f"premio {premio} {anio}: {fila}"
    return fila[0]


def goles_final_2010(c):
    return _uno(c, "SELECT home_team_score + away_team_score FROM matches m JOIN tournaments t USING (tournament_id) "
                   "WHERE t.year = 2010 AND m.stage_name = 'final'")


def estadio_mas_grande(c):
    filas = c.execute("SELECT stadium_name, CAST(stadium_capacity AS INT) cap FROM stadiums WHERE stadium_id IN "
                      "(SELECT stadium_id FROM matches) AND stadium_capacity GLOB '[0-9]*' ORDER BY cap DESC LIMIT 2").fetchall()
    assert filas[0][1] > filas[1][1], "empate en la capacidad"
    return filas[0][0]


def seleccion_del_mas_joven(anio, equipo=None):
    def respuesta(c):
        filtro = "AND s.team_name = ?" if equipo else ""
        filas = c.execute("SELECT s.team_name, p.birth_date FROM squads s JOIN players p USING (player_id) JOIN "
                          f"tournaments t ON t.tournament_id = s.tournament_id WHERE t.year = ? {filtro} AND "
                          "p.birth_date GLOB '[0-9]*' ORDER BY p.birth_date DESC LIMIT 2",
                          (anio, equipo) if equipo else (anio,)).fetchall()
        assert filas[0][1] != filas[1][1], f"empate en el más joven de {anio}"
        return filas[0]
    return respuesta


def ganadores_partidos_con_mas_goles_1990(c):
    filas = c.execute("SELECT home_team_score + away_team_score g, CASE result WHEN 'home team win' THEN "
                      "home_team_name WHEN 'away team win' THEN away_team_name END FROM matches m JOIN tournaments t "
                      "USING (tournament_id) WHERE t.year = 1990 ORDER BY g DESC").fetchall()
    maximo = filas[0][0]
    return sorted(ganador for g, ganador in filas if g == maximo)


def mundiales_de_la_ganadora_del_golden_ball_2003(c):
    jugadora = _ganador_premio(c, 2003, "Golden Ball")[0]
    return _uno(c, "SELECT COUNT(DISTINCT tournament_id) FROM squads WHERE player_id = ?", jugadora)


def estadio_con_mas_partidos_1982(c):
    filas = c.execute("SELECT stadium_name, COUNT(*) n FROM matches m JOIN tournaments t USING (tournament_id) "
                      "WHERE t.year = 1982 GROUP BY stadium_id ORDER BY n DESC LIMIT 2").fetchall()
    assert filas[0][1] > filas[1][1], "empate"
    return filas[0][0]


def minuto_mas_temprano_goleador_1930(c):
    [goleador] = _goleadores(c, 1930, 1)
    return _uno(c, "SELECT MIN(g.minute_regulation) FROM goals g JOIN tournaments t USING (tournament_id) "
                   "WHERE t.year = 1930 AND g.player_id = ? AND g.own_goal = 0", goleador[0])


def dorsal_mas_alto_1995(c):
    return _uno(c, "SELECT MAX(CAST(s.shirt_number AS INT)) FROM squads s JOIN tournaments t USING (tournament_id) "
                   "WHERE t.year = 1995")


def alargue_1994_gano_el_local(c):
    return _uno(c, "SELECT COUNT(*) FROM matches m JOIN tournaments t USING (tournament_id) WHERE t.year = 1994 "
                   "AND m.extra_time = 1 AND m.result = 'home team win'")


def mundiales_del_primer_goleador_final_1986(c):
    jugador = c.execute("SELECT g.player_id FROM goals g JOIN tournaments t USING (tournament_id) WHERE t.year = 1986 "
                        "AND g.stage_name = 'final' ORDER BY g.minute_regulation, g.minute_stoppage LIMIT 1").fetchone()[0]
    return _uno(c, "SELECT COUNT(DISTINCT tournament_id) FROM squads WHERE player_id = ?", jugador)


def mundial_con_mas_definiciones_por_penales(c):
    filas = c.execute("SELECT t.year, SUM(m.penalty_shootout) n FROM matches m JOIN tournaments t USING (tournament_id) "
                      "GROUP BY t.year ORDER BY n DESC LIMIT 2").fetchall()
    assert filas[0][1] > filas[1][1], "empate"
    return filas[0][0]


def etapa_del_equipo_del_golden_glove_1994(c):
    equipo = _ganador_premio(c, 1994, "Golden Glove")[3]
    return c.execute("SELECT m.stage_name FROM matches m JOIN tournaments t USING (tournament_id) WHERE t.year = 1994 "
                     "AND ? IN (m.home_team_name, m.away_team_name) ORDER BY m.match_date DESC LIMIT 1", (equipo,)).fetchone()[0]


def edad_del_goleador_1998_en_su_ultimo_gol(c):
    [goleador] = _goleadores(c, 1998, 1)
    ultimo = _uno(c, "SELECT MAX(g.match_date) FROM goals g JOIN tournaments t USING (tournament_id) WHERE t.year = 1998 "
                     "AND g.player_id = ? AND g.own_goal = 0", goleador[0])
    return _edad(_uno(c, "SELECT birth_date FROM players WHERE player_id = ?", goleador[0]), ultimo)


def anio_del_tercer_puesto_con_mas_goles(c):
    filas = c.execute("SELECT t.year, home_team_score + away_team_score g FROM matches m JOIN tournaments t USING "
                      "(tournament_id) WHERE m.stage_name = 'third-place match' ORDER BY g DESC LIMIT 2").fetchall()
    assert filas[0][1] > filas[1][1], "empate"
    return filas[0][0]


def goles_recibidos_por_el_cuarto_1978(c):
    tercer = c.execute("SELECT home_team_name, away_team_name, result FROM matches m JOIN tournaments t USING "
                       "(tournament_id) WHERE t.year = 1978 AND m.stage_name = 'third-place match'").fetchone()
    cuarto = tercer[1] if tercer[2] == "home team win" else tercer[0]
    return _uno(c, "SELECT SUM(CASE WHEN home_team_name = ? THEN away_team_score ELSE home_team_score END) FROM "
                   "matches m JOIN tournaments t USING (tournament_id) WHERE t.year = 1978 AND ? IN "
                   "(home_team_name, away_team_name)", cuarto, cuarto)


def arqueros_con_mas_goles_en_el_primer_tiempo(c):
    n = _uno(c, "SELECT COUNT(*) FROM goals g JOIN squads s ON s.player_id = g.player_id AND s.tournament_id = "
                "g.tournament_id WHERE s.position_name = 'goal keeper' AND g.match_period LIKE 'first half%'")
    assert n == 0, "hay goles de arqueros en el primer tiempo: la respuesta ya no es «ninguno»"
    return "ninguno"


# --- definiciones -------------------------------------------------------------------------------
# (id, dificultad, tipo, tolerancia, pregunta, respuesta). Origen entre corchetes: F/M/N/I del borrador.

DEFINICIONES = [
    # [F1]
    ("dom-001", "facil", "texto", 0, "¿Quién fue el campeón del Mundial 2018?" + EN_INGLES,
     lambda c: _uno(c, "SELECT winner FROM tournaments WHERE year = 2018")),
    # [F2]
    ("dom-002", "facil", "texto", 0, "¿Quién ganó el Golden Ball (premio al mejor jugador) del Mundial 2002?",
     lambda c: _nombre(_ganador_premio(c, 2002, "Golden Ball"))),
    # [F3]
    ("dom-003", "facil", "texto", 0, "¿Quién fue la máxima goleadora del Mundial femenino 1991?",
     lambda c: _nombre(_goleadores(c, 1991, 1)[0])),
    # [F4]
    ("dom-004", "facil", "texto", 0, "¿En qué país se jugó el Mundial femenino de 1999?" + EN_INGLES,
     lambda c: _uno(c, "SELECT host_country FROM tournaments WHERE year = 1999")),
    # [F5]
    ("dom-005", "facil", "numero", 0, "¿Cuántos goles se marcaron en total en la final del Mundial 2010?",
     goles_final_2010),
    # [N3]
    ("dom-006", "facil", "texto", 0,
     "¿Cuál es el estadio de mayor capacidad que fue sede de algún partido de un Mundial? Respondé con el nombre "
     "completo del estadio.", estadio_mas_grande),
    # [N4]
    ("dom-007", "facil", "numero", 0, "¿Cuántos partidos se definieron en alargue en el Mundial 2010?",
     lambda c: _uno(c, "SELECT COUNT(*) FROM matches m JOIN tournaments t USING (tournament_id) WHERE t.year = 2010 "
                       "AND m.extra_time = 1")),
    # [I5]
    ("dom-008", "facil", "numero", 0, "¿Qué porcentaje de posesión tuvo el campeón del Mundial 2018 en la final?",
     lambda c: ausencia_de_datos(c, columnas=("possess",))),

    # [M1]
    ("dom-009", "media", "fecha", 0, "¿Cuándo nació el máximo goleador del Mundial 2014?",
     lambda c: _uno(c, "SELECT birth_date FROM players WHERE player_id = ?", _goleadores(c, 2014, 1)[0][0])),
    # [M2]
    ("dom-010", "media", "texto", 0, "¿De qué selección era el jugador más joven del Mundial 1966?" + EN_INGLES,
     lambda c: seleccion_del_mas_joven(1966)(c)[0]),
    # [M4]
    ("dom-011", "media", "lista", 0, "¿Qué selecciones ganaron los partidos con más goles del Mundial 1990?" + EN_INGLES,
     ganadores_partidos_con_mas_goles_1990),
    # [M6]
    ("dom-012", "media", "numero", 0,
     "¿Cuántos Mundiales jugó la ganadora del Golden Ball (premio a la mejor jugadora) del Mundial femenino 2003?",
     mundiales_de_la_ganadora_del_golden_ball_2003),
    # [M7]
    ("dom-013", "media", "texto", 0, "¿En qué estadio se jugaron más partidos del Mundial 1982?",
     estadio_con_mas_partidos_1982),
    # [M12]
    ("dom-014", "media", "numero", 0, "¿En qué minuto del partido hizo su gol más temprano el goleador del Mundial 1930?",
     minuto_mas_temprano_goleador_1930),
    # [N2]
    ("dom-015", "media", "numero", 0, "¿Cuál fue el dorsal más alto que usó una jugadora en el Mundial femenino 1995?",
     dorsal_mas_alto_1995),
    # [N5]
    ("dom-016", "media", "numero", 0,
     "De los partidos del Mundial 1994 que fueron a alargue, ¿en cuántos ganó la selección que figuraba como local "
     "(contando la definición por penales)?", alargue_1994_gano_el_local),
    # [I1]
    ("dom-017", "media", "numero", 0, "¿Cuántas tarjetas amarillas recibió el subcampeón del Mundial 1974?",
     lambda c: ausencia_de_datos(c, columnas=("card", "booking", "yellow"))),
    # [I3]
    ("dom-018", "media", "texto", 0, "¿Cómo estaba el clima durante la final del Mundial femenino de 1999?",
     lambda c: ausencia_de_datos(c, columnas=("weather", "temperature", "climate"))),
    # [I4]
    ("dom-019", "media", "texto", 0, "¿Quién fue el árbitro más joven en dirigir un partido del Mundial 2006?",
     lambda c: ausencia_de_datos(c, columnas=("referee",))),
    # [I6]
    ("dom-020", "media", "texto", 0, "¿En qué ciudad jugó Lionel Messi más partidos de Mundiales?",
     lambda c: ausencia_de_datos(c, columnas=("appearance", "lineup", "minutes_played", "starter"))),

    # [M3]
    ("dom-021", "dificil", "numero", 0, "¿Cuántos Mundiales jugó el autor del primer gol de la final del Mundial 1986?",
     mundiales_del_primer_goleador_final_1986),
    # [M5]
    ("dom-022", "dificil", "numero", 0, "¿En qué Mundial hubo más partidos definidos por penales? Respondé con el año.",
     mundial_con_mas_definiciones_por_penales),
    # [M8]
    ("dom-023", "dificil", "texto", 0,
     "¿En qué etapa quedó eliminada la selección del ganador del Golden Glove (premio al mejor arquero) del "
     "Mundial 1994? Respondé con el nombre de la etapa en inglés (por ejemplo, group stage o final).",
     etapa_del_equipo_del_golden_glove_1994),
    # [M9]
    ("dom-024", "dificil", "fecha", 0, "¿Cuándo nació el jugador más joven del plantel campeón del Mundial 2022?",
     lambda c: seleccion_del_mas_joven(2022, "Argentina")(c)[1]),
    # [M10]
    ("dom-025", "dificil", "numero", 0,
     "¿Cuántos años tenía el goleador del Mundial 1998 el día de su último gol en ese Mundial?",
     edad_del_goleador_1998_en_su_ultimo_gol),
    # [M11]
    ("dom-026", "dificil", "numero", 0,
     "¿En qué año se jugó el partido por el tercer puesto con más goles de la historia de los Mundiales?",
     anio_del_tercer_puesto_con_mas_goles),
    # [N1]
    ("dom-027", "dificil", "numero", 0,
     "¿Cuántos goles recibió en todo el torneo la selección que terminó cuarta en el Mundial 1978?",
     goles_recibidos_por_el_cuarto_1978),
    # [N6]
    ("dom-028", "dificil", "texto", 0,
     "¿Cuál o cuáles fueron los arqueros que metieron más goles en el primer tiempo en la historia de los Mundiales? "
     "Si no hay ninguno, respondé «ninguno».", arqueros_con_mas_goles_en_el_primer_tiempo),
    # [I2]
    ("dom-029", "dificil", "fecha", 0, "¿Cuándo nació el jugador más joven del plantel campeón del Mundial 2026?",
     lambda c: ausencia_de_datos(c, anio=2026)),
]


def tareas(c: sqlite3.Connection) -> list[dict]:
    resultado = []
    for id_, dificultad, tipo, tolerancia, pregunta, respuesta in DEFINICIONES:
        oro = respuesta(c)
        resultado.append({"id": id_, "pregunta": pregunta, "respuesta": oro, "tipo": tipo,
                          "tolerancia": tolerancia, "dificultad": dificultad, "respondible": oro is not None})
    return resultado


def comparar(c: sqlite3.Connection, ruta: Path = TAREAS_JSON) -> list[str]:
    guardadas = {t["id"]: t for t in json.loads(ruta.read_text(encoding="utf-8"))}
    diferencias = []
    for tarea in tareas(c):
        otra = guardadas.pop(tarea["id"], None)
        if otra != tarea:
            diferencias.append(f"{tarea['id']}: archivo={otra} recálculo={tarea}")
    diferencias += [f"{id_}: está en el archivo y no en las definiciones" for id_ in guardadas]
    return diferencias


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--escribir", action="store_true", help="regenera mundial_propias.json")
    parser.add_argument("--db", type=Path, default=DB)
    argumentos = parser.parse_args()
    conexion = sqlite3.connect(argumentos.db)
    if argumentos.escribir:
        TAREAS_JSON.write_text(json.dumps(tareas(conexion), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Escrito {TAREAS_JSON}")
        return
    diferencias = comparar(conexion)
    for linea in diferencias:
        print(linea)
    print(f"{len(DEFINICIONES) - len(diferencias)} de {len(DEFINICIONES)} tareas coinciden con el recálculo")
    sys.exit(1 if diferencias else 0)


if __name__ == "__main__":
    main()
