"""Conjunto CIEGO (Bloque 2): preguntas nuevas que el grupo escribió al final, para medir el sobreajuste.

    uv run python -m tareas.verificadores_ciegas              # recalcula y compara con mundial_ciegas.json
    uv run python -m tareas.verificadores_ciegas --escribir   # regenera mundial_ciegas.json

Por qué existe: ajustamos herramientas mirando fallas del conjunto propio (decision_log.md, 24/11). Estas
preguntas no se usaron para nada antes de la medición final: ni para diseñar ni para ajustar. Las escribió
el grupo el 03/12; la pregunta 3 se reformuló porque era ambigua (el estadio más grande se usó en dos
Mundiales y en uno no hubo final). Respuestas recalculadas con SQL, sin modelo ni herramientas.
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

from tareas.verificadores import DB, _edad, _goleadores, _uno, ausencia_de_datos  # noqa: F401
from tareas.verificadores_propias import EN_INGLES, estadio_mas_grande

TAREAS_JSON = Path(__file__).resolve().parent / "mundial_ciegas.json"


def capacidad_del_estadio_del_primer_gol_de_julian_alvarez(c):
    jugador = _uno(c, "SELECT player_id FROM players WHERE family_name = 'Álvarez' AND given_name = 'Julián'")
    primero = c.execute("SELECT m.stadium_id FROM goals g JOIN matches m USING (match_id) WHERE g.player_id = ? AND "
                        "g.own_goal = 0 ORDER BY g.match_date, g.minute_regulation, g.minute_stoppage LIMIT 1",
                        (jugador,)).fetchone()[0]
    return _uno(c, "SELECT CAST(stadium_capacity AS INT) FROM stadiums WHERE stadium_id = ?", primero)


def ganador_de_la_ultima_final_en_el_estadio_mas_grande(c):
    estadio = estadio_mas_grande(c)
    fila = c.execute("SELECT home_team_name, away_team_name, result FROM matches WHERE stadium_name = ? AND "
                     "stage_name = 'final' ORDER BY match_date DESC LIMIT 1", (estadio,)).fetchone()
    assert fila is not None, f"no hubo finales en {estadio}"
    return fila[0] if fila[2] == "home team win" else fila[1]


def arquero_mas_joven_con_el_golden_glove(c):
    """Edad exacta (en días) el día de la final, que es cuando se recibe el premio. En años hay un empate
    (Barthez 1998 y Courtois 2018, 26 años al empezar el Mundial); en días, no."""
    import datetime as dt
    filas = c.execute("SELECT a.given_name, a.family_name, p.birth_date, m.match_date FROM award_winners a JOIN "
                      "players p USING (player_id) JOIN matches m ON m.tournament_id = a.tournament_id AND "
                      "m.stage_name = 'final' WHERE a.award_name = 'Golden Glove' AND p.birth_date GLOB '[0-9]*'").fetchall()
    edades = sorted(((dt.date.fromisoformat(final) - dt.date.fromisoformat(n)).days,
                     " ".join(x for x in (g, f) if x != "not applicable")) for g, f, n, final in filas)
    assert edades[0][0] < edades[1][0], f"empate en la edad: {edades[:2]}"
    return edades[0][1]


def goles_del_mundial_con_mas_goles(c):
    filas = c.execute("SELECT t.year, COUNT(*) n FROM goals g JOIN tournaments t USING (tournament_id) "
                      "GROUP BY t.year ORDER BY n DESC LIMIT 2").fetchall()
    assert filas[0][1] > filas[1][1], "empate"
    return filas[0][1]


# (id, dificultad, tipo, tolerancia, pregunta, respuesta)
DEFINICIONES = [
    ("ciega-001", "media", "texto", 0, "¿Cómo estuvo el clima en el partido final del primer Mundial de Lionel Messi?",
     lambda c: ausencia_de_datos(c, columnas=("weather", "temperature", "climate"))),
    ("ciega-002", "dificil", "numero", 0,
     "¿Qué capacidad tenía el estadio en el que Julián Álvarez hizo su primer gol en un Mundial?",
     capacidad_del_estadio_del_primer_gol_de_julian_alvarez),
    ("ciega-003", "dificil", "texto", 0,
     "¿Quién ganó la última final que se jugó en el estadio de mayor capacidad?" + EN_INGLES,
     ganador_de_la_ultima_final_en_el_estadio_mas_grande),
    ("ciega-004", "dificil", "texto", 0,
     "¿Quién fue el jugador más joven en recibir el premio al mejor arquero (Golden Glove) de un Mundial?",
     arquero_mas_joven_con_el_golden_glove),
    ("ciega-005", "media", "numero", 0, "¿Cuántos goles se marcaron en el Mundial en el que más goles se marcaron?",
     goles_del_mundial_con_mas_goles),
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
    diferencias = [f"{t['id']}: archivo={guardadas.get(t['id'])} recálculo={t}" for t in tareas(c)
                   if guardadas.get(t["id"]) != t]
    return diferencias + [f"{i}: sobra en el archivo" for i in set(guardadas) - {d[0] for d in DEFINICIONES}]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--escribir", action="store_true")
    parser.add_argument("--db", type=Path, default=DB)
    argumentos = parser.parse_args()
    conexion = sqlite3.connect(argumentos.db)
    if argumentos.escribir:
        TAREAS_JSON.write_text(json.dumps(tareas(conexion), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Escrito {TAREAS_JSON}")
        return
    diferencias = comparar(conexion)
    print("\n".join(diferencias) or f"{len(DEFINICIONES)} de {len(DEFINICIONES)} tareas coinciden con el recálculo")
    sys.exit(1 if diferencias else 0)


if __name__ == "__main__":
    main()
