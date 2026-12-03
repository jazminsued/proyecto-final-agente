# Proyecto final — Un agente sobre los Mundiales de fútbol

**IA Generativa Avanzada y Sistemas Multi-Agente** — Licenciatura en Tecnología Digital, UTDT.

Un agente que contesta preguntas sobre los Mundiales (masculinos 1930–2022, femeninos 1991–2019) con
**qwen3:8b** servido por **Ollama**: el modelo elige qué herramienta llamar en cada paso y el programa
(el *harness*) la valida, la ejecuta, le devuelve el resultado, lo frena si se pierde y deja una traza
de todo. Si los datos no alcanzan, el agente se niega (`respuesta = null`) en lugar de inventar.

Partimos del kit de la materia ([enunciado](ENUNCIADO.md)). El informe está en
[informe_final.md](informe_final.md) y cada decisión, con su motivo, en [decision_log.md](decision_log.md).

## Resultados principales (Colab, GPU T4)

| | Preguntas del kit (30) | Preguntas propias (29) |
|---|---|---|
| Libro cerrado (sin herramientas) | 6 | 6 |
| **Bloque 1** · loop v3, herramientas del kit | **20** | — |
| Camino fijo (una sola consulta, sin loop) | 12 | 16 |
| **Bloque 2** · agente base, herramientas propias | 21 | 15 |
| Bloque 2 + verificador | 22 | 18 |
| Bloque 2 + planificador | 22 | 17 |

Aciertos a temperatura 0. Con las 3 repeticiones (temperatura 0,5), el verificador baja las respuestas
inventadas en las 10 imposibles de 5–6 a 1, en todas las corridas. Detalle: `resultados/b2_t4/resumen.md`.

## Qué hay acá

| Ruta | Qué es | Quién |
|---|---|---|
| [agente.py](agente.py) | **El loop** (`bucle`) y el harness: validación, errores que enseñan, recorte, reintentos, frenos, la respuesta forzada (opción B) y las dos decisiones del Bloque 2 (verificador y planificador) | grupo |
| [camino_fijo.py](camino_fijo.py) | Línea de base sin loop: una herramienta y una respuesta | grupo |
| [config.toml](config.toml) | Configuración del **Bloque 1** (versión final v3). Se copia entera en cada traza | kit + grupo |
| `configs/` | Configuraciones de cada versión medida (ver abajo) | grupo |
| `herramientas/mundial.py` | Las 7 herramientas del kit (Bloque 1) | kit |
| `herramientas/propias.py` | Las 10 herramientas del **Bloque 2**; diseño y motivos en [herramientas/DISENO.md](herramientas/DISENO.md) | grupo |
| `tareas/mundial_publicas.json` | Las 30 preguntas del kit | kit |
| `tareas/mundial_propias.json` | Las 29 preguntas propias, congeladas el 19/11 | grupo |
| `tareas/mundial_ciegas.json` | 5 preguntas nuevas que no se usaron para diseñar ni ajustar nada (prueba de sobreajuste) | grupo |
| `tareas/verificadores*.py` | Recalculan cada respuesta con SQL, sin modelo ni herramientas | kit + grupo |
| [medir_bloque2.py](medir_bloque2.py) | Corre todas las mediciones oficiales del Bloque 2, en orden y retomable, y escribe el resumen | grupo |
| `correr_todas.py`, `evaluar.py`, `libro_cerrado.py`, `llm.py`, `trazas/` | Correr, puntuar, línea de base, cliente de Ollama, validador y escritor de trazas | kit |
| `trazas/<corrida>/` | Una traza JSONL por pregunta de cada corrida reportada | grupo |
| `resultados/` | CSV de cada corrida, comparaciones y análisis | grupo |
| `tests/` | 283 tests (los del kit + los nuestros: el loop con un modelo guionado, las herramientas contra SQL, los conjuntos) | kit + grupo |
| `registros_desarrollo/` | Las sesiones exportadas con el asistente de código | grupo |

### Las configuraciones

| Archivo | Versión |
|---|---|
| `config.toml` | **Bloque 1, final (v3)**: herramientas del kit, `terminar` forzado (opción B), aviso corto ante llamadas repetidas |
| `configs/opcion_B_forzar.toml`, `configs/opcion_C_leer.toml` | Las dos opciones comparadas en el Bloque 1 (v0 es `config.toml` con `terminar_texto = "recordar"`) |
| `configs/bloque2_base.toml` | **Bloque 2, agente base**: herramientas propias, sin decisiones |
| `configs/b2_verificador.toml` | Base + **verificador** (control por texto + juez) |
| `configs/b2_verificador_solo_texto.toml` | Base + verificador solo por texto (referencia) |
| `configs/b2_planificador.toml` | Base + **planificador** |

Las claves agregadas por el grupo en `config.toml` están marcadas con «(nuestro)».

## Instalación

Necesitás [uv](https://docs.astral.sh/uv/) y [Ollama](https://ollama.com/download). Solo biblioteca estándar
de Python (más `pytest` para los tests).

```bash
uv sync
uv run datos/descargar.py          # baja los CSV (commit fijado) y arma datos/worldcup.sqlite
uv run pytest                      # 283 tests; no hace falta Ollama
ollama pull qwen3:8b               # el modelo, con el tag explícito
```

## Cómo se corre

### Bloque 1 — el loop

```bash
# una pregunta
uv run agente.py -p "¿Qué edad tenía el goleador del Mundial 1978 el día de la final?" --log trazas/prueba

# las 30 preguntas del kit con la versión final (v3) y su puntaje
uv run correr_todas.py --corrida trazas/mi_corrida
uv run evaluar.py --corrida trazas/mi_corrida

# línea de base a libro cerrado
uv run libro_cerrado.py --corrida trazas/libro_cerrado
uv run evaluar.py --corrida trazas/libro_cerrado
```

Cada versión intermedia tiene su etiqueta en git: `v1-opcionB`, `v2-aviso-corto`, `v3-sin-id-ejemplo`,
`bloque1-final`.

### Bloque 2 — nuestro agente

```bash
# una pregunta con el agente base, con el verificador o con el planificador
uv run agente.py -p "¿Cuántos goles recibió la selección que terminó cuarta en el Mundial 1978?" --config configs/bloque2_base.toml
uv run agente.py -p "..." --config configs/b2_verificador.toml
uv run agente.py -p "..." --config configs/b2_planificador.toml

# un conjunto completo con una versión
uv run correr_todas.py --corrida trazas/mi_b2 --tareas tareas/mundial_propias.json --config configs/b2_verificador.toml
uv run evaluar.py --corrida trazas/mi_b2 --tareas tareas/mundial_propias.json

# línea de base "camino fijo"
uv run correr_todas.py --agente camino_fijo.py --corrida trazas/fijo --tareas tareas/mundial_propias.json --config configs/bloque2_base.toml

# las respuestas de los conjuntos propios, recalculadas con SQL
uv run python -m tareas.verificadores_propias
uv run python -m tareas.verificadores_ciegas
```

### Reproducir las mediciones oficiales (Colab, T4)

1. Abrí [colab/arranque.ipynb](colab/arranque.ipynb) en Colab, elegí la GPU **T4** antes de correr nada y
   corré las secciones 1 a 4 (en la 1 va `REPO = "<usuario>/<repo>"` y un token de GitHub con
   *Contents: Read and write*).
2. En una celda nueva: `!python medir_bloque2.py` (~1 h 30 en la T4). Corre las 3 versiones × 4 corridas
   (temperatura 0, y 0,5 con semillas 1, 2 y 3) sobre las preguntas propias y las del kit, las líneas de base
   (libro cerrado y camino fijo) y el conjunto ciego. Si Colab se corta, volver a correrlo retoma.
   `python medir_bloque2.py --plan` muestra la lista sin correr nada.
3. Subí `trazas/` y `resultados/` con la sección 6 del cuaderno.

El resumen queda en `resultados/b2_t4/resumen.md`; las trazas, en `trazas/b2_t4/<conjunto>/<corrida>/`.

## Versiones y hardware

| | Mediciones oficiales | Desarrollo y exploración |
|---|---|---|
| Máquina | Google Colab, GPU **NVIDIA T4** | MacBook con Apple M2 |
| Ollama | **0.40.10** (la del kit) | 0.40.13 |
| Modelo | `qwen3:8b`, digest `500a1f067a9f` | el mismo |
| Decodificación | temperatura 0, semilla 1337, `think` apagado, `num_ctx` 8192 en cada llamada; para el ruido, temperatura 0,5 con semillas 1, 2 y 3 | ídem |

Corridas de Colab: `trazas/final_v3_t4`, `trazas/libro_cerrado_t4` (Bloque 1) y `trazas/b2_t4/` (Bloque 2).
Las demás carpetas de `trazas/` son de la máquina local (comparaciones entre versiones del Bloque 1 y
exploración del Bloque 2). Con el mismo modelo y la misma configuración, la T4 y la máquina local difieren
en algunas respuestas: por eso cada comparación se hizo dentro de una misma máquina.

## Datos y licencias

Los datos son la *Fjelstul World Cup Database* (CC BY-SA 4.0), con versión fijada en
`datos/descargar.py`. Las tareas derivadas de ellos (las del kit, las propias y las ciegas) llevan la misma
licencia. El código es MIT. Detalle en [LICENCIAS.md](LICENCIAS.md).
