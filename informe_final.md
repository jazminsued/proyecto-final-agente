# Informe final — Agente verificable sobre datos de los Mundiales

**Grupo:** Moreira Lourdes, Silva Isaac y Sued Jazmin.

## 1. Problema y brecha

Como no llegamos a presentar un dominio propio dentro del plazo, tomamos la alternativa ofrecida por
el profesor: continuar sobre los datos de los Mundiales y construir herramientas y evaluación propias.
El caso de uso es responder preguntas históricas que requieren cruzar torneos, partidos, goles,
jugadores, planteles, premios o estadios, con una evidencia auditable. Una respuesta de memoria puede
parecer convincente aunque el dato no exista; una única consulta fija tampoco alcanza cuando la
pregunta exige identificar una entidad y después consultar otro atributo.

Usamos la Fjelstul World Cup Database, commit
`35a8667f518b07469182ae16d35574dd0e7a00fb`, convertida a SQLite. La versión está fijada con hashes en
`datos/MANIFEST.json` y su licencia es CC BY-SA 4.0. La brecha se ve en las líneas de base sobre 59
tareas: el modelo a libro cerrado acierta 12 y el camino fijo, limitado a una herramienta, 28. El
agente base con loop acierta 36, pero inventa en 6 de las 10 tareas imposibles.

## 2. Afirmación

Nuestra afirmación principal es: **el verificador de dos etapas reduce de forma estable las respuestas
inventadas en tareas imposibles, de 5–6 a 1 sobre 10, pero introduce un intercambio entre seguridad,
cobertura y costo**. En temperatura 0 también sube el total de 36 a 40 aciertos, aunque en las tres
repeticiones pierde en promedio 2,7 aciertos sobre preguntas posibles. Por eso no afirmamos que sea
una mejora gratuita ni universal: elegimos esta variante final porque priorizamos no inventar.

La segunda hipótesis quedó refutada. El planificador debía sumar al menos 3 aciertos difíciles sin
empeorar las fáciles; sólo aumentó 0,7 difíciles en promedio, con rangos superpuestos, y consumió
aproximadamente 1,6 veces más tokens y 2,6 veces más tiempo que el agente base.

## 3. Diseño

Implementamos el loop sin frameworks. El modelo recibe la pregunta y las descripciones de las
herramientas; cada pedido se valida, se ejecuta y vuelve como observación hasta que llama a
`terminar`. El harness maneja argumentos inválidos, excepciones, resultados vacíos, timeouts,
reintentos, contexto recortado, llamadas repetidas y topes de pasos, tokens y tiempo. Cada transición
queda registrada en JSONL.

```text
Pregunta
   │
   ├── plan opcional ─────────────────────────────┐
   ▼                                              │
Modelo ──pedido──> validación ──> herramienta ──> observación
   ▲                                                  │
   └──────────────── siguiente paso ──────────────────┘
   │
   └── terminar(respuesta, motivo)
              │
              ▼
      verificador textual ──> juez semántico
              │
              ▼
       respuesta o nuevo intento ──> traza final
```

Diseñamos diez herramientas: `buscar_torneos`, `partidos`, `buscar_goles`, `goleadores`,
`buscar_jugador`, `plantel`, `premios`, `estadios`, `calcular` y `terminar`. Rediseñamos `partidos`
para filtrar y agregar en vez de devolver listas que luego se recortan; `buscar_goles` expone minuto,
período y tipo de gol; y agregamos planteles, premios y estadios porque las preguntas necesitaban
datos que las herramientas del kit no mostraban.

La primera decisión, el **verificador**, tiene dos etapas. El control textual rechaza respuestas cuyos
componentes no aparecen en las observaciones y normaliza negaciones escritas como texto. Si pasa, un
juez con el mismo `qwen3:8b`, conversación corta y salida restringida decide si la evidencia realmente
responde la pregunta. Tras dos rechazos se acepta la salida marcada para evitar un loop infinito. La
segunda decisión, el **planificador**, agrega antes del loop un plan JSON con pasos y dato objetivo.
Las decisiones se activan por configuración y se midieron por separado.

## 4. Evaluación

Evaluamos 59 preguntas. Las 30 públicas tienen 13 fáciles, 10 medias, 7 difíciles y 4 imposibles. El
grupo escribió y congeló antes de medir otras 29: 8 fáciles, 12 medias, 9 difíciles y 6 imposibles.
`tareas/verificadores_propias.py` recalcula sus respuestas directamente con SQL; ningún modelo decide
qué respuesta es correcta.

Comparamos libro cerrado, camino fijo, agente base, verificador y planificador. Las corridas oficiales
se hicieron en una única Colab T4 con Ollama 0.40.10, `qwen3:8b`, `num_ctx=8192`, `think=false` y el
mismo digest del modelo. La referencia usa temperatura 0 y semilla 1337. Para estimar ruido repetimos
base, verificador y planificador con temperatura 0,5 y semillas 1, 2 y 3. Las métricas principales se
fijaron antes de medir: invenciones imposibles para el verificador y aciertos difíciles para el
planificador. Las 28 corridas produjeron 826 trazas válidas.

## 5. Resultados

| Sistema | Aciertos t0 | Invenciones t0 | Difíciles t0 | Tokens t0 | Tiempo t0 |
|---|---:|---:|---:|---:|---:|
| Libro cerrado | 12/59 | 6/10 | 3/16 | 6.151 | 22 s |
| Camino fijo | 28/59 | 1/10 | 5/16 | 171.370 | 277 s |
| Base | 36/59 | 6/10 | 7/16 | 553.367 | 448 s |
| **Verificador** | **40/59** | **1/10** | 7/16 | 644.621 | 656 s |
| Planificador | 39/59 | 5/10 | 8/16 | 986.360 | 1.154 s |

El loop se justifica en el conjunto total: el agente base supera por 8 al camino fijo. Sin embargo,
en las preguntas propias el camino fijo obtiene 16 y la base 15, señal de que nuestras herramientas,
diseñadas desde esas preguntas, permiten resolver muchas con una sola consulta. En el kit la
diferencia es clara: 21 contra 12.

El verificador cumple la parte principal de la hipótesis. En las cuatro corridas, la base inventa
6, 5, 6 y 6 respuestas imposibles, mientras el verificador inventa 1, 1, 1 y 1: los rangos no se
superponen. No cumple la condición de conservar posibles: la base logra 32, 33, 32 y 32; el
verificador, 31, 28, 32 y 29. El planificador obtiene 8, 5, 10 y 8 difíciles contra 7 en cada corrida
base. La dispersión es grande y los rangos se superponen; la mejora no es concluyente. Reportamos
ambos resultados, incluidos los costos y pérdidas, sin seleccionar sólo la corrida favorable.

## 6. Limitaciones

La evaluación se restringe a un dominio, un modelo de 8B y una versión de Ollama. Temperatura 0 no
garantiza reproducibilidad entre hardware: en el Bloque 1 cuatro respuestas cambiaron entre la
máquina local y la T4. Las preguntas propias influyeron en el diseño de herramientas; que el camino
fijo las resuelva tan bien muestra riesgo de sobreajuste. Planeamos un conjunto ciego adicional, pero
lo recortamos por tiempo y lo registramos como trabajo pendiente, sin presentarlo como evidencia.

El verificador tampoco demuestra verdad: busca respaldo en observaciones y luego consulta al mismo
modelo que produjo la respuesta. Puede dejar pasar un dato que aparece en la evidencia pero contesta
otra pregunta, o rechazar una respuesta correcta. Sus dos reintentos y el juez aumentan costo y
latencia. Finalmente, las respuestas son breves y comparables automáticamente; no evaluamos texto
libre largo ni acciones con consecuencias externas.

## 7. Qué alcanzamos

Cumplimos el objetivo mínimo: loop robusto, herramientas propias, evaluación congelada, trazas
válidas y dos líneas de base. Cumplimos el objetivo esperado de medir dos decisiones por separado con
una cota de ruido y métricas fijadas antes de observar resultados. Una decisión tuvo un efecto claro
sobre su objetivo y la otra quedó refutada. No alcanzamos una meta ambiciosa de reducir costo o tiempo:
ambas decisiones aumentan el consumo, especialmente la planificación. Tampoco completamos la prueba
ciega adicional. Elegimos como agente final el verificador porque el criterio prioritario del grupo es
reducir respuestas inventadas, aceptando explícitamente su pérdida de cobertura.

## 8. Uso de IA

El grupo definió el problema, las preguntas, las alternativas de diseño, las métricas, los criterios
de éxito y la interpretación final. Usamos Claude Code como apoyo para implementar decisiones,
escribir y ampliar tests, automatizar corridas, revisar trazas, calcular comparaciones y preparar
borradores. Revisamos los cambios y conservamos en `registros_desarrollo/` una sesión exportada y un
resumen de qué se aceptó. Claude no generó las respuestas esperadas ni actuó como evaluador: las
respuestas propias se verifican con SQL y las métricas salen de las trazas. El juez del verificador es
el modelo local `qwen3:8b`, declarado como parte del agente y medido en su costo.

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
| Sacamos el id real (`P-14758`, Messi) del ejemplo en la descripción de `buscar_jugador` y `goles` (v3) | En mun-024 el modelo copió ese id del ejemplo en vez de buscar al goleador: lo que dice la descripción es lo único que el modelo sabe de la herramienta (clase 12 §4.1) |
| Cambiamos 3 tests del kit y agregamos 23 propios con un modelo guionado | Los del kit asumían que el loop no existía; los nuestros prueban cada freno sin depender del modelo real |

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

**Contraste que motivó el Bloque 2:** en mun-013 (*"¿Qué selección ganó el Mundial femenino de 2023?"*), el modelo pidió `buscar_torneos(femenino=true)`, vio que la lista termina en 2019, y aun así contestó "United States" de memoria. Esta clase de falla motivó el verificador de evidencia medido en las secciones 3 a 6.

## A.5 Historia de versiones (máquina local)

Cada versión cambia **una sola cosa** respecto de la anterior y se mide con las 30 tareas públicas. Todas tienen sus trazas en `trazas/` y su etiqueta en git, para poder reproducirlas.

| Versión | Qué cambió | Aciertos | Fáciles / medias / difíciles | Imposibles bien negadas | Tokens | Etiqueta |
|---|---|---|---|---|---|---|
| v0 | El loop original (recordar usar `terminar`) | 15 | 9 / 6 / 0 | 1 de 4 | 174.290 | `v1-opcionB` |
| C | Leer `terminar` escrito como texto | 18 | 10 / 6 / 2 | 1 de 4 | 155.876 | `v1-opcionB` |
| B | Forzar el formato de `terminar` | 19 | 10 / 7 / 2 | 2 de 4 | 139.142 | `v1-opcionB` |
| v2 | B + aviso corto ante llamadas repetidas | 19 | 10 / 7 / 2 | 2 de 4 | 139.142 | `v2-aviso-corto` |
| **v3 (final)** | v2 + sin id real en el ejemplo de las herramientas | **19** | 10 / 7 / 2 | 2 de 4 | 149.679 | `v3-sin-id-ejemplo` |

**Qué aportó cada cambio:**
- **B** (vs v0): +4. Tres aciertos reales (mun-008, 026, 029) y uno dudoso (mun-023: se negó sin consultar la base). Ver A.3.
- **v2**: sin efecto en estas 30. Con B, la falla que corrige (el aviso reenviaba el resultado entero y llenaba `num_ctx`) no llegó a aparecer; solo había aparecido con C. Lo dejamos porque protege contra una falla observada.
- **v3**: arregla mun-024 (deja de copiar el id de Messi: Kempes → 23 ✓) pero rompe mun-029 (no busca al jugador e **inventa** la fecha de nacimiento 1988-12-12 → 25 ✗). Saldo 0. Muestra que cambiar el texto de una herramienta mueve decisiones del modelo en otras tareas: por eso medimos siempre las 30.

**Ruido.** Con temperatura 0 y semilla fija, el modelo es determinista frente a un mismo prompt: entre v0, B y C, las 23 tareas donde el mecanismo no se activó dieron idéntico (mismos tokens). No es estable frente a cambios del prompt (v3). La cota de ruido formal, con repeticiones, queda para el Bloque 2.

## A.6 Por qué fallan las 11 que siguen mal (v3)

| Causa | Tareas | Qué haríamos |
|---|---|---|
| El resultado de `partidos` (52–64 partidos) se recorta a 4.000 caracteres: el modelo ve ~20 y cuenta mal | mun-004, 018, 027 | Rediseñar las herramientas: filtros y conteo (Bloque 2) |
| Inventa en las imposibles: ve que el dato no está y contesta de memoria | mun-013 ("United States" para 2023), mun-022 (91.000 espectadores) | Herramientas que digan lo que no hay + verificador de evidencia (Bloque 2) |
| Inventa un dato intermedio | mun-029 (fecha de nacimiento) | Verificador de evidencia (Bloque 2) |
| Razona o calcula mal | mun-009, 016, 025, 028, 030 | Planificación o verificación (Bloque 2); algunas pueden quedar |

## A.7 Línea de base a libro cerrado

El mismo modelo, las mismas 30 preguntas, **sin herramientas**: contesta de memoria (`libro_cerrado.py` del kit; trazas `trazas/libro_cerrado_local`).

| | Libro cerrado | Agente v3 |
|---|---|---|
| Aciertos (de 30) | **5** (17%) | **19** (63%) |
| Fáciles / medias / difíciles | 5 / 0 / 0 | 10 / 7 / 2 |
| Imposibles bien negadas (de 4) | 1 | 2 |
| Inventó en imposibles | 3 | 2 |
| Llamadas al modelo | 30 | 103 |
| Tokens | 2.945 | 149.679 |

**Lectura.**
- El modelo sabe algo de fútbol: acierta de memoria fechas y números famosos (la final de 2010, los 12 goles de Pelé). Pero **no acierta ninguna media ni difícil**: todo lo que encadena datos lo inventa con seguridad (Kempes "31 años", Messi "10 goles" en vez de 13, "Uruguay" como sede de 1978).
- Lo que compra el agente: **+14 aciertos**, y cada uno respaldado por una traza que muestra de dónde salió el dato. A libro cerrado no hay forma de saber cuáles de sus respuestas son ciertas.
- Lo que cuesta: ~3,4 veces más llamadas y ~50 veces más tokens.
- En las imposibles el agente mejora poco (1 → 2 bien negadas, 3 → 2 inventadas): es la debilidad principal que atacamos en el Bloque 2.

En la T4 libro cerrado dio 6/30 (una media más); ver A.8.

## A.8 Resultado final en la T4 (Colab)

Corridas `trazas/final_v3_t4` y `trazas/libro_cerrado_t4`, en Colab con una GPU T4, Ollama **0.40.10** (la del kit) y el mismo modelo que en la máquina local (digest `500a1f067a9f`). Las 60 trazas son válidas, sin reintentos ni tareas cortadas.

| | Libro cerrado (T4) | **Agente v3 (T4)** |
|---|---|---|
| **Aciertos (de 30)** | 6 (20%) | **20 (67%)** |
| Fáciles / medias / difíciles | 5 / 1 / 0 | 11 / 7 / 2 |
| Imposibles bien negadas (de 4) | 1 | 2 |
| Inventó en imposibles | 3 | 2 |
| Llamadas al modelo | 30 | 100 |
| Tokens (entrada + salida) | 2.945 | 138.238 |
| **Tiempo total** | 8,6 s | **203 s** (≈ 6,8 s por tarea) |
| Tiempo por acierto | 1,4 s | 10,2 s |

**La T4 no da exactamente lo mismo que la máquina local.** Con el mismo modelo, la misma configuración, temperatura 0 y semilla fija, 4 de las 30 tareas del agente dieron otra respuesta:

| Tarea | Local | T4 | Esperado |
|---|---|---|---|
| mun-004 | ✗ 54 | ✗ 56 | 52 |
| mun-009 | ✗ 20 | **✓ 22** | 22 |
| mun-027 | ✗ 18 | ✗ 12 | 15 |
| mun-029 | ✗ 25 | ✗ 26 | 23 |

A libro cerrado también cambiaron 4 de 30 (5 → 6 aciertos). La explicación más probable es la aritmética de punto flotante, que difiere entre la GPU de la T4 y la de la Mac (y entre versiones de Ollama, 0.40.10 vs 0.40.13): un cambio mínimo en las probabilidades alcanza para elegir otro token, y a partir de ahí la corrida toma otro camino. Las 4 tareas son de las que ya fallaban por recorte de resultados o por razonamiento; ninguna acertada en local falló en la T4. Consecuencia para el informe: **"temperatura 0" no garantiza el mismo resultado en otra máquina**, así que comparamos versiones siempre en la misma máquina y la diferencia local–T4 (±1 acierto en 30) nos da una primera idea del ruido.

**El tiempo:** la T4 fue unas 6,7 veces más rápida que la máquina local (203 s contra 1.367 s para las 30 tareas).

**Resultado del Bloque 1:** el agente acierta **20 de 30** en la T4, contra **6 de 30** del mismo modelo sin herramientas; cada acierto tiene su traza.

Nota: las comparaciones entre versiones (A.5) se midieron en la máquina local (Ollama 0.40.13); la versión final y la línea de base se miden en la T4 (Ollama 0.40.10, la del kit) para los tiempos que reporta el informe.
