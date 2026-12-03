# Registro de decisiones

## 2026-11-17 — Día 1: presupuesto y plan

**Grupo:** Moreira Lourdes, Silva Isaac y Sued Jazmin

**Cómputo:** Colab T4 gratuito (referencia para los tiempos) + máquinas propias para desarrollar.
Ollama local 0.40.13 (el kit pide 0.40.10: en Colab usamos la del kit; si medimos local, lo declaramos).

**Dominio del Bloque 2:** Mundial (no presentamos propuesta de dominio propio a tiempo).
Armamos un conjunto propio de ≥15 tareas sobre los datos del Mundial.

**Plan:**
- 17–18/11: repo desde la plantilla, kit andando (uv sync, datos, tests en verde) ✅
- 19–22/11: Bloque 1 — implementar `bucle`, correr las 30 tareas, documentar un arreglo
- 22–25/11: Bloque 2 — conjunto de evaluación (congelarlo antes de medir), líneas de base, 2 decisiones
- 26–28/11: informe final, trazas en el repo

**Qué recortaríamos primero:** no quedó asentado en esta entrada inicial; el 24/11 se
priorizaron las líneas de base, comparaciones controladas y repeticiones, y la prueba ciega
se redujo posteriormente de ocho a cinco preguntas (ver entradas del 24/11 y 03/12).

## 2026-11-17 — Bloque 1: primera versión del loop (v0)

Partimos del `agente()` del Notebook A de la clase 11 y lo adaptamos al kit. Decisiones que **no** salen del enunciado, con su motivo:

| Decisión | Motivo |
|---|---|
| Validación de argumentos escrita a mano (tipos, obligatorios, sobrantes), sin `jsonschema` | El enunciado no permite librerías externas en el Bloque 1 |
| Los errores vuelven al modelo con qué falló, qué se esperaba (la firma) y qué hacer | En la clase (§3.6), un error que enseña hace que el modelo corrija en la vuelta siguiente |
| Si el modelo escribe texto sin llamar herramientas, le recordamos usar `terminar` (hasta 2 veces) y después cortamos con `error` | El kit avisa que los modelos a veces "escriben" la llamada; preferimos darle otra oportunidad antes que perder la respuesta |
| `terminar` con `"null"`, `"none"` o vacío como texto cuenta como negarse | Es lo que el modelo quiso decir; evita contar como "inventó" un null mal escrito |
| Si pide otras herramientas después de `terminar` en la misma respuesta, se ignoran (y queda en la traza) | `terminar` es la decisión final |
| Una llamada repetida idéntica se ejecuta igual pero con un aviso "ya hiciste esta llamada" | La clase (§3.7) muestra el loop repetido como falla típica; avisar es más barato que cortar |
| Reintentos: hasta 3, con espera 1 s, 2 s, 4 s; no se reintenta si el prompt no entra en `num_ctx` | Un error de red es pasajero; un prompt demasiado largo va a fallar igual |
| Timeout por herramienta: 10 s (en un hilo aparte) | Una consulta colgada no tiene que colgar al agente |
| Recorte de resultados a 4.000 caracteres con aviso de cuántos faltan | Lo que vuelve se relee en cada vuelta (clase §3.9) |
| Eventos extra en la traza: `parada` (por qué cortó), `texto_sin_herramienta`, `pedidos_ignorados` | Una corrida sin razón de parada no se puede auditar |

**Tests:** 13 tests nuevos (`tests/test_bucle.py`) con un modelo guionado, uno por freno. Cambiamos 3 tests del kit que asumían que el loop no estaba implementado.

**Primera prueba con el modelo real** (pregunta ancla, mun-024): traza válida, pero se negó a responder. La traza muestra que en el paso 2 pidió `buscar_jugador("P-14758")`: un id que no vino de ningún resultado, sino del **ejemplo de la descripción** de la herramienta (`por ejemplo P-14758`, que es Messi). Candidato para el "arreglo explicado".

## 2026-11-17 — Resultado de v0 (30 tareas públicas, máquina local, no T4)

Corrida `trazas/v0_base` · CSV en `resultados/v0_base.csv`.

- **Aciertos: 15 de 30** (fáciles 9/13, medias 6/10, difíciles 0/7). Imposibles bien negadas: 1 de 4.
- 108 llamadas al modelo · 174.290 tokens · 1.412 s.
- Resultados: acierto 15 · error de respuesta 6 · sin respuesta 6 · inventó 2 · se negó (siendo posible) 1.

**Lectura de las trazas de las 6 sin respuesta:**
- **5 de 6 (mun-008, 009, 026, 029, 030): el modelo escribió la llamada a `terminar` como texto** (por ejemplo `terminar("8", "...")` o un JSON suelto) en vez de llamarla. Los 2 recordatorios no alcanzaron: repitió el mismo texto. En 3 de esas 5 la respuesta escrita era la correcta (8, 9733, 23).
- 1 de 6 (mun-023): pidió `partidos(1978)` cinco veces seguidas; nuestro aviso de "llamada repetida" volvía a mandar el resultado entero, la conversación creció y pasó los 8.192 tokens de `num_ctx`.
- mun-024 (se negó): el id `P-14758` copiado del ejemplo de la descripción de la herramienta.

## 2026-11-17 — Decisión: qué hacer cuando el modelo escribe `terminar` como texto

**El problema (visto en las trazas de v0):** en 5 de las 6 tareas sin respuesta, el modelo tenía la respuesta pero escribió la llamada como texto (`terminar("8", "...")`, o un JSON suelto) en vez de llamar a la herramienta. Ollama solo pone en `tool_calls` lo que viene entre etiquetas `<tool_call>`; lo demás queda como texto, y nuestro loop solo miraba `tool_calls`. Los recordatorios no sirvieron: el modelo repitió el mismo texto.

**Opciones que consideramos.** A partir de las fallas observadas en las trazas, el grupo definió tres alternativas y decidió comparar B y C en lugar de elegir una sin medirla:

| Opción | Qué hace | A favor | En contra |
|---|---|---|---|
| A · Pedírselo mejor en el prompt | Instrucciones más fuertes | Gratis | Ya lo decía el prompt y no alcanzó: "advertir no alcanza" (clase 12 §4.3) |
| **B · Forzar el formato** | Si escribe texto, una llamada más con la salida restringida a `{respuesta, motivo}` (parámetro `formato` de Ollama) | El formato queda garantizado; es el modelo quien entrega la respuesta | Una llamada más; garantiza la forma, no el contenido |
| **C · Leer el texto** | El programa busca un `terminar(...)` dentro del texto | No cuesta llamadas | Más frágil: depende de reconocer cada forma de escribirlo |

**Descartamos A** porque ya estaba en el prompt y en el recordatorio.

**Cómo comparamos (controlado):** el único cambio entre v0, B y C es la clave `[loop] terminar_texto` (`configs/opcion_B_forzar.toml`, `configs/opcion_C_leer.toml`). Mismo modelo, mismo prompt, mismas herramientas, temperatura 0 y semilla 1337. **No** arreglamos todavía las otras dos fallas (aviso de llamada repetida y el id de ejemplo) para que la diferencia se deba solo a esta decisión.

**Tests:** 10 tests nuevos, con los textos reales copiados de las trazas de v0. Prueba manual de B en mun-008: el modelo escribió `terminar("8", ...)` como texto, la llamada forzada devolvió `{"respuesta": "8", ...}` y la tarea quedó respondida.

**Resultados:** ver la próxima entrada y `resultados/comparacion_terminar_texto.md`.

## 2026-11-17 — Resultados: v0 vs B (forzar) vs C (leer)

Detalle completo, tarea por tarea: `resultados/comparacion_terminar_texto.md`. CSV crudos: `resultados/v0_base.csv`, `resultados/v1_opcionB_forzar.csv`, `resultados/v1_opcionC_leer.csv`.

| | v0 | B · forzar | C · leer |
|---|---|---|---|
| Aciertos (de 30) | 15 | **19** | 18 |
| Difíciles (de 7) | 0 | 2 | 2 |
| Imposibles bien negadas (de 4) | 1 | 2 | 1 |
| Sin respuesta | 6 | 0 | 1 |
| Tokens | 174.290 | 139.142 | 155.876 |

- Las 90 trazas son válidas; no hubo reintentos ni tareas cortadas por el runner (un corte de internet durante la corrida no afectó porque Ollama corre local).
- 23 de 30 tareas dieron exactamente lo mismo en las tres corridas (mismos tokens): con temperatura 0 y semilla fija, el modelo es determinista acá. Las diferencias vienen solo del mecanismo.
- B y C recuperan los mismos 3 aciertos reales (mun-008, 026, 029). En mun-009 y mun-030 el texto existía pero la respuesta era incorrecta: el problema ahí es de razonamiento, no de formato.
- La diferencia B vs C es solo mun-023 (imposible). B la cuenta como acierto, pero el modelo se negó **sin consultar ninguna herramienta**: acertó sin evidencia. C cayó en el loop de llamadas repetidas → pasó `num_ctx` (falla de v0 todavía abierta).
- **Resolución posterior del grupo:** B queda como versión oficial por robustez (también cubre cuando el modelo escribe como texto una llamada que no es `terminar`), aceptando 1 llamada extra cuando se activa.

## 2026-11-19 — v2: aviso corto ante una llamada repetida

- Cambio: cuando el modelo repite exactamente la misma llamada, el aviso ya **no reenvía** el resultado (en v0 lo reenviaba y en mun-023, con la opción C, llenó `num_ctx`). Base: B (`terminar_texto = "forzar"`, que pasa a ser la configuración oficial).
- Resultado (`trazas/v2_aviso_corto`): **19/30, idéntico a B, con los mismos 139.142 tokens.** Con B esa falla no aparecía en las 30 tareas públicas (solo había aparecido con C), así que el arreglo **no tiene efecto medido** en este conjunto. Lo dejamos porque protege contra una falla que sí vimos; no lo contamos como mejora.

## 2026-11-19 — Alcance: la mejora de `partidos` pasa al Bloque 2

Habíamos planeado una v4 del Bloque 1 que rediseñara `partidos` (devuelve 52–64 partidos y se recorta a 4.000 caracteres: mun-004, 018 y 027 fallan por eso). La movemos al Bloque 2: las preguntas propias necesitan varias herramientas nuevas (premios, planteles, goles de un partido, partidos filtrados) y conviene diseñarlas juntas para que no se pisen ("pocas y ortogonales", clase 12 §4.4). El Bloque 1 queda como el loop sobre las herramientas del kit.

## 2026-11-19 — v3: sin id real en el ejemplo de las herramientas

- Cambio: en `buscar_jugador` y `goles`, la descripción del parámetro decía "(por ejemplo P-14758)", que es el id de Messi. Ahora dice "o su id (P- y números) tal como lo devolvió otra herramienta. No inventes ids". Cambiar la descripción de una herramienta cambia el prompt de **todas** las tareas.
- Resultado (`trazas/v3_sin_id_ejemplo`): **19/30, igual que v2**, pero con dos cambios que se compensan:
  - **mun-024 se arregló** (se negaba → 23 ✓). Traza: `buscar_torneos(1978)` → `buscar_jugador("Mario Kempes")` → `calcular("1978-06-25 - 1954-07-15")` → 23. Ya no copia el id del ejemplo.
  - **mun-029 se rompió** (23 ✓ → 25 ✗). Traza: después de `goleadores(2014)` (James Rodríguez) **no buscó al jugador** e hizo `calcular("2014-07-13 - 1988-12-12")`: la fecha de nacimiento **la inventó** (la real es 1991-07-12). Ninguna herramienta devolvió "1988-12-12".
  - Otros cambios de valor, sin cambiar el resultado: mun-009 (93 → 20, esperado 22), mun-022 (91800 → 91000, inventado), mun-028 (6 → 5, esperado 1).
- Lectura: el arreglo funcionó para lo que apuntaba (mun-024). Lo de mun-029 muestra que un cambio chico en el texto de las herramientas mueve otras decisiones del modelo; con temperatura 0 es determinista para un mismo prompt, pero no estable frente a cambios del prompt. La falla nueva (un dato inventado que entra a `calcular`) es exactamente lo que un **chequeo de evidencia** atraparía: "1988-12-12" no sale de ninguna observación. Lo dejamos para el Bloque 2.
- Mantenemos v3: arregla una falla causada por nuestro harness (el ejemplo con un id real); la de mun-029 es del modelo.

## 2026-11-19 — Cierre del Bloque 1

- **Versión final: v3** (etiqueta `bloque1-final`). Elegida por el grupo: mismo puntaje que v2 (19/30) pero sin la falla del id copiado, que era causada por nuestro harness.
- **Libro cerrado** (local, `trazas/libro_cerrado_local`): 5/30, 0 medias y 0 difíciles, 3 de 4 imposibles inventadas. El agente suma +14 aciertos verificables a ~50 veces el costo en tokens.
- Pendiente: correr v3 y libro cerrado en la T4 (`COLAB_PASOS.md`) y completar A.8 del informe.
- El informe (`informe_final.md`, Apéndice A) tiene todo el Bloque 1: qué construimos, decisiones con motivo, arreglo explicado (mun-008), tarea negada (mun-012), historia de versiones, causas de las fallas restantes y libro cerrado.

## 2026-11-19 — Corrida final del Bloque 1 en la T4 (Colab)

- Corrida por el grupo en Colab (T4, Ollama 0.40.10, mismo digest del modelo). Trazas `trazas/final_v3_t4` y `trazas/libro_cerrado_t4`, todas válidas.
- **Agente v3: 20/30** en 203 s · **libro cerrado: 6/30** en 8,6 s.
- 4 tareas del agente dieron distinto que en la máquina local (mun-004, 009, 027, 029; una pasó a acierto). Con temperatura 0 y semilla fija, el cambio de hardware alcanza para cambiar respuestas. Decisión: comparar versiones siempre en la misma máquina, y usar esta diferencia como primera idea del ruido (±1 en 30). La cota formal, con repeticiones, va en el Bloque 2.
- **Bloque 1 cerrado.** Informe: `informe_final.md`, Apéndice A (A.8 con los números de la T4).

## 2026-11-19 — Bloque 2: herramientas propias y conjunto de evaluación congelado

**Herramientas** (`herramientas/propias.py`, diseño y motivos en `herramientas/DISENO.md`). Se eligen con `[herramientas] conjunto = "propias"` (`configs/bloque2_base.toml`); `config.toml` sigue en `"kit"` para que el Bloque 1 se reproduzca igual.
- Nuevas: `plantel`, `premios`, `estadios`. Rediseñadas: `partidos` (filtros, orden por goles, conteos, `balance` del equipo, resumen de una línea con muchos partidos, detalle con goles con pocos) y `buscar_goles` (reemplaza a `goles`: goles uno por uno con minuto, período, tipo y posición del autor). Mejorada: `buscar_torneos` (siempre devuelve la `cobertura`). Iguales: `goleadores`, `buscar_jugador`, `calcular`, `terminar`. Total 10 (el kit tenía 7).
- Partimos de las preguntas del grupo: cada herramienta existe porque al menos una pregunta la necesita. Descartamos `seleccion` y `enfrentamientos` como herramientas aparte (las cubre `partidos` con `equipo` y `rival`): pocas y que no se pisen (clase 12 §4.6).
- `buscar_goles` desambigua sola con el torneo (dos "Stábile": Guillermo 1930 y Eliana 2019).
- El loop ahora también valida `enum` (valores permitidos), así un valor inválido vuelve como error que enseña.
- Tests: 19 de herramientas (`tests/test_propias.py`) y 3 del conjunto (`tests/test_tareas_propias.py`). Total 249.

**Conjunto de evaluación** (`tareas/mundial_propias.json`, generado por `tareas/verificadores_propias.py`, que recalcula cada respuesta con SQL, sin modelo ni herramientas): **29 tareas** (8 fáciles, 12 medias, 9 difíciles; 6 imposibles). El grupo escribió las preguntas y definió sus reformulaciones cuando detectó ambigüedades o falta de una respuesta única. El asistente de código ayudó a llevar esas decisiones al archivo y a automatizar la verificación. El historial está en `tareas/propias_borrador.md`.

**CONGELADO** en este commit, antes de correr el agente sobre él. Cualquier cambio posterior va como entrada en este registro.

## 2026-11-19 — Bloque 2: agente base con herramientas propias (exploración, local)

- Propias: **17/29** (imposibles bien negadas 2/6). Kit: **22/30** (v3 con herramientas del kit: 19/30). Trazas `trazas/b2_base_*`, análisis completo en `resultados/b2_base_analisis.md`.
- Las herramientas nuevas arreglan 6 tareas del kit y empeoran 4 (+3 netos), a casi el doble de tokens (271.586 vs 149.679).
- Fallas con las propias: inventa en imposibles (4, una de ellas se negó pero escribió la negación como texto), confunde "más joven" con el premio "mejor joven" (2), se equivoca de camino (4), lee mal un resultado correcto (2).
- A partir de este análisis, el grupo eligió como candidatas para las dos decisiones el **verificador de la respuesta** (ataca las invenciones) y la **planificación** (ataca los caminos equivocados). La decisión se validaría con las pruebas siguientes.

## 2026-11-24 — Cómo medimos el ruido (cota de ruido del Bloque 2)

- Problema: con temperatura 0 el modelo es determinista en una misma máquina, así que repetir una corrida da idéntico y no muestra variación. Pero el ruido existe: cambiar unas palabras de una herramienta rompió una tarea no relacionada (v3, mun-029), la T4 y la máquina local difieren en 4 de 30, y con las herramientas nuevas se arreglaron 6 tareas del kit y se rompieron 3.
- Opciones: (A) repetir cada versión con temperatura > 0 y distintas semillas; (B) comparar pregunta por pregunta y estimar un intervalo con bootstrap, sin correr más.
- **Decisión del grupo: A.** Motivo (del grupo): "algunas se arreglaron y otras se rompieron en igual medida, por lo que no podemos asegurar que la mejora no sea aleatoria".
- Cómo: cada versión (base, verificador, planificación) se corre **3 veces con temperatura 0,5 y semillas 1, 2 y 3**, sobre las preguntas propias y las del kit; se reporta el promedio y el rango. La corrida a **temperatura 0** se mantiene como resultado de referencia de cada versión. Cambiar la temperatura se declara en el informe (el enunciado lo permite si se declara y se mide).
- Si alcanza el tiempo, se agrega B con los mismos datos.

## 2026-11-24 — Qué tiene que mover cada decisión (definido ANTES de medir)

Lo fijamos antes de ver ningún resultado de las decisiones, para no elegir después el número que "salió lindo".

| Decisión | Para qué existe | Métrica principal | Sobre qué tareas | Condición |
|---|---|---|---|---|
| **Verificador** | Que no invente | **Invenciones en las imposibles** (base local: 4 de 6 propias, 2 de 4 del kit) | Las 10 imposibles (6 propias + 4 del kit) | Sin perder aciertos en las posibles |
| **Planificación** | Que no se equivoque de camino | **Aciertos en las difíciles** (base local: 5 de 9 propias, 3 de 7 del kit) | Las 16 difíciles (9 propias + 7 del kit) | Sin empeorar las fáciles |

Además se reportan siempre: aciertos totales, tokens y tiempo.

**Afirmaciones tentativas (refutables):**
- Verificador: "baja las invenciones en las imposibles de 6 a 2 o menos (de 10), sin perder aciertos en las posibles".
- Planificación: "sube los aciertos en las difíciles en al menos 3 (de 16), sin empeorar las fáciles".

Se consideran mejoras solo si el rango de las 3 repeticiones (temperatura 0,5) no se superpone con el de la base. Si se superponen, lo informamos como resultado no concluyente y analizamos pregunta por pregunta qué arregló y qué rompió cada decisión.

## 2026-11-24 — Paso 0: "más joven" vs premio "mejor joven" (arreglo de herramientas, no decisión de agente)

- Falla vista en `b2_base_propias`: para "el más joven" (dom-010, dom-024) el modelo pidió `premios(mejor_joven)` en vez de `plantel`.
- Cambio 1 (descripciones): `premios` aclara que `mejor_joven` es un premio y NO el de menor edad, y remite a `plantel`; `plantel` dice que es la herramienta para el más joven. Prueba: en las dos tareas el modelo pasó a pedir `plantel` ✓, pero las dos siguieron mal.
- Cambio 2 (salida de `plantel`): dom-010 recibía la lista bien ordenada (Edu, Brazil, primero) y respondía "North Korea" (el tercero). Ahora `plantel` devuelve al primero nombrado (`el_mas_joven` o `el_de_dorsal_mas_alto`) y la **edad al empezar el Mundial**, para no tener que comparar fechas ("impedir en vez de advertir", clase 12 §4.3). Prueba: dom-010 → Brazil ✓.
- dom-024 sigue mal por otra causa: pide `plantel(2022)` **sin filtrar por Argentina** (encuentra a Moukoko, de Alemania). Es un error de camino: lo dejamos para la planificación.
- **Aviso honesto:** estos dos arreglos se motivaron en fallas del conjunto de evaluación propio (que está congelado: no se tocaron las preguntas). Por eso el agente base se vuelve a medir completo con estas herramientas antes de comparar las decisiones, y lo declaramos en el informe.

## 2026-11-24 — `plantel` generalizado y verificador (decisión 1), primera versión

**`plantel` con 4 extremos** (`orden`: mas_joven, mas_viejo, dorsal_mas_alto, dorsal_mas_bajo), siempre con el primero nombrado y la edad al empezar el Mundial. Motivo (planteo del grupo): el campo `el_mas_joven` solo era una curita para una pregunta; generalizado, resuelve una familia de preguntas, incluidas las que no escribimos ("lo resuelve la herramienta, no el modelo", clase 12 §4.3–4.4).

**Prevención de overfitting** (planteo del grupo): ajustamos herramientas mirando fallas del conjunto de evaluación. Para medirlo, el grupo escribe **8 preguntas nuevas** que no se corren hasta la medición final (conjunto "ciego"). Desde ahora no se ajustan herramientas mirando el conjunto de evaluación.

**Verificador v1** (`[decisiones] verificador = true`, `configs/b2_verificador.toml`): antes de aceptar `terminar`, (1) si la respuesta es una negación escrita como texto, se toma como null; (2) si alguna parte de la respuesta no aparece en ningún resultado de herramienta de la corrida, se rechaza con un mensaje que explica qué hacer (hasta 2 veces; después se acepta marcada). En la respuesta forzada (opción B), sin evidencia → null. 15 tests nuevos (270 en total).

Prueba con el modelo real (4 imposibles en las que inventaba + 2 posibles):
- dom-008 (posesión): dijo "57", rechazado, corrigió a null ✓. dom-018 (clima): la negación escrita se convirtió en null ✓.
- dom-019 (árbitro): "Marco Materazzi" ✗ y dom-020 (ciudad de Messi): "Montevideo" ✗ **pasaron el verificador**: el texto aparece en los resultados (Materazzi en los goles de la final 2006; Montevideo en partidos de 1930) pero no responde la pregunta. Es el límite del chequeo por texto que muestra la clase 11 §3.8.
- dom-013 siguió bien; dom-021 pasó de 1 ✓ a 0 ✗ **sin intervención del verificador** (lo aceptó): el camino cambió por el cambio en la descripción de `plantel`. Otro ejemplo del ruido.

Pendiente de decisión del grupo: agregar un segundo control "por sentido" (una llamada al modelo que juzga si la respuesta está respaldada por los datos para esa pregunta).

## 2026-11-24 — Planificador (decisión 2), primera versión

**Diseño** (`[decisiones] planificador = true`, `configs/b2_planificador.toml`): plan-and-execute liviano. Antes del loop, una llamada sin herramientas y con salida restringida a `{pasos, dato_que_responde}` le pide un plan (con el catálogo de herramientas en una línea cada una y la consigna de identificar exactamente qué entidad pide la pregunta). El plan queda en la conversación y el loop sigue igual. Si el plan no sale legible, se sigue sin plan (queda en la traza). 3 tests nuevos (273 en total).

**Prueba con el modelo real** en las 8 difíciles donde el agente base se equivocaba de camino (5 propias + 3 del kit), más 1 fácil de control:
- **Arregló 4 de 8:** dom-014 (8 ✓: ahora busca los goles de Stábile, no los de Argentina), dom-025 (30 ✓), mun-028 (1 ✓), mun-029 (23 ✓). La fácil de control siguió bien.
- Sigue mal en 4: dom-023 (third-place match; esperado round of 16), dom-024 (el plan decía "plantel del campeón" pero ejecutó `plantel(2022)` sin filtrar), dom-027 (1; esperado 6), mun-025 (sumó 6 + 5 + 7 = 18; esperado 6 + 6 + 8).
- Observación: los planes tienen errores (argumentos mal escritos como `"año"`; en dom-025 el plan nombró a "Zinedine Zidane" de memoria), pero **la ejecución los corrigió con los resultados** (pidió `premios(1998)` y usó a Šuker). El plan ayuda a ordenar los pasos aunque no sea perfecto. En dom-024 pasa lo contrario: el plan era bueno y no se siguió.
- Costo: una llamada más por pregunta.

Muestra chica (8 tareas, una corrida, local): no alcanza para afirmar nada. La medición oficial es en la T4 con 3 repeticiones.

## 2026-11-24 — No agregamos el segundo control ("por sentido") al verificador

- Decisión del grupo. Motivos: el enunciado pide dos decisiones medidas y ya las tenemos (verificador y planificador); quedan 5 días y lo prioritario es medir en la T4 y escribir el informe; y queremos una presentación simple de contar.
- El límite del verificador por texto (deja pasar una respuesta que aparece en los datos pero no responde la pregunta: Materazzi, Montevideo) va al informe como limitación, con el control por sentido como mejora futura.

## 2026-11-24 — Verificador con juez ("control por sentido"): prueba

El grupo pidió probar la segunda etapa antes de descartarla, porque las imposibles son lo más importante para el enunciado.

**Diseño** (`[decisiones] verificador_sentido = true`, `configs/b2_verificador_sentido.toml`): si la respuesta pasa el control por texto, una llamada al mismo modelo, en una conversación nueva y corta (pregunta, respuesta y hasta 12.000 caracteres de datos), con salida restringida a `{respaldada, motivo}`, decide si la respuesta está respaldada y responde exactamente lo que pide la pregunta. Si no, se rechaza (cuenta para los 2 rechazos). Si el juez no devuelve JSON legible o no responde, no bloquea. 5 tests nuevos (278 en total).

**Prueba local, misma tarea con y sin juez** (6 imposibles donde inventaba + 6 posibles que ya acertaba):

| | Solo texto | Texto + juez |
|---|---|---|
| Imposibles bien negadas (de 6) | 4 | **5** (el juez atrapó a Materazzi en dom-019) |
| Posibles correctas (de 6) | 6 | 6 (un rechazo equivocado en dom-022, que el modelo superó) |
| Llamadas al modelo (12 tareas) | 40 | 53 (+33%) |

- El juez no atrapó dom-020 ("Montevideo": juzgó que los datos lo respaldaban) ni mun-022 ("74000" espectadores: el número aparece como capacidad de un estadio y el juez lo aceptó). Es el mismo modelo chico: se equivoca en lo mismo que el agente.
- Muestra chica (12 tareas, una corrida). Decisión pendiente del grupo.
- Nota: en el primer análisis el script de comparación leyó la misma carpeta para las dos variantes (un patrón de búsqueda que abarcaba a las dos) y mostraba resultados idénticos; se corrigió antes de sacar conclusiones.

## 2026-11-24 — Decisión: el verificador queda con las dos etapas (texto + juez)

- Decisión del grupo, después de la prueba anterior: el juez suma una imposible bien negada (5/6 vs 4/6) sin romper posibles en la muestra, a +33% de llamadas. Las imposibles son la prioridad.
- **"Verificador" (decisión 1) = control por texto + juez.** `configs/b2_verificador.toml` pasa a tener las dos etapas; la versión solo texto queda como `configs/b2_verificador_solo_texto.toml`, como referencia.
- En el informe se cuenta como un verificador de dos etapas, con su límite: el juez es el mismo modelo y se equivoca en lo mismo (Montevideo, 74000).

## 2026-11-24 — Línea de base "camino fijo" y script de mediciones oficiales

**Camino fijo** (`camino_fijo.py`): sin loop. El modelo elige UNA herramienta, el programa la ejecuta y el modelo responde con salida restringida (la misma llamada forzada de la opción B). Mismas herramientas, mismo mensaje de sistema, misma validación y mismas trazas que el agente: la única diferencia es el loop. Es el escalón 3 de la clase 12 (§6.3). Prueba: dom-001 (fácil) → France ✓; dom-027 (difícil, dos pasos encadenados) → se negó. 4 tests nuevos (282 en total).

**`medir_bloque2.py`**: corre las 28 corridas oficiales en orden y se puede retomar si Colab se corta: base, verificador y planificador a t0 (temperatura 0) sobre propias y kit, más camino fijo y libro cerrado; después las 3 repeticiones (temperatura 0,5, semillas 1, 2, 3). Si existe `tareas/mundial_ciegas.json` (las preguntas nuevas), corre las 3 versiones a t0 sobre ellas. Escribe `resultados/b2_t4/resumen.md` con las métricas fijadas antes de medir. Probado de punta a punta con una pregunta.

Decisión del grupo: las mediciones oficiales van en **una sola Colab (T4)**, no en la máquina local (serían ~12 h y los tiempos no cumplirían la regla del enunciado).

## 2026-11-24 — Resultados oficiales del Bloque 2 (T4, Colab)

Corrido por el grupo en Colab con `medir_bloque2.py`: 28 corridas, 826 trazas, todas válidas. Tabla por conjunto: `resultados/b2_t4/resumen.md`. Las cifras de abajo juntan las 59 preguntas (29 propias + 30 del kit: 10 imposibles, 16 difíciles, 49 posibles). t0 = temperatura 0; r1–r3 = temperatura 0,5, semillas 1–3.

| | Aciertos t0 | Aciertos r1–r3 | Inventadas t0 | Inventadas r1–r3 | Difíciles t0 | Difíciles r1–r3 | Posibles r1–r3 | Tokens t0 | Tiempo t0 |
|---|---|---|---|---|---|---|---|---|---|
| Libro cerrado | 12 | — | 6 | — | 3 | — | — | 6.151 | 22 s |
| Camino fijo | 28 | — | 1 | — | 5 | — | — | 171.370 | 277 s |
| **Base** | 36 | 38, 36, 36 | 6 | 5, 6, 6 | 7 | 7, 7, 7 | 33, 32, 32 | 553.367 | 448 s |
| **Verificador** | 40 | 37, 41, 38 | **1** | **1, 1, 1** | 7 | 5, 7, 5 | 28, 32, 29 | 644.621 | 656 s |
| **Planificador** | 39 | 36, 42, 38 | 5 | 5, 5, 6 | 8 | 5, 10, 8 | 32, 38, 35 | 986.360 | 1.154 s |

**Contra lo que fijamos antes de medir:**
- **Verificador** — "baja las invenciones de 6 a 2 o menos (de 10), sin perder aciertos en las posibles": **la primera parte se cumple con claridad** (base 5–6, verificador 1 en las cuatro corridas: los rangos no se tocan). **La condición no se cumple:** en las posibles baja de 32–33 a 28–32 (≈ −2,7 en promedio). Afirmación **parcialmente refutada**: casi elimina las invenciones, a costa de rechazar algunas respuestas correctas.
- **Planificador** — "sube los aciertos en las difíciles en al menos 3 (de 16), sin empeorar las fáciles": difíciles 7 (base, las 4 corridas) contra 8 / 5, 10, 8. Los rangos se superponen y el promedio sube 0,7. **Refutada.** Las fáciles no empeoran (16–17 → 17–19). Cuesta ≈ 1,6× tokens y ≈ 2,6× tiempo.
- **Camino fijo:** 28 contra 36 del agente base: el loop se justifica en general. Pero en las preguntas **propias** el camino fijo saca 16 y el agente base 15 (en las del kit: 12 contra 21). Lectura: diseñamos las herramientas a partir de nuestras preguntas, y muchas pasaron a resolverse con una sola consulta. Es otra señal del sobreajuste que nos preocupaba; las 8 preguntas ciegas lo van a mostrar mejor.
- **Ruido:** con temperatura 0,5 el agente base varía 36–38 aciertos; el planificador, 36–42. Diferencias de 1 o 2 aciertos en el total no son concluyentes.

## 2026-12-03 — Conjunto ciego (5 preguntas nuevas), congelado antes de correrlo

- 5 preguntas escritas por el grupo al final, que no se usaron para diseñar ni ajustar nada: `tareas/mundial_ciegas.json`, generado por `tareas/verificadores_ciegas.py` (SQL, sin modelo ni herramientas). Sirven para medir el sobreajuste (comparar con el conjunto propio).
- Cambios antes de congelar: la 3 se reformuló ("la final del Mundial que se jugó en el estadio de mayor capacidad" era ambigua: el Maracanã se usó en 1950, sin partido final, y en 2014) → "¿Quién ganó la última final que se jugó en el estadio de mayor capacidad?". En la 4, el verificador detectó un empate si la edad se cuenta en años (Barthez 1998 y Courtois 2018, 26 años al empezar el Mundial); se calcula la edad exacta el día de la final, cuando se recibe el premio → Courtois. La pregunta no cambió.
- Se corren en Colab (T4) con `medir_bloque2.py`, que al encontrar el archivo incluye tres corridas a t0 (15 trazas en total), para que todo el Bloque 2 quede medido en la misma máquina.

## 2026-12-03 — Conjunto ciego: resultados (máquina local)

- Corrido en la máquina local (MacBook M2, Ollama 0.40.13) porque no había token de GitHub a mano para Colab. Decisión del grupo: el objetivo es ver si el agente funciona con preguntas nuevas, no compararlo en números con las otras corridas. Trazas en `trazas/b2_local/ciegas/` (separadas de las de la T4), CSV en `resultados/b2_local/`.
- **Resultado: base 0/5, verificador 1/5, planificador 1/5.**

| | Base | Verificador | Planificador |
|---|---|---|---|
| ciega-001 clima (imposible) | ✗ negación escrita como texto | ✓ negada | ✗ inventó "Llovía ligeramente" |
| ciega-002 capacidad, primer gol de J. Álvarez (44000) | ✗ 89000 | se negó (el juez rechazó 89000) | ✗ 89000 |
| ciega-003 ganador de la última final en el estadio más grande (Germany) | ✗ Argentina | ✗ Argentina | ✓ Germany |
| ciega-004 arquero más joven con el Golden Glove (Courtois) | ✗ tope de pasos | ✗ tope de pasos | ✗ Emiliano Martínez |
| ciega-005 goles del Mundial con más goles (172) | ✗ sin respuesta | ✗ sin respuesta | ✗ sin respuesta |

- **Lectura:** los resultados refuerzan el riesgo de sobreajuste que temíamos, aunque el conjunto
es pequeño y el entorno difiere de la T4. Las 004 y 005 piden comparar todos los Mundiales y ninguna herramienta lo hace de una vez: `premios` es por torneo (el agente pidió 1930, 1934, 1938... hasta el tope de pasos) y ninguna herramienta cuenta goles por Mundial. Las herramientas quedaron diseñadas para nuestras 29 preguntas. Las 002 y 003 son errores de camino (en la 003, el planificador acertó). El verificador volvió a evitar la invención en la imposible; el planificador volvió a inventar.
- **No se ajusta nada con estas preguntas** (dejarían de ser ciegas). Va al informe como la principal limitación.

## 2026-12-03 — Revisión de coherencia documental

- Se contrastó el informe con el enunciado, el código, los resultados oficiales y los CSV de la prueba ciega. Se incorporó esta última como evaluación exploratoria separada, se precisaron el criterio de puntuación, los límites del verificador y el alcance de las conclusiones. No se alteraron preguntas, código, métricas ni trazas.
- Se recuperó el resumen de jornadas del registro de desarrollo desde la versión anterior a la integración y se conservó la sesión exportada. La revisión de documentación contó con apoyo de ChatGPT; queda disponible para revisión del grupo.
