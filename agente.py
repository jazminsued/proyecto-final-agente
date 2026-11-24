"""Tu loop. El kit trae todo lo demás; acá falta `bucle`.

    uv run agente.py -p "¿Qué edad tenía el goleador del Mundial 1978 el día de la final?" --log trazas/mi_corrida
    uv run agente.py -p "..." --tarea mun-024 --log trazas/mi_corrida --config config.toml

Ya está hecho: leer y validar `config.toml`, abrir la traza y escribir `corrida_inicio` con la
configuración y la versión de Ollama, y escribir `corrida_fin` cuando `bucle` devuelve.
Sin implementar `bucle`, esto termina con estado `error` y no responde nada.

Lo que tiene que resolver `bucle` (Bloque 1, sección 4 del enunciado):
  1. el ciclo: llamar al modelo, ejecutar cada llamada a herramienta y devolver un resultado por
     llamada, hasta que el modelo termine;
  2. el contrato de herramientas: `FICHAS` trae los esquemas y `HERRAMIENTAS` las funciones;
  3. la salida mal formada: JSON roto, herramienta inexistente, argumentos del tipo equivocado;
  4. las herramientas que fallan: excepciones, resultados vacíos, timeouts;
  5. el contexto: recortar los resultados largos (`contexto.tope_resultado_caracteres`);
  6. los reintentos ante errores del servidor del modelo, con límite;
  7. la parada: tope de pasos y de tokens, y `terminar(respuesta, motivo)`, con `respuesta = None`
     cuando los datos no alcanzan;
  8. las trazas: un evento por cada cosa que pasa, con el esquema de la sección 7 del enunciado.

Qué usar:
  llm.chat(mensajes, modelo=..., num_ctx=..., herramientas=FICHAS)  -> llm.Respuesta
      una llamada; levanta llm.LLMError (y llm.ContextOverflow si el prompt no entra)
  registro.evento("llamada_modelo", paso=1, modelo=..., num_ctx=..., tokens_entrada=...,
                  tokens_salida=..., duracion_ms=...)
  HERRAMIENTAS[nombre](**argumentos)  -> datos, o {"error": ...}
"""
import argparse
import ast
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as TiempoAgotado
from pathlib import Path

import config as configuracion
import llm
from herramientas import propias
from herramientas.mundial import FICHAS, HERRAMIENTAS
from trazas.registro import Registro, SinRegistro

RAIZ = Path(__file__).resolve().parent


# =================================================================================================
# 1 · Las instrucciones que lee el modelo al empezar (el "mensaje de sistema").
#     Decisión nuestra: reglas cortas y concretas. La 5 es la que pide el enunciado: si los datos
#     no alcanzan, se niega con respuesta = null en lugar de inventar.
# =================================================================================================
SISTEMA = """Respondés preguntas sobre los Mundiales de fútbol usando SOLO las herramientas.
Reglas:
1. No respondas de memoria. Cada dato de tu respuesta tiene que salir de un resultado de herramienta.
2. Para cualquier cuenta o diferencia entre fechas usá `calcular`; no hagas cuentas de cabeza.
3. Los nombres de las selecciones están en inglés (Netherlands, Germany, Brazil...).
4. Siempre terminás llamando a la herramienta `terminar(respuesta, motivo)`. Nunca escribas la respuesta como texto suelto.
5. Si las herramientas no tienen el dato que pide la pregunta (un Mundial que no está en la base, o un dato que la base no registra), llamá a `terminar` con respuesta null y en `motivo` decí qué dato falta. No inventes.
6. En `respuesta` poné solo lo que pide el formato de la pregunta, sin explicaciones ni unidades."""

EMPUJON = ("No llamaste a ninguna herramienta. Para terminar tenés que llamar a `terminar(respuesta, motivo)`; "
           "si todavía te falta un dato, pedilo con una herramienta.")


# =================================================================================================
# 2 · Validar el pedido del modelo ANTES de ejecutarlo (salida mal formada).
#     Hecho a mano, con la biblioteca estándar: el enunciado no deja usar librerías en el Bloque 1.
#     Si algo está mal, el mensaje dice qué falló, qué se esperaba y qué hacer (un "error que enseña").
# =================================================================================================
FICHAS_POR_NOMBRE = {f["function"]["name"]: f["function"] for f in FICHAS}


def conjunto_de_herramientas(config: dict) -> tuple[list, dict, dict]:
    """[herramientas] conjunto: "kit" (Bloque 1, herramientas/mundial.py) o "propias" (Bloque 2,
    herramientas/propias.py). Devuelve (fichas, fichas_por_nombre, funciones)."""
    conjunto = config.get("herramientas", {}).get("conjunto", "kit")
    if conjunto == "kit":
        return FICHAS, FICHAS_POR_NOMBRE, HERRAMIENTAS
    if conjunto == "propias":
        return propias.FICHAS, {f["function"]["name"]: f["function"] for f in propias.FICHAS}, propias.HERRAMIENTAS
    raise configuracion.ConfigError(f"herramientas.conjunto desconocido: {conjunto!r} (tiene que ser kit o propias)")


def _cumple_tipo(valor, tipo) -> bool:
    tipos = tipo if isinstance(tipo, list) else [tipo]
    for t in tipos:
        if t == "integer" and isinstance(valor, int) and not isinstance(valor, bool):
            return True
        if t == "number" and isinstance(valor, (int, float)) and not isinstance(valor, bool):
            return True
        if (t == "string" and isinstance(valor, str)) or (t == "boolean" and isinstance(valor, bool)):
            return True
        if t == "null" and valor is None:
            return True
    return False


def firma(nombre: str, fichas_por_nombre: dict | None = None) -> str:
    """goleadores(torneo: integer, n: integer opcional): lo que se le muestra al modelo en un error."""
    esquema = (fichas_por_nombre or FICHAS_POR_NOMBRE)[nombre]["parameters"]
    obligatorios = esquema.get("required", [])
    partes = [f"{k}: {v.get('type')}{'' if k in obligatorios else ' opcional'}"
              for k, v in esquema.get("properties", {}).items()]
    return f"{nombre}({', '.join(partes)})"


def leer_argumentos(crudos) -> tuple[dict | None, str | None]:
    """Ollama suele dar un dict; si llega texto, se intenta leer como JSON. Devuelve (args, error)."""
    if crudos is None:
        return {}, None
    if isinstance(crudos, dict):
        return crudos, None
    if isinstance(crudos, str):
        try:
            leidos = json.loads(crudos) if crudos.strip() else {}
        except json.JSONDecodeError as error:
            return None, f"Los argumentos no son JSON válido ({error.msg}). Escribilos como un objeto JSON."
        if isinstance(leidos, dict):
            return leidos, None
    return None, "Los argumentos tienen que ser un objeto JSON, por ejemplo {\"torneo\": 1978}."


def validar(nombre: str, args: dict, fichas_por_nombre: dict | None = None) -> str | None:
    """None si el pedido se puede ejecutar; si no, un mensaje para el modelo."""
    fichas_por_nombre = fichas_por_nombre or FICHAS_POR_NOMBRE
    if nombre not in fichas_por_nombre:
        return f"No existe la herramienta `{nombre}`. Las que hay son: {', '.join(fichas_por_nombre)}."
    esquema = fichas_por_nombre[nombre]["parameters"]
    propiedades = esquema.get("properties", {})
    problemas = [f"falta `{k}`" for k in esquema.get("required", []) if k not in args]
    problemas += [f"`{k}` no existe" for k in args if k not in propiedades]
    problemas += [f"`{k}` debería ser {propiedades[k]['type']} y llegó {json.dumps(v, ensure_ascii=False)}"
                  for k, v in args.items() if k in propiedades and not _cumple_tipo(v, propiedades[k]["type"])]
    problemas += [f"`{k}` tiene que ser uno de {propiedades[k]['enum']} y llegó {json.dumps(v, ensure_ascii=False)}"
                  for k, v in args.items() if k in propiedades and "enum" in propiedades[k]
                  and v is not None and v not in propiedades[k]["enum"]]
    if problemas:
        return (f"Argumentos inválidos para `{nombre}`: {'; '.join(problemas)}. "
                f"La herramienta espera {firma(nombre, fichas_por_nombre)}. Corregí el pedido y volvé a intentar.")
    return None


# =================================================================================================
# 3 · Ejecutar una herramienta sin que el agente se caiga (herramientas que fallan).
#     Excepción → error; tarda demasiado → error; resultado vacío → aviso. Todo vuelve al modelo.
# =================================================================================================
_EJECUTOR = ThreadPoolExecutor(max_workers=1)


def ejecutar(nombre: str, args: dict, timeout_s: float, funciones: dict | None = None) -> tuple[object, bool]:
    """Devuelve (resultado, ok)."""
    futuro = _EJECUTOR.submit((funciones or HERRAMIENTAS)[nombre], **args)
    try:
        resultado = futuro.result(timeout=timeout_s)
    except TiempoAgotado:
        return {"error": f"La herramienta `{nombre}` tardó más de {timeout_s:g} s y se cortó."}, False
    except Exception as error:  # cualquier falla de la herramienta vuelve como observación
        return {"error": f"La herramienta `{nombre}` falló: {type(error).__name__}: {error}"}, False
    if resultado in (None, [], {}, ""):
        return {"aviso": "La herramienta no devolvió resultados. Probá otro argumento o, si el dato no "
                         "existe en la base, terminá con respuesta null."}, True
    if isinstance(resultado, dict) and "error" in resultado:
        return resultado, False
    return resultado, True


# =================================================================================================
# 4 · Recortar resultados largos (contexto). Cada resultado se relee en todas las vueltas que siguen,
#     así que no dejamos que uno solo llene la ventana. El aviso le dice al modelo que hay más.
# =================================================================================================
def recortar(texto: str, tope: int) -> tuple[str, bool]:
    if len(texto) <= tope:
        return texto, False
    return (texto[:tope] + f"\n[RECORTADO: se muestran {tope} de {len(texto)} caracteres. "
                           "Si te falta algo, pedilo con un filtro más específico.]"), True


# =================================================================================================
# 5 · Llamar al modelo con reintentos (errores del servidor). Espera 1 s, 2 s, 4 s...
#     Si el prompt no entra en num_ctx (ContextOverflow) no se reintenta: daría lo mismo.
# =================================================================================================
def llamar_modelo(mensajes: list, config: dict, registro, paso: int, *, herramientas=FICHAS,
                  formato: dict | None = None) -> llm.Respuesta:
    m = config["modelo"]
    max_reintentos = config["frenos"].get("max_reintentos", 3)
    for intento in range(1, max_reintentos + 2):
        try:
            return llm.chat(mensajes, modelo=m["nombre"], num_ctx=m["num_ctx"], temperatura=m["temperatura"],
                            semilla=m["semilla"], think=m["think"], num_predict=m["num_predict"],
                            herramientas=herramientas, formato=formato, timeout_s=m["timeout_s"])
        except llm.ContextOverflow:
            raise
        except llm.LLMError as error:
            if intento > max_reintentos:
                raise
            registro.evento("reintento_modelo", paso=paso, motivo=str(error)[:200], intento=intento)
            time.sleep(2 ** (intento - 1))
    raise AssertionError("no se llega acá")


# =================================================================================================
# 5b · Cuando el modelo escribe texto en vez de llamar a `terminar` (config [loop] terminar_texto).
#      v0 "recordar": le recordamos usar `terminar`.
#      Opción B "forzar": una llamada más, con la salida RESTRINGIDA a {respuesta, motivo}: Ollama no
#        deja que el modelo escriba otra cosa (decodificación restringida, clase 11 §2.7).
#      Opción C "leer": el programa busca un `terminar(...)` escrito dentro del texto.
# =================================================================================================
FORMATO_FINAL = {"type": "object",
                 "properties": {"respuesta": {"type": ["string", "null"]}, "motivo": {"type": "string"}},
                 "required": ["respuesta", "motivo"]}
PEDIDO_FINAL = ("Dame tu respuesta final como un objeto JSON {\"respuesta\": ..., \"motivo\": ...}. "
                "`respuesta` es solo lo que pide el formato de la pregunta, o null si los datos de las "
                "herramientas no alcanzan para responder. No inventes.")


def forzar_final(mensajes: list, config: dict, registro, paso: int) -> dict | None:
    """Opción B. Devuelve {respuesta, motivo}, o None si ni así salió algo legible."""
    r = llamar_modelo(mensajes + [{"role": "user", "content": PEDIDO_FINAL}], config, registro, paso,
                      herramientas=None, formato=FORMATO_FINAL)
    registro.evento("llamada_modelo", paso=paso, modelo=config["modelo"]["nombre"],
                    num_ctx=config["modelo"]["num_ctx"], tokens_entrada=r.tokens_entrada,
                    tokens_salida=r.tokens_salida, duracion_ms=r.duracion_ms, razon_fin=r.razon_fin,
                    forzada=True)
    try:
        leido = json.loads(r.mensaje.get("content") or "")
    except json.JSONDecodeError:
        return None
    return leido if isinstance(leido, dict) else None


def _valor_literal(nodo):
    """Un argumento escrito como texto: "8", 8, None o null."""
    if isinstance(nodo, ast.Name) and nodo.id in ("null", "None"):
        return None
    return ast.literal_eval(nodo)


def leer_terminar_de_texto(texto: str) -> dict | None:
    """Opción C. Busca en el texto las formas que vimos en las trazas de v0:
         terminar("8", "motivo")                                 (como una llamada de Python)
         {"name": "terminar", "arguments": {"respuesta": ...}}   (el JSON de la llamada, suelto)
         {"respuesta": "9733", "motivo": "..."}                  (solo los argumentos)
    Devuelve {respuesta, motivo}, o None si no encuentra ninguna."""
    texto = texto or ""
    decodificador = json.JSONDecoder()
    for i, caracter in enumerate(texto):                 # 1 · algún objeto JSON dentro del texto
        if caracter != "{":
            continue
        try:
            objeto, _ = decodificador.raw_decode(texto[i:])
        except json.JSONDecodeError:
            continue
        if isinstance(objeto, dict) and objeto.get("name") == "terminar":
            args, _ = leer_argumentos(objeto.get("arguments"))
            if args is not None and "respuesta" in args:
                return args
        if isinstance(objeto, dict) and "respuesta" in objeto:
            return objeto
    coincidencia = re.search(r"terminar\s*\(.*\)", texto, re.DOTALL)   # 2 · terminar(...) como código
    if coincidencia:
        try:
            llamada = ast.parse(coincidencia.group(0), mode="eval").body
            posicionales = [_valor_literal(a) for a in llamada.args]
            por_nombre = {k.arg: _valor_literal(k.value) for k in llamada.keywords}
        except (SyntaxError, ValueError):
            return None
        args = dict(zip(("respuesta", "motivo"), posicionales)) | por_nombre
        if "respuesta" in args:
            return {"respuesta": args["respuesta"], "motivo": str(args.get("motivo", ""))}
    return None


# =================================================================================================
# 5c · DECISIÓN 1 del Bloque 2: el VERIFICADOR (config [decisiones] verificador = true).
#      Antes de aceptar una respuesta final, el programa revisa dos cosas:
#        1. ¿Es en realidad una negación escrita como texto ("no hay datos...")? → se toma como null.
#        2. ¿Cada dato de la respuesta aparece en algún resultado de herramienta de esta corrida?
#           Si no, se rechaza y se le explica al modelo qué hacer (hasta max_rechazos veces).
#      Es el "chequeo de evidencia" de la clase 11 (§3.8): "listo" es una afirmación, y el harness
#      tiene que aportar la evidencia. Ataca las invenciones en las preguntas imposibles.
# =================================================================================================
MARCA_VERIFICADOR = "[verificador]"
NEGACIONES = re.compile(
    r"\b(no hay (datos|informaci[oó]n|registro)|sin datos|no (est[aá]|figura|aparece|se encuentra)n? "
    r"(disponible|registrad|en la base)|no (se )?(puede|pudo|es posible) (determinar|saber|responder|calcular)|"
    r"(la base|los datos) no (tiene|tienen|registra|registran|incluye|incluyen|contiene|contienen)|"
    r"datos? no disponibles?|no se registra)", re.IGNORECASE)
NINGUNO = {"ninguno", "ninguna", "nadie", "0"}


def _plano(texto: str) -> str:
    """Sin tildes y en minúsculas, para comparar textos."""
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFKD", str(texto)) if not unicodedata.combining(c)).casefold()


def _observaciones(mensajes: list) -> str:
    """Todo lo que devolvieron las herramientas en esta corrida (sin los mensajes del propio verificador)."""
    return "\n".join(m.get("content") or "" for m in mensajes
                     if m.get("role") == "tool" and not str(m.get("content", "")).startswith(MARCA_VERIFICADOR))


def _tiene_evidencia(parte: str, observado: str) -> bool:
    parte = parte.strip().rstrip(".")
    if re.fullmatch(r"[+-]?\d+(\.\d+)?", parte):                  # un número: tiene que aparecer como número
        return re.search(rf"(?<![\d.]){re.escape(parte)}(?![\d])", observado) is not None
    if _plano(parte) in NINGUNO:                                   # "ninguno": hace falta un resultado vacío
        return re.search(r'"total": 0\b', observado) is not None or "ningun" in _plano(observado)
    return _plano(parte) in _plano(observado)                      # un texto o una fecha: tal cual


def verificar(respuesta: str | None, mensajes: list) -> tuple[str, list[str]]:
    """Devuelve (veredicto, partes_sin_evidencia). Veredictos: aceptada, negacion, sin_evidencia."""
    if respuesta is None:
        return "aceptada", []
    if NEGACIONES.search(_plano(respuesta)) or NEGACIONES.search(respuesta):
        return "negacion", []
    observado = _observaciones(mensajes)
    partes = [p for p in re.split(r"[;\n]", respuesta) if p.strip()] or [respuesta]
    faltan = [p.strip() for p in partes if not _tiene_evidencia(p, observado)]
    return ("sin_evidencia", faltan) if faltan else ("aceptada", [])


# Segunda etapa del verificador (config [decisiones] verificador_sentido = true): un JUEZ.
# El control por texto deja pasar respuestas que aparecen en los datos pero no responden la pregunta
# (Materazzi era jugador, no árbitro). El juez es una llamada al mismo modelo, en una conversación nueva
# y corta (pregunta, respuesta y datos), con la salida restringida a {respaldada, motivo}.
FORMATO_JUEZ = {"type": "object",
                "properties": {"respaldada": {"type": "boolean"}, "motivo": {"type": "string"}},
                "required": ["respaldada", "motivo"]}
TOPE_DATOS_JUEZ = 12000   # caracteres de resultados que ve el juez (los más recientes)


def pedido_al_juez(pregunta: str, respuesta: str, observado: str) -> str:
    datos = observado[-TOPE_DATOS_JUEZ:]
    return ("Sos un verificador estricto. Tenés una pregunta sobre Mundiales de fútbol, una respuesta propuesta y "
            "los DATOS que devolvieron las herramientas.\n\n"
            f"PREGUNTA: {pregunta}\n\nRESPUESTA PROPUESTA: {respuesta}\n\nDATOS:\n{datos}\n\n"
            "¿La respuesta está respaldada por los DATOS y responde exactamente lo que pide la pregunta? "
            "Respondé respaldada=false si la pregunta pide un tipo de dato que los DATOS no registran (por ejemplo "
            "árbitros, clima, público, tarjetas, posesión, o en qué partidos jugó alguien), si la respuesta es de "
            "otra entidad, otro año u otra categoría de la que pide la pregunta, o si sale de memoria y no de los "
            "DATOS. Respondé respaldada=true si los DATOS muestran ese valor como respuesta a esta pregunta "
            "(una cuenta hecha con `calcular` sobre los DATOS cuenta como respaldada). Respondé con el objeto JSON.")


def juzgar(pregunta: str, respuesta: str, mensajes: list, config: dict, registro, paso: int) -> tuple[bool, str]:
    """Devuelve (respaldada, motivo). Si el juez no devuelve un JSON legible, no bloquea: (True, ...)."""
    r = llamar_modelo([{"role": "user", "content": pedido_al_juez(pregunta, respuesta, _observaciones(mensajes))}],
                      config, registro, paso, herramientas=None, formato=FORMATO_JUEZ)
    registro.evento("llamada_modelo", paso=paso, modelo=config["modelo"]["nombre"],
                    num_ctx=config["modelo"]["num_ctx"], tokens_entrada=r.tokens_entrada,
                    tokens_salida=r.tokens_salida, duracion_ms=r.duracion_ms, razon_fin=r.razon_fin, juez=True)
    try:
        veredicto = json.loads(r.mensaje.get("content") or "")
        return bool(veredicto["respaldada"]), str(veredicto.get("motivo", ""))[:300]
    except (json.JSONDecodeError, KeyError, TypeError):
        return True, "el juez no devolvió un JSON legible: no se bloquea la respuesta"


def mensaje_de_rechazo_del_juez(motivo: str) -> str:
    return (f"{MARCA_VERIFICADOR} No acepto esa respuesta todavía: aunque el dato aparece en los resultados, no "
            f"responde lo que pide la pregunta ({motivo}). Si los datos no tienen lo que pide la pregunta, llamá a "
            "`terminar` con respuesta null y explicá qué falta.")


def mensaje_de_rechazo(faltan: list[str]) -> str:
    return (f"{MARCA_VERIFICADOR} No acepto esa respuesta todavía: {', '.join(f'«{f}»' for f in faltan)} no "
            "aparece en ningún resultado de las herramientas de esta conversación. Si el dato que pide la "
            "pregunta no está en la base, llamá a `terminar` con respuesta null y explicá qué falta. Si es una "
            "cuenta, hacela con `calcular`. Si está en un resultado, copialo tal cual aparece.")


# =================================================================================================
# 5d · DECISIÓN 2 del Bloque 2: el PLANIFICADOR (config [decisiones] planificador = true).
#      Plan-and-execute, en versión liviana: antes del loop, una llamada SIN herramientas y con la
#      salida restringida a {pasos, dato_que_responde} le pide al modelo un plan. El plan queda en la
#      conversación y el loop sigue como siempre, con el plan a la vista. Ataca los "caminos
#      equivocados" (tomar a Holanda por el cuarto de 1978, a Zidane por el goleador de 1998).
# =================================================================================================
FORMATO_PLAN = {"type": "object",
                "properties": {"pasos": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 8},
                               "dato_que_responde": {"type": "string"}},
                "required": ["pasos", "dato_que_responde"]}


def pedido_de_plan(fichas: list) -> str:
    catalogo = "\n".join(f"- {f['function']['name']}: {f['function']['description'].split('. ')[0]}." for f in fichas
                         if f["function"]["name"] != "terminar")
    return ("Antes de usar herramientas, armá un plan. Herramientas disponibles:\n" + catalogo + "\n\n"
            "Escribí los pasos en orden: qué dato necesitás en cada paso, de qué paso anterior depende y con qué "
            "herramienta y argumentos lo vas a pedir. Leé la pregunta con cuidado: identificá exactamente qué "
            "entidad pide (qué torneo, qué selección, qué jugador) antes de buscarla. Si hay que hacer una cuenta, "
            "el último paso es `calcular`. Si la pregunta pide un dato que estas herramientas no registran, decilo "
            "en el plan. En `dato_que_responde` poné qué dato final responde la pregunta. Respondé con el objeto JSON.")


def planificar(mensajes: list, fichas: list, config: dict, registro, paso: int) -> tuple[dict | None, object]:
    """Devuelve (plan, respuesta_del_modelo). plan es None si no salió un JSON legible."""
    r = llamar_modelo(mensajes + [{"role": "user", "content": pedido_de_plan(fichas)}], config, registro, paso,
                      herramientas=None, formato=FORMATO_PLAN)
    try:
        plan = json.loads(r.mensaje.get("content") or "")
    except json.JSONDecodeError:
        plan = None
    if not isinstance(plan, dict) or not isinstance(plan.get("pasos"), list):
        plan = None
    return plan, r


def texto_del_plan(plan: dict) -> str:
    pasos = "\n".join(f"{i}. {p}" for i, p in enumerate(plan["pasos"], start=1))
    return (f"Este es tu plan:\n{pasos}\nDato que responde la pregunta: {plan.get('dato_que_responde', '')}\n\n"
            "Ahora ejecutalo con las herramientas, paso por paso. Si un resultado muestra que el plan estaba "
            "equivocado, corregí el rumbo. Al final llamá a `terminar`.")


def _respuesta_de_terminar(args: dict) -> str | None:
    """`terminar` con null (o con el texto "null"/vacío) quiere decir: los datos no alcanzan."""
    valor = args.get("respuesta")
    if valor is None:
        return None
    texto = str(valor).strip()
    return None if texto.casefold() in ("", "null", "none") else texto


# =================================================================================================
# 6 · El loop.
# =================================================================================================
def bucle(pregunta: str, config: dict, registro) -> tuple[str, str | None, int]:
    """Devuelve (estado, respuesta, pasos). Estados: respondida, negada, tope_pasos, tope_tokens, error.

    En cada vuelta (= un paso = una llamada al modelo):
      a. se revisan los frenos (tokens y tiempo) antes de pagar otra llamada;
      b. se llama al modelo con toda la conversación;
      c. si no pidió herramientas, se le recuerda que tiene que usar `terminar`;
      d. si pidió herramientas, se valida y ejecuta cada una, y cada resultado vuelve a la lista;
      e. si una de ellas es `terminar`, la corrida termina ahí.
    """
    frenos = config["frenos"]
    tope_caracteres = config["contexto"]["tope_resultado_caracteres"]
    timeout_herramienta = config.get("herramientas", {}).get("timeout_s", 10)
    max_empujones = frenos.get("max_empujones", 2)
    max_seg = frenos.get("max_seg")
    modo_texto = config.get("loop", {}).get("terminar_texto", "recordar")
    if modo_texto not in ("recordar", "forzar", "leer"):
        raise configuracion.ConfigError(f"loop.terminar_texto desconocido: {modo_texto!r}")
    fichas, fichas_por_nombre, funciones = conjunto_de_herramientas(config)
    decisiones = config.get("decisiones", {})
    con_verificador = bool(decisiones.get("verificador", False))
    con_sentido = con_verificador and bool(decisiones.get("verificador_sentido", False))
    max_rechazos = int(decisiones.get("max_rechazos", 2))
    con_planificador = bool(decisiones.get("planificador", False))
    rechazos = 0

    mensajes = [{"role": "system", "content": SISTEMA}, {"role": "user", "content": pregunta}]
    tokens_gastados, empujones, inicio = 0, 0, time.monotonic()
    vistas: dict[str, int] = {}           # firma de cada llamada → cuántas veces se pidió
    primer_paso = 1

    if con_planificador:                                               # decisión 2: el plan, antes del loop
        try:
            plan, r = planificar(mensajes, fichas, config, registro, paso=1)
        except llm.LLMError as error:
            registro.evento("parada", paso=1, motivo=f"falló la llamada del plan: {str(error)[:200]}")
            return "error", None, 1
        tokens_gastados += r.tokens_entrada + r.tokens_salida
        registro.evento("llamada_modelo", paso=1, modelo=config["modelo"]["nombre"],
                        num_ctx=config["modelo"]["num_ctx"], tokens_entrada=r.tokens_entrada,
                        tokens_salida=r.tokens_salida, duracion_ms=r.duracion_ms, razon_fin=r.razon_fin, plan=True)
        registro.evento("plan", paso=1, pasos=(plan or {}).get("pasos"),
                        dato_que_responde=(plan or {}).get("dato_que_responde"), legible=plan is not None)
        if plan is not None:            # si el plan no salió legible, se sigue sin plan (queda en la traza)
            mensajes.append({"role": "user", "content": texto_del_plan(plan)})
        primer_paso = 2

    for paso in range(primer_paso, frenos["max_pasos"] + 1):
        # a · Frenos que se miran antes de llamar.
        if tokens_gastados >= frenos["max_tokens"]:
            registro.evento("parada", paso=paso, motivo=f"se gastaron {tokens_gastados} tokens")
            return "tope_tokens", None, paso - 1
        if max_seg and time.monotonic() - inicio > max_seg:
            registro.evento("parada", paso=paso, motivo=f"se pasaron los {max_seg} s")
            return "error", None, paso - 1

        # b · Llamar al modelo.
        try:
            r = llamar_modelo(mensajes, config, registro, paso, herramientas=fichas)
        except llm.ContextOverflow as error:
            registro.evento("parada", paso=paso, motivo=f"el prompt no entra en num_ctx: {str(error)[:200]}")
            return "error", None, paso - 1
        except llm.LLMError as error:
            registro.evento("parada", paso=paso, motivo=f"el servidor no respondió: {str(error)[:200]}")
            return "error", None, paso - 1
        tokens_gastados += r.tokens_entrada + r.tokens_salida
        registro.evento("llamada_modelo", paso=paso, modelo=config["modelo"]["nombre"],
                        num_ctx=config["modelo"]["num_ctx"], tokens_entrada=r.tokens_entrada,
                        tokens_salida=r.tokens_salida, duracion_ms=r.duracion_ms, razon_fin=r.razon_fin)
        mensajes.append(r.mensaje)
        pedidos = r.mensaje.get("tool_calls") or []

        # c · Sin pedidos: el modelo escribió texto. Qué hacemos depende de [loop] terminar_texto.
        if not pedidos:
            texto = r.mensaje.get("content") or ""
            registro.evento("texto_sin_herramienta", paso=paso, texto=texto[:300], modo=modo_texto)

            if modo_texto == "leer":                                   # opción C
                leido = leer_terminar_de_texto(texto)
                if leido is not None:
                    respuesta = _respuesta_de_terminar(leido)
                    registro.evento("terminar_leido_de_texto", paso=paso, respuesta=respuesta,
                                    motivo=str(leido.get("motivo", ""))[:300])
                    return ("negada" if respuesta is None else "respondida"), respuesta, paso

            if modo_texto == "forzar":                                 # opción B
                if paso + 1 > frenos["max_pasos"]:
                    registro.evento("parada", paso=paso, motivo="no queda un paso para forzar la respuesta")
                    return "tope_pasos", None, paso
                try:
                    leido = forzar_final(mensajes, config, registro, paso + 1)
                except llm.LLMError as error:
                    registro.evento("parada", paso=paso + 1, motivo=f"falló la llamada forzada: {str(error)[:200]}")
                    return "error", None, paso + 1
                if leido is None or "respuesta" not in leido:
                    registro.evento("parada", paso=paso + 1, motivo="la llamada forzada no devolvió JSON legible")
                    return "error", None, paso + 1
                respuesta = _respuesta_de_terminar(leido)
                if con_verificador:   # acá no queda loop para corregir: sin evidencia, mejor negarse que inventar
                    veredicto, faltan = verificar(respuesta, mensajes)
                    registro.evento("verificador", paso=paso + 1, veredicto=veredicto, respuesta=respuesta,
                                    faltan=faltan, forzada=True)
                    if veredicto == "aceptada" and respuesta is not None and con_sentido:
                        try:
                            respaldada, motivo_juez = juzgar(pregunta, respuesta, mensajes, config, registro, paso + 1)
                        except llm.LLMError:
                            respaldada, motivo_juez = True, "el juez no respondió: no se bloquea"
                        registro.evento("juez", paso=paso + 1, respuesta=respuesta, respaldada=respaldada,
                                        motivo=motivo_juez, forzada=True)
                        if not respaldada:
                            veredicto = "rechazada_por_juez"
                    if veredicto != "aceptada":
                        respuesta = None
                registro.evento("terminar_forzado", paso=paso + 1, respuesta=respuesta,
                                motivo=str(leido.get("motivo", ""))[:300])
                return ("negada" if respuesta is None else "respondida"), respuesta, paso + 1

            if empujones >= max_empujones:                             # v0 "recordar" (y C si no leyó nada)
                registro.evento("parada", paso=paso, motivo="el modelo no llamó a terminar tras los recordatorios")
                return "error", None, paso
            empujones += 1
            mensajes.append({"role": "user", "content": EMPUJON})
            continue

        # d · Con pedidos: uno por uno, cada uno con su resultado (aunque sea un error).
        for i, pedido in enumerate(pedidos):
            funcion = pedido.get("function") or {}
            nombre = funcion.get("name") or "(sin nombre)"
            id_llamada = pedido.get("id") or f"p{paso}_{i}"
            args, error = leer_argumentos(funcion.get("arguments"))
            registro.evento("llamada_herramienta", paso=paso, id=id_llamada, nombre=nombre,
                            argumentos=args if args is not None else str(funcion.get("arguments")))
            t0 = time.perf_counter()
            error = error or validar(nombre, args, fichas_por_nombre)

            # e · `terminar`: la atiende el loop, no una función.
            if error is None and nombre == "terminar":
                respuesta = _respuesta_de_terminar(args)
                if con_verificador:                                    # decisión 1: el verificador
                    veredicto, faltan = verificar(respuesta, mensajes)
                    if veredicto == "sin_evidencia" and rechazos >= max_rechazos:
                        veredicto = "aceptada_sin_evidencia"           # agotó los intentos: se acepta, marcada
                    registro.evento("verificador", paso=paso, veredicto=veredicto, respuesta=respuesta,
                                    faltan=faltan, rechazos=rechazos)
                    motivo_juez = None
                    if (veredicto == "aceptada" and respuesta is not None and con_sentido
                            and rechazos < max_rechazos):              # etapa 2: el juez, por sentido
                        try:
                            respaldada, motivo_juez = juzgar(pregunta, respuesta, mensajes, config, registro, paso)
                        except llm.LLMError:
                            respaldada, motivo_juez = True, "el juez no respondió: no se bloquea"
                        registro.evento("juez", paso=paso, respuesta=respuesta, respaldada=respaldada,
                                        motivo=motivo_juez)
                        if not respaldada:
                            veredicto = "rechazada_por_juez"
                    if veredicto == "negacion":
                        respuesta = None
                    elif veredicto in ("sin_evidencia", "rechazada_por_juez"):
                        rechazos += 1
                        texto = (mensaje_de_rechazo(faltan) if veredicto == "sin_evidencia"
                                 else mensaje_de_rechazo_del_juez(motivo_juez))
                        registro.evento("resultado_herramienta", paso=paso, id=id_llamada, ok=False,
                                        truncado=False, caracteres=len(texto), duracion_ms=0)
                        mensajes.append({"role": "tool", "tool_name": nombre, "tool_call_id": id_llamada,
                                         "content": texto})
                        continue                                       # el modelo sigue, con el rechazo a la vista
                registro.evento("resultado_herramienta", paso=paso, id=id_llamada, ok=True, truncado=False,
                                caracteres=0, duracion_ms=0, motivo=args.get("motivo"))
                if i < len(pedidos) - 1:   # pidió más cosas después de terminar: se ignoran, y queda anotado
                    registro.evento("pedidos_ignorados", paso=paso, cantidad=len(pedidos) - 1 - i)
                return ("negada" if respuesta is None else "respondida"), respuesta, paso

            if error is not None:
                resultado, ok = {"error": error}, False
            else:
                resultado, ok = ejecutar(nombre, args, timeout_herramienta, funciones)
                clave = nombre + json.dumps(args, sort_keys=True, ensure_ascii=False)
                vistas[clave] = vistas.get(clave, 0) + 1
                if vistas[clave] > 1:     # la misma llamada otra vez: se avisa, para cortar el loop repetido
                    # v2: NO se reenvía el resultado (ya está más arriba en la conversación). En v0/v1 se
                    # reenviaba entero, y en mun-023 cinco repeticiones llenaron los 8.192 tokens de num_ctx.
                    resultado = {"aviso": f"Ya hiciste esta misma llamada {vistas[clave] - 1} vez/veces; el "
                                          "resultado está más arriba en la conversación y es el mismo. No la "
                                          "repitas: usá ese resultado y seguí con otro paso, o llamá a `terminar`."}
                    ok = True
            texto, truncado = recortar(json.dumps(resultado, ensure_ascii=False), tope_caracteres)
            registro.evento("resultado_herramienta", paso=paso, id=id_llamada, ok=ok, truncado=truncado,
                            caracteres=len(texto), duracion_ms=round((time.perf_counter() - t0) * 1000))
            mensajes.append({"role": "tool", "tool_name": nombre, "tool_call_id": id_llamada, "content": texto})

    registro.evento("parada", paso=frenos["max_pasos"], motivo="se llegó al tope de pasos")
    return "tope_pasos", None, frenos["max_pasos"]


def entorno_del_servidor(modelo: str) -> dict:
    """La versión de Ollama y el digest del modelo; null si el servidor no responde."""
    try:
        return {"ollama_version": llm.version(), "modelo_digest": llm.digest(modelo)}
    except llm.LLMError:
        return {"ollama_version": None, "modelo_digest": None}


def main(bucle_a_usar=None) -> int:
    """`bucle_a_usar` permite correr otro loop con la misma CLI y las mismas trazas (camino_fijo.py)."""
    parser = argparse.ArgumentParser(description="Responde una pregunta sobre los Mundiales con herramientas.")
    parser.add_argument("-p", "--pregunta", required=True)
    parser.add_argument("--tarea", help="id de la tarea, para la traza")
    parser.add_argument("--log", type=Path, help="carpeta de trazas; sin esto no se escribe ninguna")
    parser.add_argument("--config", type=Path, default=configuracion.CONFIG)
    argumentos = parser.parse_args()

    config = configuracion.cargar(argumentos.config)
    registro = Registro(argumentos.log, argumentos.tarea) if argumentos.log else SinRegistro()
    modelo = config["modelo"]["nombre"]
    registro.evento("corrida_inicio", modelo=modelo, config=config | entorno_del_servidor(modelo))
    try:
        estado, respuesta, pasos = (bucle_a_usar or bucle)(argumentos.pregunta, config, registro)
    except NotImplementedError as error:
        registro.evento("corrida_fin", estado="error", respuesta=None, pasos=0, motivo=str(error))
        print(error, file=sys.stderr)
        return 1
    registro.evento("corrida_fin", estado=estado, respuesta=respuesta, pasos=pasos)
    print(respuesta if respuesta is not None else f"({estado})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
