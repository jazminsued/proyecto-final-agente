# Agente verificable sobre datos de los Mundiales

Proyecto final de **Inteligencia Artificial Generativa Avanzada y Sistemas Multi-Agente** —
Licenciatura en Tecnología Digital, Universidad Torcuato Di Tella.

**Grupo:** Moreira Lourdes, Silva Isaac y Sued Jazmin.

Construimos un agente sin frameworks que responde preguntas sobre la historia de los Mundiales a
partir de una base SQLite. El modelo decide qué herramientas consultar, encadena sus resultados y
deja una traza auditable. La versión final agrega un verificador de dos etapas para reducir respuestas
sin evidencia.

## Resultado principal

Las mediciones oficiales se hicieron en una GPU T4 con Ollama 0.40.10 y `qwen3:8b`. Sobre 59 tareas
(29 propias y 30 del kit):

| Sistema | Aciertos, temperatura 0 | Invenciones en 10 imposibles | Tokens | Tiempo |
|---|---:|---:|---:|---:|
| Libro cerrado | 12/59 | 6 | 6.151 | 22 s |
| Camino fijo | 28/59 | 1 | 171.370 | 277 s |
| Agente base | 36/59 | 6 | 553.367 | 448 s |
| **Agente final: verificador** | **40/59** | **1** | 644.621 | 656 s |
| Planificador | 39/59 | 5 | 986.360 | 1.154 s |

En tres repeticiones con temperatura 0,5, el agente base inventó entre 5 y 6 respuestas imposibles y
el verificador inventó exactamente 1 en cada corrida. La reducción se sostuvo en las corridas oficiales, pero tiene un costo: el
verificador también rechaza algunas preguntas posibles (a t0, 8 negativas frente a 1 de la base).
La hipótesis completa no se cumplió. El planificador no produjo una
mejora concluyente y no forma parte de la versión final.

El detalle está en [`resultados/b2_t4/resumen.md`](resultados/b2_t4/resumen.md) y las decisiones en
[`decision_log.md`](decision_log.md).

### Prueba ciega adicional (03/12)

Cinco preguntas nuevas, congeladas antes de medir, se evaluaron en una MacBook M2 con Ollama
0.40.13: base 0/5, verificador 1/5, planificador 1/5. El verificador acertó la negativa de la
única imposible; ninguna de sus cuatro respuestas posibles fue correcta. El resultado sugiere
sobreajuste y límites en consultas globales, sin permitir una comparación controlada con la T4.
Los CSV y trazas están en [`resultados/b2_local/`](resultados/b2_local/) y
[`trazas/b2_local/ciegas/`](trazas/b2_local/ciegas/). No se ajustaron las herramientas con ellas.

## Estructura

| Ruta | Contenido |
|---|---|
| `agente.py` | Loop, validación, frenos, verificador y planificador |
| `camino_fijo.py` | Línea de base: una herramienta y una respuesta, sin loop |
| `libro_cerrado.py` | Línea de base sin herramientas |
| `herramientas/mundial.py` | Herramientas originales del Bloque 1 |
| `herramientas/propias.py` | Diez herramientas del Bloque 2 |
| `tareas/mundial_publicas.json` | 30 tareas públicas del kit |
| `tareas/mundial_propias.json` | 29 tareas propias congeladas |
| `tareas/verificadores_propias.py` | Recalcula las respuestas propias directamente con SQL |
| `tareas/mundial_ciegas.json` y `tareas/verificadores_ciegas.py` | Cinco preguntas nuevas y sus verificadores SQL |
| `configs/` | Configuraciones controladas de cada variante |
| `trazas/` | Trazas JSONL de las corridas reportadas |
| `resultados/` | CSV crudos y resúmenes |
| `medir_bloque2.py` | Ejecuta y resume las 28 corridas oficiales |
| `informe_final.md` | Informe y apéndice técnico |

## Requisitos

- Python 3.11 o posterior.
- [`uv`](https://docs.astral.sh/uv/).
- Ollama **0.40.10** para reproducir el entorno oficial.
- Modelo `qwen3:8b` con tag explícito.
- Para comparar tiempos con los reportados: Colab con GPU T4.

No se usan APIs pagas, frameworks de agentes ni modelos comerciales dentro del agente. El proyecto
depende solamente de la biblioteca estándar y del servidor local de Ollama.

## Instalación local

```bash
uv sync
uv run datos/descargar.py
uv run pytest
ollama pull qwen3:8b
```

`datos/descargar.py` baja la versión fijada de la Fjelstul World Cup Database y construye
`datos/worldcup.sqlite`. El commit, la cantidad de filas y los hashes están en
[`datos/MANIFEST.json`](datos/MANIFEST.json).

## Uso

### Bloque 1: herramientas del kit

Una pregunta con traza:

```bash
uv run agente.py \
  -p "¿Cuántos goles hizo el máximo goleador del Mundial 2002? Respondé solo con el número." \
  --tarea demo-b1 \
  --log trazas/demo_b1 \
  --config config.toml
```

Las 30 tareas públicas:

```bash
uv run correr_todas.py --corrida trazas/reproduccion_b1 --config config.toml
uv run evaluar.py --corrida trazas/reproduccion_b1
```

### Bloque 2: agente final

La configuración final es [`configs/b2_verificador.toml`](configs/b2_verificador.toml): herramientas
propias, control textual de evidencia y juez semántico.

```bash
uv run agente.py \
  -p "¿Quién ganó el Golden Ball del Mundial 2002? Respondé con una frase corta." \
  --tarea demo-b2 \
  --log trazas/demo_b2 \
  --config configs/b2_verificador.toml
```

Las 29 tareas propias:

```bash
uv run correr_todas.py \
  --tareas tareas/mundial_propias.json \
  --corrida trazas/reproduccion_verificador \
  --config configs/b2_verificador.toml

uv run evaluar.py \
  --tareas tareas/mundial_propias.json \
  --corrida trazas/reproduccion_verificador
```

### Variantes comparadas

| Configuración | Variante |
|---|---|
| `configs/bloque2_base.toml` | Agente base, sin decisiones extra |
| `configs/b2_verificador.toml` | **Versión final**, verificador de dos etapas |
| `configs/b2_verificador_solo_texto.toml` | Verificador sin juez, usado en exploración |
| `configs/b2_planificador.toml` | Plan antes del loop |

### Líneas de base

Libro cerrado:

```bash
uv run libro_cerrado.py \
  --tareas tareas/mundial_propias.json \
  --corrida trazas/reproduccion_libro_cerrado
uv run evaluar.py \
  --tareas tareas/mundial_propias.json \
  --corrida trazas/reproduccion_libro_cerrado
```

Camino fijo:

```bash
uv run correr_todas.py \
  --agente camino_fijo.py \
  --tareas tareas/mundial_propias.json \
  --corrida trazas/reproduccion_camino_fijo \
  --config configs/bloque2_base.toml
uv run evaluar.py \
  --tareas tareas/mundial_propias.json \
  --corrida trazas/reproduccion_camino_fijo
```

## Reproducir las mediciones oficiales

El script muestra el plan, ejecuta cada corrida de forma retomable y actualiza el resumen después de
cada una:

```bash
uv run medir_bloque2.py --plan
uv run medir_bloque2.py
uv run medir_bloque2.py --resumen
```

Ejecuta base, verificador y planificador a temperatura 0 y tres repeticiones a temperatura 0,5 con
semillas 1, 2 y 3, sobre las tareas propias y las públicas. También ejecuta libro cerrado y camino
fijo. Si existe el archivo de preguntas ciegas, el script también incluye tres corridas
adicionales a temperatura 0 (31 corridas en total; las 28 principales son las oficiales).
Para no mezclar mediciones de distinto hardware, las ciegas ya realizadas se guardaron aparte,
en `b2_local`. Las salidas del script quedan en:

- `trazas/b2_t4/<conjunto>/<corrida>/`
- `resultados/b2_t4/*.csv`
- `resultados/b2_t4/resumen.md`

El notebook [`colab/arranque.ipynb`](colab/arranque.ipynb) prepara la T4, Ollama, el modelo y los
datos. En Colab los comandos pueden ejecutarse con `python` una vez preparado el entorno.

## Diseño resumido

El loop valida nombre, argumentos obligatorios, tipos, valores permitidos y argumentos sobrantes de
cada herramienta. Maneja errores, resultados vacíos, timeouts, reintentos, llamadas repetidas,
recorte de contexto y topes de pasos, tokens y tiempo. Una corrida termina únicamente mediante
`terminar(respuesta, motivo)` o un freno registrado.

Las herramientas propias son: `buscar_torneos`, `partidos`, `buscar_goles`, `goleadores`,
`buscar_jugador`, `plantel`, `premios`, `estadios`, `calcular` y `terminar`.

Cada traza JSONL registra la configuración completa, versión de Ollama, digest del modelo, llamadas al
modelo, llamadas y resultados de herramientas, intervenciones del verificador y estado final.

## Datos, licencias y uso de IA

Los datos son la Fjelstul World Cup Database, commit
`35a8667f518b07469182ae16d35574dd0e7a00fb`, bajo CC BY-SA 4.0. Las tareas derivadas conservan esa
licencia. El código se distribuye bajo MIT; ver [`LICENCIAS.md`](LICENCIAS.md).

El grupo definió las preguntas, decisiones, métricas y conclusiones. Se utilizó Claude Code como
apoyo para implementación, automatización de pruebas y mediciones, análisis de trazas y preparación
de borradores. El detalle está en `registros_desarrollo/`.
