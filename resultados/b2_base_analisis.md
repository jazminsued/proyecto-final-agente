# Bloque 2 — Agente base con herramientas propias: dónde falla (exploración, máquina local)

Agente: loop v3 + `[herramientas] conjunto = "propias"` (`configs/bloque2_base.toml`), sin ninguna decisión de agente extra.
Corridas `trazas/b2_base_propias` y `trazas/b2_base_publicas`, todas las trazas válidas. **No son las cifras oficiales** (esas van en la T4): sirven para elegir las dos decisiones.

## Resultados

| | Preguntas propias (29) | Preguntas del kit (30) |
|---|---|---|
| **Aciertos** | **17** (59%) | **22** (73%) · con herramientas del kit (v3, local): 19 |
| Fáciles / medias / difíciles | 7/8 · 5/12 · 5/9 | 11/13 · 8/10 · 3/7 |
| Imposibles bien negadas | **2 de 6** | 2 de 4 |
| Tokens | 201.248 | 271.586 (v3 con el kit: 149.679) |

**Con las preguntas del kit, las herramientas nuevas suman +3 netos:** arreglan mun-004, 009, 013, 016, 018 y 027 (+6), pero empeoran mun-003, 011 y 023 y dejan sin respuesta mun-030 (−3, más una que ya fallaba). **Cuestan casi el doble de tokens:** 10 descripciones de herramientas en vez de 7, y resultados más ricos.

## Las 12 fallas con las preguntas propias, por causa

| Causa | Tareas | Qué muestra la traza |
|---|---|---|
| **1 · Inventa en las imposibles** | dom-008 (posesión: "55"), dom-019 (árbitro: "Zinedine Zidane"), dom-020 (ciudad de Messi: "Montevideo") | Consulta algo que no tiene el dato y contesta igual, de memoria |
| **1b · Se niega, pero con el formato equivocado** | dom-018 (clima) | Escribe `respuesta = "No hay datos sobre el clima..."` en vez de `null`: se negó bien, pero cuenta como inventada |
| **2 · Confunde "más joven" con el premio "mejor joven"** | dom-010, dom-024 | Pide `premios(mejor_joven)` en vez de `plantel(ordenar_por="edad")` |
| **3 · Se equivoca de camino (plan)** | dom-014 (busca los goles de Argentina, no los de Stábile), dom-023 (mira la fase de grupos de Bélgica), dom-025 (toma a Zidane como goleador de 1998), dom-027 (toma a Holanda como cuarto de 1978) | Pasos válidos, pero no los que pedía la pregunta |
| **4 · Lee mal un resultado correcto** | dom-011 (pide los 5 partidos con más goles y responde los 3 primeros, aunque el empate era entre 2), dom-016 (cuenta 2 cuando el resultado dice 1) | La herramienta devolvió lo correcto |

Con las preguntas del kit las causas se repiten: inventa en mun-022 ("94000" espectadores) y mun-023 ("55" de posesión); se equivoca de camino en mun-011, 025, 028 y 030; y en mun-029 calcula con la misma fecha dos veces.

## Qué decisión de agente ataca cada causa

| Decisión (menú del enunciado) | Ataca | Tareas que podría arreglar |
|---|---|---|
| **Verificador de la respuesta** antes de aceptar `terminar`: ¿cada dato sale de una herramienta?, ¿el texto es en realidad una negación? | 1 y 1b | dom-008, 018, 019, 020, mun-022, 023 (6) |
| **Planificación** (plan-and-execute): el modelo escribe primero los pasos y después los ejecuta | 3 | dom-014, 023, 025, 027, mun-011, 025, 028, 030 (8) |
| Arreglar la descripción de `premios` ("mejor_joven es un premio; para la edad usá `plantel`") | 2 | dom-010, 024. Es un arreglo de herramienta, no una "decisión de agente": va aparte |

**Recomendación del asistente:** decisión 1 = **verificador**, decisión 2 = **planificación**. Atacan las dos causas más grandes, en tareas distintas, así que se pueden medir por separado.
