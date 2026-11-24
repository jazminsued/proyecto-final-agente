"""Herramientas del Bloque 2: el conjunto "propias" (se elige en config.toml, [herramientas] conjunto).

Diseño y motivos: herramientas/DISENO.md. Resumen:
  - nuevas:      plantel, premios, estadios
  - rediseñadas: partidos (filtros, orden, conteos, resumen) y buscar_goles (reemplaza a `goles`)
  - mejorada:    buscar_torneos (siempre dice qué años cubre la base)
  - del kit:     goleadores, buscar_jugador, calcular, terminar

Reglas que seguimos (clase 12 §4.4): que la llamada simple devuelva lo correcto, salida barata, errores
que enseñan, pocas y que no se pisen. Las funciones devuelven datos o {"error": ...}; no levantan
excepciones por datos que faltan. Reutilizan el acceso a la base del módulo del kit.
"""
from collections import Counter

from herramientas import mundial
from herramientas.mundial import (_aviso_de_recorte, _coincidencias, _dato, _error_torneo, _ficha,
                                  _ficha_jugador, _id_torneo, _normalizar, _sql, buscar_jugador, calcular,
                                  goleadores)

MAX_DETALLE = 8        # con hasta tantos partidos, se muestra el detalle completo (con goles)
MAX_RESUMEN = 80       # tope de líneas de resumen
MAX_GOLES = 30         # tope de goles listados

ETAPAS = {  # cómo la pide el modelo → cómo está en la base
    "grupos": ["group stage"], "segunda fase de grupos": ["second group stage"], "ronda final": ["final round"],
    "octavos": ["round of 16"], "cuartos": ["quarter-finals", "quarter-final"],
    "semifinal": ["semi-finals", "semi-final"], "tercer puesto": ["third-place match"], "final": ["final"],
}
POSICIONES = {"arquero": "goal keeper", "defensor": "defender", "mediocampista": "midfielder",
              "delantero": "forward"}
PERIODOS = {"primer_tiempo": "first half%", "segundo_tiempo": "second half%", "alargue": "extra time%"}
PREMIOS = {"mejor_jugador": "Golden Ball", "segundo_mejor_jugador": "Silver Ball",
           "tercer_mejor_jugador": "Bronze Ball", "goleador": "Golden Boot", "segundo_goleador": "Silver Boot",
           "tercer_goleador": "Bronze Boot", "mejor_arquero": "Golden Glove", "mejor_joven": "Best Young Player"}


def _error(mensaje: str, **extra) -> dict:
    return {"error": mensaje, **extra}


def cobertura() -> str:
    filas = _sql("SELECT tournament_name LIKE '%Women%' AS fem, MIN(year) AS desde, MAX(year) AS hasta, "
                 "COUNT(*) AS n FROM tournaments GROUP BY fem ORDER BY fem")
    partes = [f"{'femeninos' if f['fem'] else 'masculinos'} {f['desde']}–{f['hasta']} ({f['n']} torneos)" for f in filas]
    return "La base tiene los Mundiales " + " y ".join(partes) + ". Otros años no están."


def _etapas_de(etapa: str) -> list[str] | None:
    clave = _normalizar(etapa).strip()
    for nombre, en_base in ETAPAS.items():
        if clave == nombre or clave in en_base:
            return en_base
    return None


def _nombre_jugador(given: str, family: str) -> str:
    return " ".join(p for p in (_dato(given), family) if p)


# --- buscar_torneos (mejorada) ------------------------------------------------------------------

def buscar_torneos(campeon: str | None = None, anio: int | None = None, femenino: bool = False):
    resultado = mundial.buscar_torneos(campeon=campeon, anio=anio, femenino=femenino)
    if isinstance(resultado, dict):                              # error del kit
        return {**resultado, "cobertura": cobertura()}
    return {"cobertura": cobertura(), "torneos": resultado}


# --- partidos (rediseñada) ----------------------------------------------------------------------

def _filas_partidos(torneo, equipo, rival, etapa, alargue, penales):
    condiciones, parametros = [], []
    if torneo is not None:
        if _id_torneo(torneo) is None:
            return None, _error_torneo(torneo)
        condiciones.append("t.year = ?"); parametros.append(int(torneo))
    for valor in (equipo, rival):
        if valor:
            condiciones.append("(lower(m.home_team_name) = lower(?) OR lower(m.away_team_name) = lower(?))")
            parametros += [valor, valor]
    if etapa:
        en_base = _etapas_de(etapa)
        if en_base is None:
            return None, _error(f"Etapa desconocida: «{etapa}».", etapas_validas=list(ETAPAS))
        condiciones.append(f"m.stage_name IN ({', '.join('?' * len(en_base))})"); parametros += en_base
    if alargue is not None:
        condiciones.append("m.extra_time = ?"); parametros.append(int(bool(alargue)))
    if penales is not None:
        condiciones.append("m.penalty_shootout = ?"); parametros.append(int(bool(penales)))
    if not condiciones:
        return None, _error("Pedí partidos con al menos un filtro: torneo, equipo, etapa, alargue o penales.")
    filas = _sql("SELECT m.*, t.year FROM matches m JOIN tournaments t USING (tournament_id) WHERE "
                 + " AND ".join(condiciones) + " ORDER BY m.match_date, m.match_id", *parametros)
    return filas, None


def _ganador(f) -> str:
    if f["result"] == "home team win":
        return f["home_team_name"]
    if f["result"] == "away team win":
        return f["away_team_name"]
    return "empate"


def _linea(f) -> str:
    extra = []
    if int(f["extra_time"]):
        extra.append("alargue")
    if int(f["penalty_shootout"]):
        extra.append(f"penales {f['score_penalties']}")
    return (f"{f['match_date']} · {f['stage_name']} · {f['home_team_name']} {f['score']} {f['away_team_name']}"
            + (f" ({', '.join(extra)})" if extra else ""))


def _detalle(f) -> dict:
    goles = _sql("SELECT given_name, family_name, team_name, minute_label, match_period, own_goal, penalty "
                 "FROM goals WHERE match_id = ? ORDER BY minute_regulation, minute_stoppage", f["match_id"])
    return {"torneo": f["year"], "fecha": f["match_date"], "etapa": f["stage_name"], "local": f["home_team_name"],
            "visitante": f["away_team_name"], "resultado": f["score"], "alargue": bool(int(f["extra_time"])),
            "penales": f["score_penalties"] if int(f["penalty_shootout"]) else None, "ganador": _ganador(f),
            "estadio": f["stadium_name"], "ciudad": f["city_name"],
            "goles": [{"minuto": g["minute_label"], "jugador": _nombre_jugador(g["given_name"], g["family_name"]),
                       "para": g["team_name"],
                       "tipo": "en contra" if int(g["own_goal"]) else "penal" if int(g["penalty"]) else "jugada"}
                      for g in goles]}


def _balance(filas, equipo: str) -> dict:
    """Lo que hizo una selección en esos partidos (sin contar las definiciones por penales)."""
    ganados = empatados = perdidos = a_favor = en_contra = 0
    for f in filas:
        local = f["home_team_name"].casefold() == equipo.casefold()
        propios, ajenos = (f["home_team_score"], f["away_team_score"]) if local else (f["away_team_score"], f["home_team_score"])
        a_favor += int(propios); en_contra += int(ajenos)
        ganador = _ganador(f)
        if ganador == "empate":
            empatados += 1
        elif ganador.casefold() == equipo.casefold():
            ganados += 1
        else:
            perdidos += 1
    return {"equipo": equipo, "jugados": len(filas), "ganados": ganados, "empatados": empatados,
            "perdidos": perdidos, "goles_a_favor": a_favor, "goles_en_contra": en_contra,
            "nota": "ganados/perdidos cuentan la definición por penales; los goles no la cuentan"}


def partidos(torneo: int | None = None, equipo: str | None = None, rival: str | None = None,
             etapa: str | None = None, alargue: bool | None = None, penales: bool | None = None,
             ordenar_por: str | None = None, n: int | None = None, contar_por: str | None = None):
    filas, error = _filas_partidos(torneo, equipo, rival, etapa, alargue, penales)
    if error:
        return error
    respuesta = {"total": len(filas)}
    if not filas:
        return {**respuesta, "aviso": "Ningún partido cumple esos filtros."}
    if equipo:
        respuesta["balance"] = _balance(filas, filas[0]["home_team_name"] if filas[0]["home_team_name"].casefold()
                                        == equipo.casefold() else filas[0]["away_team_name"])
        if torneo is not None:
            respuesta["balance"]["ultima_etapa"] = filas[-1]["stage_name"]
    if contar_por:
        campos = {"estadio": "stadium_name", "ciudad": "city_name", "torneo": "year", "etapa": "stage_name"}
        if contar_por not in campos:
            return _error(f"contar_por tiene que ser uno de: {', '.join(campos)}.")
        conteo = Counter(f[campos[contar_por]] for f in filas).most_common()
        return {**respuesta, "conteo": [{contar_por: k, "partidos": v} for k, v in conteo]}
    if ordenar_por == "goles":
        filas = sorted(filas, key=lambda f: -(int(f["home_team_score"]) + int(f["away_team_score"])))
        filas = filas[: int(n or 5)]
    elif ordenar_por not in (None, "fecha"):
        return _error("ordenar_por tiene que ser «goles» o «fecha».")
    elif n:
        filas = filas[: int(n)]
    if len(filas) <= MAX_DETALLE:
        return {**respuesta, "partidos": [_detalle(f) for f in filas]}
    return {**respuesta, "partidos": [_linea(f) for f in filas[:MAX_RESUMEN]],
            **({"aviso": f"Se muestran {MAX_RESUMEN} de {len(filas)}; usá filtros."} if len(filas) > MAX_RESUMEN else {})}


# --- buscar_goles (reemplaza a `goles`) ---------------------------------------------------------

def buscar_goles(jugador: str | None = None, torneo: int | None = None, equipo: str | None = None,
                 etapa: str | None = None, tipo: str | None = None, periodo: str | None = None,
                 posicion: str | None = None, ordenar_por: str = "fecha", n: int = MAX_GOLES):
    condiciones, parametros = [], []
    if jugador:
        encontrados = _coincidencias(jugador)
        if not encontrados:
            return _error(f"No encontré ningún jugador que coincida con «{jugador}».")
        if len(encontrados) > 1 and torneo is not None:   # si el torneo desambigua, se elige solo
            id_t = _id_torneo(torneo)
            de_ese_torneo = [j for j in encontrados if id_t and _sql(
                "SELECT 1 FROM squads WHERE player_id = ? AND tournament_id = ?", j["id"], id_t)]
            if len(de_ese_torneo) == 1:
                encontrados = de_ese_torneo
        if len(encontrados) > 1:
            candidatos = [_ficha_jugador(j) for j in encontrados[:5]]
            if len(encontrados) > 5:
                candidatos.append(_aviso_de_recorte(len(encontrados)))
            return _error("Ambiguo: hay más de un jugador con ese nombre. Volvé a llamar con el id del que "
                          "corresponda (el campo `id` de abajo), en el parámetro `jugador`.", candidatos=candidatos)
        condiciones.append("g.player_id = ?"); parametros.append(encontrados[0]["id"])
    if torneo is not None:
        if _id_torneo(torneo) is None:
            return _error_torneo(torneo)
        condiciones.append("t.year = ?"); parametros.append(int(torneo))
    if equipo:
        condiciones.append("lower(g.team_name) = lower(?)"); parametros.append(equipo)
    if etapa:
        en_base = _etapas_de(etapa)
        if en_base is None:
            return _error(f"Etapa desconocida: «{etapa}».", etapas_validas=list(ETAPAS))
        condiciones.append(f"g.stage_name IN ({', '.join('?' * len(en_base))})"); parametros += en_base
    if tipo:
        tipos = {"jugada": "g.own_goal = 0 AND g.penalty = 0", "penal": "g.penalty = 1", "en_contra": "g.own_goal = 1"}
        if tipo not in tipos:
            return _error("tipo tiene que ser «jugada», «penal» o «en_contra».")
        condiciones.append(tipos[tipo])
    if periodo:
        if periodo not in PERIODOS:
            return _error(f"periodo tiene que ser uno de: {', '.join(PERIODOS)}.")
        condiciones.append("g.match_period LIKE ?"); parametros.append(PERIODOS[periodo])
    unir_plantel = ""
    if posicion:
        if posicion not in POSICIONES:
            return _error(f"posicion tiene que ser una de: {', '.join(POSICIONES)}.")
        unir_plantel = "JOIN squads s ON s.player_id = g.player_id AND s.tournament_id = g.tournament_id"
        condiciones.append("s.position_name = ?"); parametros.append(POSICIONES[posicion])
    if not condiciones:
        return _error("Pedí goles con al menos un filtro: jugador, torneo, equipo, etapa, tipo, periodo o posicion.")
    orden = {"fecha": "g.match_date, g.minute_regulation, g.minute_stoppage",
             "minuto": "g.minute_regulation, g.minute_stoppage, g.match_date"}.get(ordenar_por)
    if orden is None:
        return _error("ordenar_por tiene que ser «fecha» o «minuto».")
    filas = _sql(f"SELECT g.*, t.year FROM goals g JOIN tournaments t USING (tournament_id) {unir_plantel} "
                 f"WHERE {' AND '.join(condiciones)} ORDER BY {orden}", *parametros)
    respuesta = {"total": len(filas), "en_contra": sum(int(f["own_goal"]) for f in filas),
                 "de_penal": sum(int(f["penalty"]) for f in filas)}
    if jugador:
        respuesta["jugador"] = encontrados[0]["nombre"]
        respuesta["por_torneo"] = dict(Counter(str(f["year"]) for f in filas if not int(f["own_goal"])))
    if not filas:
        return {**respuesta, "aviso": "Ningún gol cumple esos filtros."}
    mostrados = filas[: max(1, int(n))]
    respuesta["goles"] = [{"torneo": f["year"], "fecha": f["match_date"], "partido": f["match_name"],
                           "etapa": f["stage_name"], "minuto": f["minute_label"], "periodo": f["match_period"],
                           "autor": _nombre_jugador(f["given_name"], f["family_name"]), "para": f["team_name"],
                           "tipo": "en contra" if int(f["own_goal"]) else "penal" if int(f["penalty"]) else "jugada"}
                          for f in mostrados]
    if len(filas) > len(mostrados):
        respuesta["aviso"] = f"Se muestran {len(mostrados)} de {len(filas)}."
    return respuesta


# --- plantel (nueva) ----------------------------------------------------------------------------

ORDENES_PLANTEL = {  # orden pedido → (campo destacado, cómo ordenar)
    "mas_joven": "el_mas_joven", "mas_viejo": "el_mas_viejo",
    "dorsal_mas_alto": "el_de_dorsal_mas_alto", "dorsal_mas_bajo": "el_de_dorsal_mas_bajo",
}


def plantel(torneo: int, seleccion: str | None = None, posicion: str | None = None,
            orden: str = "mas_joven", n: int = 10):
    """Los extremos los resuelve la herramienta, no el modelo: ordena y nombra al primero (clase 12 §4.3–4.4).
    Cubre una familia de preguntas (el más joven, el mayor, el dorsal más alto o más bajo), no una sola."""
    if orden not in ORDENES_PLANTEL:
        return _error(f"orden tiene que ser uno de: {', '.join(ORDENES_PLANTEL)}.")
    id_torneo = _id_torneo(torneo)
    if id_torneo is None:
        return _error_torneo(torneo)
    condiciones, parametros = ["s.tournament_id = ?"], [id_torneo]
    if seleccion:
        condiciones.append("lower(s.team_name) = lower(?)"); parametros.append(seleccion)
    if posicion:
        if posicion not in POSICIONES:
            return _error(f"posicion tiene que ser una de: {', '.join(POSICIONES)}.")
        condiciones.append("s.position_name = ?"); parametros.append(POSICIONES[posicion])
    filas = _sql("SELECT s.player_id, s.team_name, s.shirt_number, s.position_name, p.given_name, p.family_name, "
                 "p.birth_date FROM squads s JOIN players p USING (player_id) WHERE " + " AND ".join(condiciones),
                 *parametros)
    if not filas:
        return _error(f"No hay jugadores para ese filtro en el Mundial {torneo}."
                      + (" Revisá el nombre de la selección (en inglés)." if seleccion else ""))
    if orden in ("mas_joven", "mas_viejo"):     # sin fecha de nacimiento, siempre al final
        con_fecha = sorted((f for f in filas if _dato(f["birth_date"])), key=lambda f: f["birth_date"],
                           reverse=(orden == "mas_joven"))
        filas = con_fecha + [f for f in filas if not _dato(f["birth_date"])]
    else:                                         # sin dorsal, siempre al final
        con_dorsal = sorted((f for f in filas if int(f["shirt_number"] or 0) > 0),
                            key=lambda f: int(f["shirt_number"]), reverse=(orden == "dorsal_mas_alto"))
        filas = con_dorsal + [f for f in filas if int(f["shirt_number"] or 0) <= 0]
    inicio = _sql("SELECT start_date FROM tournaments WHERE tournament_id = ?", id_torneo)[0]["start_date"]

    def edad(nacimiento):
        if not nacimiento:
            return None
        n_, i_ = nacimiento.split("-"), inicio.split("-")
        return int(i_[0]) - int(n_[0]) - ((int(i_[1]), int(i_[2])) < (int(n_[1]), int(n_[2])))

    jugadores = [{"jugador": _nombre_jugador(f["given_name"], f["family_name"]), "id": f["player_id"],
                  "seleccion": f["team_name"], "nacimiento": _dato(f["birth_date"]),
                  "edad_al_empezar_el_mundial": edad(_dato(f["birth_date"])),
                  "posicion": f["position_name"], "dorsal": int(f["shirt_number"] or 0)}
                 for f in filas[: max(1, int(n))]]
    # Impedir en vez de advertir (clase 12 §4.3): el primero queda nombrado, no hay que comparar fechas.
    return {"torneo": int(torneo), "seleccion": seleccion or "todas", "total": len(filas),
            ORDENES_PLANTEL[orden]: jugadores[0], "orden": orden, "jugadores": jugadores}


# --- premios (nueva) ----------------------------------------------------------------------------

def premios(torneo: int, premio: str | None = None):
    id_torneo = _id_torneo(torneo)
    if id_torneo is None:
        return _error_torneo(torneo)
    condiciones, parametros = ["tournament_id = ?"], [id_torneo]
    if premio:
        if premio not in PREMIOS:
            return _error(f"premio tiene que ser uno de: {', '.join(PREMIOS)}.")
        condiciones.append("award_name = ?"); parametros.append(PREMIOS[premio])
    filas = _sql("SELECT award_name, given_name, family_name, player_id, team_name, shared FROM award_winners "
                 "WHERE " + " AND ".join(condiciones) + " ORDER BY award_id", *parametros)
    if not filas:
        return {"torneo": int(torneo), "premios": [], "aviso": "La base no registra ese premio en ese Mundial."}
    nombres = {v: k for k, v in PREMIOS.items()}
    return {"torneo": int(torneo),
            "premios": [{"premio": nombres.get(f["award_name"], f["award_name"]), "nombre_oficial": f["award_name"],
                         "jugador": _nombre_jugador(f["given_name"], f["family_name"]), "id": f["player_id"],
                         "seleccion": f["team_name"], "compartido": bool(int(f["shared"]))} for f in filas]}


# --- estadios (nueva) ---------------------------------------------------------------------------

def estadios(torneo: int | None = None, n: int = 5):
    condicion, parametros = "", []
    if torneo is not None:
        if _id_torneo(torneo) is None:
            return _error_torneo(torneo)
        condicion, parametros = "WHERE t.year = ?", [int(torneo)]
    filas = _sql("SELECT s.stadium_name, s.city_name, s.country_name, s.stadium_capacity, "
                 "GROUP_CONCAT(DISTINCT t.year) AS anios, COUNT(*) AS partidos FROM matches m "
                 "JOIN stadiums s USING (stadium_id) JOIN tournaments t USING (tournament_id) "
                 f"{condicion} GROUP BY s.stadium_id", *parametros)
    con_capacidad = [f for f in filas if str(f["stadium_capacity"]).isdigit()]
    con_capacidad.sort(key=lambda f: -int(f["stadium_capacity"]))
    return {"total_estadios": len(filas), "orden": "de mayor a menor capacidad",
            "nota": "La capacidad es la que registra la base para cada estadio.",
            "estadios": [{"estadio": f["stadium_name"], "ciudad": f["city_name"], "pais": f["country_name"],
                          "capacidad": int(f["stadium_capacity"]),
                          "mundiales": sorted(int(a) for a in str(f["anios"]).split(",")),
                          "partidos": f["partidos"]} for f in con_capacidad[: max(1, int(n))]]}


# --- esquemas JSON ------------------------------------------------------------------------------

_K = mundial.FICHAS_POR_NOMBRE
FICHAS_POR_NOMBRE = {
    "buscar_torneos": _ficha(
        "buscar_torneos",
        "Busca Mundiales de fútbol: año, sede, campeón y fecha de la final. Siempre devuelve también "
        "`cobertura`: qué años tiene la base (un año que no está ahí no se puede responder). Los nombres de "
        "las selecciones están en inglés.",
        _K["buscar_torneos"]["function"]["parameters"]["properties"]),
    "partidos": _ficha(
        "partidos",
        "Partidos de Mundiales, filtrados. Devuelve `total` (ya contado) y los partidos: con pocos, el detalle "
        "con goles, minutos y ganador; con muchos, una línea por partido. Con `equipo` agrega `balance`: "
        "jugados, ganados, goles a favor y en contra, y la última etapa a la que llegó. Usá `contar_por` para "
        "contar partidos por estadio, ciudad, torneo o etapa, y `ordenar_por=\"goles\"` para los de más goles.",
        {"torneo": {"type": "integer", "description": "Año del Mundial. Sin esto, busca en todos"},
         "equipo": {"type": "string", "description": "Selección, en inglés"},
         "rival": {"type": "string", "description": "Otra selección, en inglés: partidos entre `equipo` y `rival`"},
         "etapa": {"type": "string", "enum": list(ETAPAS)},
         "alargue": {"type": "boolean", "description": "true: solo los que fueron a alargue"},
         "penales": {"type": "boolean", "description": "true: solo los definidos por penales"},
         "ordenar_por": {"type": "string", "enum": ["fecha", "goles"]},
         "n": {"type": "integer", "description": "Cuántos partidos mostrar"},
         "contar_por": {"type": "string", "enum": ["estadio", "ciudad", "torneo", "etapa"]}}),
    "buscar_goles": _ficha(
        "buscar_goles",
        "Goles de Mundiales, uno por uno: torneo, fecha, partido, etapa, minuto, período y si fue de jugada, "
        "de penal o en contra. Devuelve `total` (ya contado). Con `jugador`, también sus goles por torneo "
        "(sin contar goles en contra). `equipo` es la selección a la que se le contó el gol.",
        {"jugador": {"type": "string", "description": "Apellido o nombre completo, o el id que devolvió otra herramienta. No inventes ids"},
         "torneo": {"type": "integer", "description": "Año del Mundial"},
         "equipo": {"type": "string", "description": "Selección, en inglés"},
         "etapa": {"type": "string", "enum": list(ETAPAS)},
         "tipo": {"type": "string", "enum": ["jugada", "penal", "en_contra"]},
         "periodo": {"type": "string", "enum": list(PERIODOS)},
         "posicion": {"type": "string", "enum": list(POSICIONES), "description": "Posición del autor en ese Mundial"},
         "ordenar_por": {"type": "string", "enum": ["fecha", "minuto"]},
         "n": {"type": "integer", "description": "Cuántos goles mostrar (por defecto 30)"}}),
    "goleadores": _K["goleadores"],
    "buscar_jugador": _ficha(
        "buscar_jugador",
        "Datos de un jugador o jugadora de Mundiales: id, fecha de nacimiento, selecciones y torneos jugados.",
        {"nombre": {"type": "string", "description": "Apellido o nombre completo, o el id que devolvió otra herramienta. No inventes ids"}},
        ("nombre",)),
    "plantel": _ficha(
        "plantel",
        "Jugadores convocados a un Mundial (todos, o los de una selección), con fecha de nacimiento, posición "
        "y edad al empezar el Mundial. Es la herramienta para los extremos: el más joven, el mayor, el dorsal "
        "más alto o el más bajo. Devuelve al primero ya nombrado (por ejemplo `el_mas_joven`) y la lista ordenada.",
        {"torneo": {"type": "integer", "description": "Año del Mundial"},
         "seleccion": {"type": "string", "description": "En inglés. Sin esto, todas las selecciones del Mundial"},
         "posicion": {"type": "string", "enum": list(POSICIONES)},
         "orden": {"type": "string", "enum": list(ORDENES_PLANTEL), "description": "Por defecto, mas_joven"},
         "n": {"type": "integer", "description": "Cuántos jugadores mostrar (por defecto 10)"}},
        ("torneo",)),
    "premios": _ficha(
        "premios",
        "Premios individuales de un Mundial: mejor jugador (Golden Ball), goleador (Golden Boot), mejor arquero "
        "(Golden Glove), mejor joven (Best Young Player), y los segundos y terceros puestos. Ojo: `mejor_joven` "
        "es un premio a un buen jugador joven, NO el jugador de menor edad; para saber quién era el más joven "
        "o el mayor, usá `plantel`.",
        {"torneo": {"type": "integer", "description": "Año del Mundial"},
         "premio": {"type": "string", "enum": list(PREMIOS), "description": "Sin esto, todos los premios"}},
        ("torneo",)),
    "estadios": _ficha(
        "estadios",
        "Estadios donde se jugaron Mundiales, de mayor a menor capacidad, con ciudad, país, en qué Mundiales "
        "se usaron y cuántos partidos se jugaron ahí.",
        {"torneo": {"type": "integer", "description": "Año del Mundial. Sin esto, todos los estadios"},
         "n": {"type": "integer", "description": "Cuántos estadios mostrar (por defecto 5)"}}),
    "calcular": _K["calcular"],
    "terminar": _K["terminar"],
}

ORDEN_HERRAMIENTAS = ["buscar_torneos", "partidos", "buscar_goles", "goleadores", "buscar_jugador", "plantel",
                      "premios", "estadios", "calcular", "terminar"]
FICHAS = [FICHAS_POR_NOMBRE[nombre] for nombre in ORDEN_HERRAMIENTAS]

HERRAMIENTAS = {"buscar_torneos": buscar_torneos, "partidos": partidos, "buscar_goles": buscar_goles,
                "goleadores": goleadores, "buscar_jugador": buscar_jugador, "plantel": plantel,
                "premios": premios, "estadios": estadios, "calcular": calcular}
