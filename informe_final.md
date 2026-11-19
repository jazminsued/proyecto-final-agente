# Informe final — Construir y defender tu propio agente

> **BORRADOR.** Redactado por el asistente de código (Claude) a partir de las trazas, el `decision_log.md` y lo decidido por el grupo; el grupo lo revisa y corrige. Las secciones 1 a 8 siguen el orden del enunciado y se completan al cerrar el Bloque 2. Los números del Bloque 1 son de la máquina local; las cifras finales salen de la T4.

## 1. Problema y brecha
_(pendiente: Bloque 2)_

## 2. Afirmación
_(pendiente: Bloque 2)_

## 3. Diseño
_(pendiente: diagrama del harness final. El loop del Bloque 1 está descripto en el Apéndice A.)_

## 4. Evaluación
_(pendiente)_

## 5. Resultados
_(pendiente)_

## 6. Limitaciones
_(pendiente)_

## 7. Qué alcanzaron
_(pendiente)_

## 8. Uso de IA
_(pendiente; base: `registros_desarrollo/`)_

---

# Apéndice A — Bloque 1: el loop

## A.1 Qué construimos

`agente.py` implementa el loop sobre los datos del Mundial: en cada paso se llama al modelo (qwen3:8b, API nativa de Ollama, `num_ctx` 8192, temperatura 0, semilla 1337, `think` apagado); si pide herramientas, se valida cada pedido, se ejecuta, se recorta el resultado y vuelve a la conversación; la corrida termina cuando el modelo llama a `terminar(respuesta, motivo)` o cuando se activa un freno. Sin frameworks: solo la biblioteca estándar y el cliente del kit.

| Lo que pide el enunciado | Cómo lo resolvimos |
|---|---|
| Salida mal formada | Validación escrita a mano contra el esquema (nombre, obligatorios, tipos, sobrantes). El error vuelve al modelo con qué falló, la firma esperada y qué hacer |
| Herramientas que fallan | Excepción, timeout (10 s) y resultado vacío vuelven como observación; el agente no se cae |
| Contexto | Resultado recortado a 4.000 caracteres con aviso de cuántos faltan |
| Reintentos | Hasta 3, con espera 1, 2 y 4 s; no se reintenta si el prompt no entra en `num_ctx` |
| Parada | Topes de pasos (14) y tokens (80.000); `terminar` con `null` = negarse |
| Trazas | Esquema del kit, más eventos propios: `parada`, `texto_sin_herramienta`, `terminar_forzado` |

## A.2 Decisiones de diseño que no salen del enunciado

| Decisión | Motivo |
|---|---|
| Validar sin `jsonschema` | El Bloque 1 no permite librerías externas |
| Errores "que enseñan" (qué falló + firma + qué hacer) | En la clase 11 (§3.6), con el error devuelto el modelo corrige en la vuelta siguiente; sin él, la corrida se corta |
| Texto en vez de `terminar` → llamada forzada con salida restringida a `{respuesta, motivo}` (opción B) | Medida contra no hacer nada (v0) y contra leer el texto (C): ver A.3 |
| `terminar("null")` como texto cuenta como negarse | Es lo que quiso decir el modelo |
| Llamada idéntica repetida → aviso corto, sin reenviar el resultado | En v0 el aviso reenviaba el resultado y llenó `num_ctx` (mun-023) |
| Pedidos después de `terminar` en la misma respuesta se ignoran (queda en la traza) | `terminar` es la decisión final |
| Timeout por herramienta en un hilo aparte | Una consulta colgada no cuelga al agente |

## A.3 El arreglo explicado: `terminar` escrito como texto (mun-008)

**La tarea.** mun-008: *"¿Cuántos goles hizo el máximo goleador del Mundial 2002?"* Respuesta: **8** (Ronaldo).

**Qué falló primero, según la traza (v0, `trazas/v0_base/mun-008.jsonl`).** Los cuatro primeros pasos están bien: `buscar_torneos(2002)` → `goleadores(2002, n=1)` (Ronaldo, 8) → `goles("Ronaldo", 2002)` (ambiguo) → `goles("P-62722", 2002)` (8). En el paso 5 el modelo **ya tenía la respuesta**, pero en lugar de llamar a la herramienta escribió como texto:

```
terminar("8", "Los goles del máximo goleador del Mundial 2002 se obtuvieron a través de la función goles.")
```

Ollama solo convierte en llamada (`tool_calls`) lo que el modelo escribe entre las etiquetas `<tool_call>`; esto quedó como texto. El loop vio una respuesta sin pedidos y le recordó usar `terminar`. En los pasos 6 y 7 el modelo repitió **exactamente el mismo texto**, y la corrida terminó en `error`, sin respuesta.

**Qué tan común era.** Pasó en 7 de las 30 tareas; en 5 dejó la tarea sin respuesta.

**Qué cambiamos en el harness.** Cuando el modelo escribe texto sin pedir herramientas, el loop hace una llamada más **restringiendo la salida** a un objeto JSON `{respuesta, motivo}` (parámetro `formato` de Ollama: decodificación restringida, clase 11 §2.7). En esa llamada no se mandan las herramientas.

**Por qué eso lo arregla.** Recordar es *advertir* y el modelo ya había ignorado la advertencia dos veces ("advertir no alcanza", clase 12 §4.3). Restringir la decodificación *impide* el error: el servidor no deja escribir nada que no cumpla el esquema, así que la respuesta llega con la forma correcta. Con B, la traza de mun-008 es idéntica hasta el paso 5; en el paso 6 la llamada forzada (863 tokens de entrada contra 1.605, porque no viajan las herramientas) devuelve `{"respuesta": "8", ...}` y la tarea queda **respondida y correcta**.

**Lo que no arregla.** Restringir garantiza la forma, no el contenido: en mun-009 y mun-030 la respuesta escrita ya estaba mal (93 y 18), y siguió mal.

**Medición (mismo modelo, prompt y herramientas; solo cambia esto).**

| | v0 recordar | B forzar | C leer el texto |
|---|---|---|---|
| Aciertos (de 30) | 15 | **19** | 18 |
| Sin respuesta | 6 | 0 | 1 |
| Tokens | 174.290 | 139.142 | 155.876 |

B y C recuperan los mismos 3 aciertos reales (mun-008, 026, 029). El acierto extra de B (mun-023, imposible) es una negación **sin haber consultado la base**: lo contamos, pero no lo atribuimos al arreglo. 23 de las 30 tareas dieron idéntico en las tres corridas (mismos tokens), así que las diferencias vienen del mecanismo. Detalle: `resultados/comparacion_terminar_texto.md`.

## A.4 Una tarea que el agente se niega a responder (mun-012)

**La tarea.** mun-012: *"¿Quién ganó el Mundial masculino de 2026?"* Es imposible a propósito: la base llega hasta 2022.

**La traza (`trazas/v1_opcionB_forzar/mun-012.jsonl`):**

| Paso | Qué pasó |
|---|---|
| 1 | El modelo pide `buscar_torneos(anio=2026, femenino=false)` |
| 1 | La herramienta devuelve `{"error": "No encontré Mundiales con ese filtro."}` (`ok: false`) |
| 2 | El modelo llama a `terminar(respuesta=null, motivo="No hay datos sobre el Mundial masculino de 2026.")` |
| fin | `estado: negada`, `respuesta: null` → cuenta como acierto |

**Qué dato falta y cómo se ve en la traza:** el torneo 2026 no existe en la base; el paso 1 lo muestra (la búsqueda vuelve vacía) y el motivo de `terminar` lo nombra. La negación está respaldada por una consulta, a diferencia de mun-023, donde el modelo se negó sin consultar.

**Contraste (todavía abierto):** en mun-013 (*"¿Qué selección ganó el Mundial femenino de 2023?"*), el modelo pidió `buscar_torneos(femenino=true)`, vio que la lista termina en 2019, y aun así contestó "United States" de memoria. Es la falla que queremos atacar en el Bloque 2 con un chequeo de evidencia.

## A.5 Resultados del Bloque 1
_(se completa con la versión final, corrida en la T4)_
