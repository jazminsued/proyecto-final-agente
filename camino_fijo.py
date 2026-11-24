"""Línea de base "camino fijo" (Bloque 2): un pipeline escrito de antemano, sin loop.

    uv run camino_fijo.py -p "¿...?" --tarea dom-001 --log trazas/camino_fijo --config configs/bloque2_base.toml
    uv run correr_todas.py --agente camino_fijo.py --corrida trazas/camino_fijo --config configs/bloque2_base.toml

Siempre los mismos tres pasos, pase lo que pase:
  1. el modelo elige UNA herramienta (una sola llamada);
  2. el programa la ejecuta;
  3. el modelo responde con la salida restringida a {respuesta, motivo}, sin poder pedir nada más.

Es el escalón 3 de la clase 12 (§6.3, "una llamada a herramienta"): el modelo decide una vez, el camino
lo escribió el programa. Sirve para mostrar dónde hace falta un agente: si una consulta alcanza, el
camino fijo responde igual y más barato; si el segundo paso depende del primero, no llega.
Usa las mismas herramientas, el mismo mensaje de sistema base, la misma validación y las mismas trazas
que el agente, para que la única diferencia sea el loop.
"""
import json
import sys
import time

import agente
import llm

SISTEMA_FIJO = agente.SISTEMA + (
    "\n7. En esta modalidad tenés UNA sola consulta: elegí la herramienta y los argumentos que más te acerquen a "
    "la respuesta. Después vas a tener que responder con lo que obtuviste, sin poder consultar de nuevo.")


def bucle_fijo(pregunta: str, config: dict, registro) -> tuple[str, str | None, int]:
    fichas, fichas_por_nombre, funciones = agente.conjunto_de_herramientas(config)
    sin_terminar = [f for f in fichas if f["function"]["name"] != "terminar"]
    mensajes = [{"role": "system", "content": SISTEMA_FIJO}, {"role": "user", "content": pregunta}]

    # 1 · Una sola llamada al modelo, con las herramientas a la vista (sin `terminar`).
    try:
        r = agente.llamar_modelo(mensajes, config, registro, 1, herramientas=sin_terminar)
    except llm.LLMError as error:
        registro.evento("parada", paso=1, motivo=f"el servidor no respondió: {str(error)[:200]}")
        return "error", None, 0
    registro.evento("llamada_modelo", paso=1, modelo=config["modelo"]["nombre"], num_ctx=config["modelo"]["num_ctx"],
                    tokens_entrada=r.tokens_entrada, tokens_salida=r.tokens_salida, duracion_ms=r.duracion_ms,
                    razon_fin=r.razon_fin)
    pedidos = r.mensaje.get("tool_calls") or []

    # 2 · El programa ejecuta SOLO el primer pedido. Si pidió más, se ignoran: el camino es fijo.
    if pedidos:
        pedido = pedidos[0]
        mensajes.append({**r.mensaje, "tool_calls": [pedido]})
        if len(pedidos) > 1:
            registro.evento("pedidos_ignorados", paso=1, cantidad=len(pedidos) - 1)
        funcion = pedido.get("function") or {}
        nombre, id_llamada = funcion.get("name") or "(sin nombre)", pedido.get("id") or "p1_0"
        args, error = agente.leer_argumentos(funcion.get("arguments"))
        registro.evento("llamada_herramienta", paso=1, id=id_llamada, nombre=nombre,
                        argumentos=args if args is not None else str(funcion.get("arguments")))
        t0 = time.perf_counter()
        error = error or agente.validar(nombre, args, fichas_por_nombre)
        if error is None and nombre == "terminar":
            error = "En esta modalidad no se puede terminar sin consultar."
        resultado, ok = ({"error": error}, False) if error else agente.ejecutar(
            nombre, args, config.get("herramientas", {}).get("timeout_s", 10), funciones)
        texto, truncado = agente.recortar(json.dumps(resultado, ensure_ascii=False),
                                          config["contexto"]["tope_resultado_caracteres"])
        registro.evento("resultado_herramienta", paso=1, id=id_llamada, ok=ok, truncado=truncado,
                        caracteres=len(texto), duracion_ms=round((time.perf_counter() - t0) * 1000))
        mensajes.append({"role": "tool", "tool_name": nombre, "tool_call_id": id_llamada, "content": texto})
    else:
        mensajes.append(r.mensaje)
        registro.evento("texto_sin_herramienta", paso=1, texto=(r.mensaje.get("content") or "")[:300])

    # 3 · Respuesta final, con la salida restringida (la misma llamada forzada de la opción B).
    try:
        leido = agente.forzar_final(mensajes, config, registro, 2)
    except llm.LLMError as error:
        registro.evento("parada", paso=2, motivo=f"falló la respuesta final: {str(error)[:200]}")
        return "error", None, 2
    if leido is None or "respuesta" not in leido:
        registro.evento("parada", paso=2, motivo="la respuesta final no fue un JSON legible")
        return "error", None, 2
    respuesta = agente._respuesta_de_terminar(leido)
    registro.evento("terminar_forzado", paso=2, respuesta=respuesta, motivo=str(leido.get("motivo", ""))[:300])
    return ("negada" if respuesta is None else "respondida"), respuesta, 2


if __name__ == "__main__":
    sys.exit(agente.main(bucle_fijo))
