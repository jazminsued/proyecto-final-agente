# Diseño de herramientas — Bloque 2 (BORRADOR para discutir en grupo)

## Qué tiene la base y hoy ninguna herramienta muestra

| Dato | Dónde está | Ejemplo |
|---|---|---|
| Minuto de cada gol y en qué tiempo (1.º, 2.º, alargue, descuento) | `goals` | Stábile, 8' vs México (1930) |
| Si el gol fue de penal (292) o en contra (79) | `goals` | |
| Partidos con alargue (88), replays (4), grupo (A, B...) | `matches` | |
| Estadio, ciudad y **capacidad** del estadio | `stadiums` | 240 estadios, el más grande de 200.000 |
| Planteles: jugadores por selección y torneo, con **posición** y **dorsal** | `squads` | 13.843 filas |
| Posición del jugador (arquero, defensor, mediocampista, delantero) y si es mujer | `players` | |
| **Premios** (Golden Ball/Boot/Glove, mejor joven...), algunos compartidos | `award_winners` | 200 premios |
| Selecciones: **confederación** (CONMEBOL, UEFA...) y región | `teams` | 88 selecciones |
| Torneos: cantidad de equipos, si ganó el local, fechas de inicio y fin | `tournaments` | |

## Herramientas propuestas

**Regla:** pocas y que no se pisen (clase 12 §4.4–4.6: con 40 herramientas parecidas el modelo eligió bien 4 de 8; consolidando, 8 de 8). Cada una tiene que destrabar preguntas reales.

### Núcleo (ya acordadas)
| Herramienta | Qué hace | Preguntas propias que destraba |
|---|---|---|
| `buscar_torneos` (mejorada) | Igual, y siempre dice qué años cubre la base | imposibles tipo "2023" |
| `partidos` (rediseñada) | Filtros (equipo, etapa, solo penales), orden ("más goles"), conteos (`contar_por`: estadio, ciudad, torneo), total; con pocos partidos, el detalle con goles y minutos | F5, M3, M4, M5, M7, M11 (+ mun-004, 018, 027) |
| `plantel` (nueva) | Jugadores de un torneo o de una selección, del más joven al mayor, con nacimiento y posición | M2, M9 |
| `premios` (nueva) | Premios de un torneo | F2, M6, M8 |
| `goles` (mejorada) | Con torneo, el detalle de cada gol: fecha, partido, minuto, si fue de penal | M10, M12 |

### Candidatas (a decidir)
| Herramienta | Qué hace | Ejemplo de pregunta | A favor | En contra |
|---|---|---|---|---|
| `seleccion` | Historial de una selección: Mundiales jugados, títulos, mejor resultado, confederación | "¿Cuántos Mundiales jugó Croacia antes de llegar a su primera final?" | Preguntas muy naturales que hoy piden muchos pasos | Se superpone en parte con `buscar_torneos` y `partidos(equipo=...)` |
| `enfrentamientos` | Todos los partidos entre dos selecciones | "¿Cuántas veces se enfrentaron Argentina y Alemania en Mundiales?" | Muy pedida, difícil hoy (habría que recorrer 22 torneos) | Podría ser un filtro más de `partidos` (`rival=`) en vez de una herramienta aparte |
| `estadio` | Capacidad, ciudad y país de un estadio | "¿Qué capacidad tenía el estadio de la final de 1950?" | Usa un dato hoy invisible | Pocas preguntas lo necesitan |
| Ampliar `goles` → `buscar_goles` | Goles como eventos, filtrables: por torneo, equipo, etapa, tipo (penal, en contra), ordenados por minuto | "¿Cuántos goles de penal hubo en el Mundial 2018?" · "¿Cuál fue el gol más rápido de 2002?" | Abre muchas preguntas con minutos y penales | Si convive con `goles`, se pisan: habría que reemplazarla, no sumarla |

### Actualización (tanda 2 de preguntas, 19/11)
Las preguntas N1–N6 piden:
- `partidos`: filtro **`alargue`** (N4, N5), quién ganó cada partido contando penales (N5), y con `equipo` los **goles a favor y en contra** del torneo (N1).
- **`estadios`** pasa de candidata a necesaria (N3: capacidad). Firma propuesta: `estadios(torneo=None, n=5)` → estadios ordenados por capacidad, con ciudad, país y en qué Mundiales se usaron.
- `buscar_goles`: tipo **en contra**, **período** (primer/segundo tiempo, alargue) y la **posición del autor** (N6, N7: goles de arqueros).
- `plantel`: el **dorsal**, y poder ordenar por dorsal además de por edad (N2: dorsal más alto de 1995).

### Decisión de diseño del grupo
- Sumar a `partidos` un filtro **`rival`** (cubre `enfrentamientos` sin otra herramienta) y un campo **`etapa_alcanzada`** cuando se filtra por equipo (cubre M8 y buena parte de `seleccion`).
- Reemplazar `goles` por **`buscar_goles`** con filtros (sirve para jugador o para torneo, penales y minutos), en vez de tener dos herramientas parecidas.
- Sumar `estadios` (la pide N3). Dejar `seleccion` afuera: lo que pedía lo cubren `partidos(equipo=...)` y `buscar_torneos`.
- Total: `buscar_torneos`, `partidos`, `buscar_goles`, `goleadores`, `buscar_jugador`, `plantel`, `premios`, `estadios`, `calcular`, `terminar` → **10** (el kit tenía 7).
